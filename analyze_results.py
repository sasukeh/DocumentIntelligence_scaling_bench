"""
Load Test Results Analysis Script

Loads result JSON files and generates detailed analysis reports.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Any, List

from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box

try:
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    from datetime import datetime
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

console = Console()


def load_results(file_path: str) -> Dict[str, Any]:
    """Load results file"""
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


def print_summary(results: Dict[str, Any]):
    """Display summary information"""
    metadata = results.get("metadata", {})
    summary = results.get("summary", {})
    
    console.print("\n")
    console.print(Panel.fit(
        "[bold blue]Document Intelligence Autoscale Test Analysis[/bold blue]",
        box=box.DOUBLE
    ))
    
    # Metadata
    meta_table = Table(title="Test Configuration", box=box.ROUNDED)
    meta_table.add_column("Parameter", style="cyan")
    meta_table.add_column("Value", style="green")
    
    meta_table.add_row("Test Date", metadata.get("test_date", "N/A"))
    meta_table.add_row("Target TPS", str(metadata.get("target_tps", "N/A")))
    meta_table.add_row("Duration", f"{metadata.get('configured_duration', 'N/A')}s")
    meta_table.add_row("Warmup", f"{metadata.get('warmup_duration', 'N/A')}s")
    meta_table.add_row("Actual Duration", f"{metadata.get('actual_duration', 'N/A')}s")
    
    console.print(meta_table)
    
    # Summary statistics
    summary_table = Table(title="Request Statistics", box=box.ROUNDED)
    summary_table.add_column("Metric", style="cyan")
    summary_table.add_column("Value", style="green")
    summary_table.add_column("Percentage", style="yellow")
    
    total = summary.get("total_requests", 0)
    successful = summary.get("successful", 0)
    rate_limited = summary.get("rate_limited", 0)
    other_errors = summary.get("other_errors", 0)
    
    summary_table.add_row(
        "Total Requests",
        str(total),
        "100%"
    )
    summary_table.add_row(
        "Successful",
        str(successful),
        f"{successful/total*100:.1f}%" if total > 0 else "N/A"
    )
    summary_table.add_row(
        "Rate Limited (429)",
        str(rate_limited),
        f"{rate_limited/total*100:.1f}%" if total > 0 else "N/A"
    )
    summary_table.add_row(
        "Other Errors",
        str(other_errors),
        f"{other_errors/total*100:.1f}%" if total > 0 else "N/A"
    )
    summary_table.add_row(
        "Actual TPS",
        f"{summary.get('actual_tps', 0):.1f}",
        ""
    )
    
    console.print(summary_table)
    
    # TPS achievement check
    target_achieved = summary.get("target_tps_achieved", False)
    if target_achieved:
        console.print("\n[bold green]✓ Target TPS achieved![/bold green]")
    else:
        console.print("\n[bold red]✗ Target TPS NOT achieved[/bold red]")
        console.print(
            f"  Expected: {metadata.get('target_tps', 0)} TPS, "
            f"Actual: {summary.get('actual_tps', 0):.1f} TPS"
        )


def print_latency_stats(results: Dict[str, Any]):
    """Display latency statistics"""
    latency = results.get("latency", {})
    
    if not latency:
        console.print("\n[yellow]No latency data available[/yellow]")
        return
        
    latency_table = Table(title="Latency Statistics (ms)", box=box.ROUNDED)
    latency_table.add_column("Percentile", style="cyan")
    latency_table.add_column("Value (ms)", style="green")
    
    latency_table.add_row("Min", f"{latency.get('min', 0):.0f}")
    latency_table.add_row("P50 (Median)", f"{latency.get('p50', 0):.0f}")
    latency_table.add_row("P90", f"{latency.get('p90', 0):.0f}")
    latency_table.add_row("P95", f"{latency.get('p95', 0):.0f}")
    latency_table.add_row("P99", f"{latency.get('p99', 0):.0f}")
    latency_table.add_row("Max", f"{latency.get('max', 0):.0f}")
    latency_table.add_row("Mean", f"{latency.get('mean', 0):.0f}")
    latency_table.add_row("Std Dev", f"{latency.get('stdev', 0):.0f}")
    
    console.print(latency_table)


def print_retry_stats(results: Dict[str, Any]):
    """Display retry statistics"""
    retry_stats = results.get("retry_stats", {})
    
    retry_table = Table(title="Retry Statistics", box=box.ROUNDED)
    retry_table.add_column("Metric", style="cyan")
    retry_table.add_column("Value", style="green")
    
    retry_table.add_row("Average Retries", f"{retry_stats.get('average_retries', 0):.2f}")
    retry_table.add_row("Max Retries", str(retry_stats.get('max_retries', 0)))
    retry_table.add_row("Requests with Retries", str(retry_stats.get('requests_with_retries', 0)))
    
    console.print(retry_table)


def print_tps_over_time(results: Dict[str, Any]):
    """Display TPS over time"""
    tps_data = results.get("tps_over_time", [])
    
    if not tps_data:
        console.print("\n[yellow]No TPS timeline data available[/yellow]")
        return
        
    tps_table = Table(title="TPS Over Time", box=box.ROUNDED)
    tps_table.add_column("Time", style="cyan")
    tps_table.add_column("TPS", style="green")
    tps_table.add_column("Success", style="blue")
    tps_table.add_column("429 Errors", style="red")
    
    # Display only the last 20 entries
    for entry in tps_data[-20:]:
        tps_table.add_row(
            entry.get("timestamp", ""),
            f"{entry.get('tps', 0):.1f}",
            str(entry.get("success_count", 0)),
            str(entry.get("rate_limit_count", 0))
        )
        
    console.print(tps_table)


def print_error_summary(results: Dict[str, Any]):
    """Display error summary"""
    errors = results.get("errors", {})
    
    if not errors:
        console.print("\n[green]No errors recorded![/green]")
        return
        
    error_table = Table(title="Error Summary", box=box.ROUNDED)
    error_table.add_column("Error Type", style="cyan")
    error_table.add_column("Count", style="red")
    
    for error_type, count in sorted(errors.items(), key=lambda x: x[1], reverse=True):
        error_table.add_row(error_type, str(count))
        
    console.print(error_table)


def analyze_autoscaling(results: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze autoscaling behavior"""
    tps_data = results.get("tps_over_time", [])
    
    if len(tps_data) < 3:
        return {"status": "insufficient_data"}
        
    analysis = {
        "status": "analyzed",
        "phases": [],
        "scaling_detected": False,
        "stabilization_time": None,
        "peak_tps": 0,
        "recommendations": []
    }
    
    # List of TPS values
    tps_values = [entry.get("tps", 0) for entry in tps_data]
    analysis["peak_tps"] = max(tps_values)
    
    # Detect phases
    current_phase = "initial"
    phase_start = 0
    
    for i, tps in enumerate(tps_values):
        if current_phase == "initial" and tps > 15:
            # Exceeded default 15 TPS = scaling started
            analysis["phases"].append({
                "phase": "warmup",
                "start_index": phase_start,
                "end_index": i,
                "avg_tps": sum(tps_values[phase_start:i]) / max(1, i - phase_start)
            })
            current_phase = "scaling"
            phase_start = i
            analysis["scaling_detected"] = True
            
        elif current_phase == "scaling":
            # Check if stabilized (small standard deviation in last 5 entries)
            if i >= 5:
                recent = tps_values[i-5:i]
                if len(recent) >= 5:
                    import statistics
                    stdev = statistics.stdev(recent)
                    mean = statistics.mean(recent)
                    
                    if stdev / max(mean, 1) < 0.1:  # Variation is 10% or less
                        analysis["phases"].append({
                            "phase": "scaling",
                            "start_index": phase_start,
                            "end_index": i,
                            "avg_tps": sum(tps_values[phase_start:i]) / max(1, i - phase_start)
                        })
                        current_phase = "stable"
                        phase_start = i
                        analysis["stabilization_time"] = tps_data[i].get("timestamp", "")
                        
    # Add final phase
    if current_phase != "stable":
        analysis["phases"].append({
            "phase": current_phase,
            "start_index": phase_start,
            "end_index": len(tps_values),
            "avg_tps": sum(tps_values[phase_start:]) / max(1, len(tps_values) - phase_start)
        })
    else:
        analysis["phases"].append({
            "phase": "stable",
            "start_index": phase_start,
            "end_index": len(tps_values),
            "avg_tps": sum(tps_values[phase_start:]) / max(1, len(tps_values) - phase_start)
        })
        
    # Recommendations
    summary = results.get("summary", {})
    rate_limited = summary.get("rate_limited", 0)
    total = summary.get("total_requests", 1)
    
    if rate_limited / total > 0.1:
        analysis["recommendations"].append(
            "429 error rate exceeds 10%. Consider extending warmup time "
            "or increasing load more gradually."
        )
        
    if not analysis["scaling_detected"]:
        analysis["recommendations"].append(
            "Autoscaling was not detected. "
            "Please verify that autoscaling is enabled in Azure Portal."
        )
        
    if analysis["peak_tps"] < 30:
        analysis["recommendations"].append(
            "Peak TPS is below 30. Load may be insufficient. "
            "Try increasing target TPS with --tps option."
        )
        
    return analysis


def print_autoscaling_analysis(results: Dict[str, Any]):
    """Display autoscaling analysis results"""
    analysis = analyze_autoscaling(results)
    
    console.print("\n")
    console.print(Panel.fit(
        "[bold blue]Autoscaling Analysis[/bold blue]",
        box=box.DOUBLE
    ))
    
    if analysis["status"] == "insufficient_data":
        console.print("[yellow]Insufficient data for analysis[/yellow]")
        return
        
    # Detection results
    if analysis["scaling_detected"]:
        console.print("[green]✓ Autoscaling detected![/green]")
    else:
        console.print("[red]✗ Autoscaling NOT detected[/red]")
        
    console.print(f"Peak TPS: {analysis['peak_tps']:.1f}")
    
    if analysis["stabilization_time"]:
        console.print(f"Stabilization Time: {analysis['stabilization_time']}")
        
    # Phase information
    if analysis["phases"]:
        phase_table = Table(title="Scaling Phases", box=box.ROUNDED)
        phase_table.add_column("Phase", style="cyan")
        phase_table.add_column("Average TPS", style="green")
        
        for phase in analysis["phases"]:
            phase_table.add_row(
                phase["phase"].title(),
                f"{phase['avg_tps']:.1f}"
            )
            
        console.print(phase_table)
        
    # Recommendations
    if analysis["recommendations"]:
        console.print("\n[bold yellow]Recommendations:[/bold yellow]")
        for i, rec in enumerate(analysis["recommendations"], 1):
            console.print(f"  {i}. {rec}")


def plot_tps_graph(results: Dict[str, Any], output_path: str = None):
    """Generate TPS graph"""
    if not HAS_MATPLOTLIB:
        console.print("[yellow]matplotlib not installed. Skipping graph generation.[/yellow]")
        return
        
    tps_data = results.get("tps_over_time", [])
    
    if not tps_data:
        return
        
    # Prepare data
    timestamps = [entry.get("timestamp", "") for entry in tps_data]
    tps_values = [entry.get("tps", 0) for entry in tps_data]
    rate_limits = [entry.get("rate_limit_count", 0) for entry in tps_data]
    
    # Create graph
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True)
    
    # TPS graph
    ax1.plot(timestamps, tps_values, 'b-', linewidth=2, label='TPS')
    ax1.axhline(y=15, color='r', linestyle='--', label='Default Limit (15 TPS)')
    ax1.set_ylabel('Transactions Per Second')
    ax1.set_title('Document Intelligence Autoscale Test - TPS Over Time')
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # 429 error graph
    ax2.bar(timestamps, rate_limits, color='red', alpha=0.7, label='429 Errors')
    ax2.set_xlabel('Time')
    ax2.set_ylabel('429 Error Count')
    ax2.legend()
    ax2.grid(True, alpha=0.3)
    
    # Thin out X-axis labels
    if len(timestamps) > 20:
        step = len(timestamps) // 10
        plt.xticks(range(0, len(timestamps), step), 
                   [timestamps[i] for i in range(0, len(timestamps), step)],
                   rotation=45)
    else:
        plt.xticks(rotation=45)
        
    plt.tight_layout()
    
    if output_path:
        plt.savefig(output_path, dpi=150)
        console.print(f"[green]Graph saved to: {output_path}[/green]")
    else:
        plt.show()


def main():
    parser = argparse.ArgumentParser(
        description="Analyze Document Intelligence load test results"
    )
    parser.add_argument(
        "results_file",
        help="Path to the results JSON file"
    )
    parser.add_argument(
        "--graph", "-g",
        action="store_true",
        help="Generate TPS graph"
    )
    parser.add_argument(
        "--output", "-o",
        help="Output path for graph (PNG)"
    )
    
    args = parser.parse_args()
    
    # Verify results file
    results_path = Path(args.results_file)
    if not results_path.exists():
        console.print(f"[red]Error: File not found: {args.results_file}[/red]")
        sys.exit(1)
        
    # Load and analyze results
    results = load_results(args.results_file)
    
    print_summary(results)
    print_latency_stats(results)
    print_retry_stats(results)
    print_tps_over_time(results)
    print_error_summary(results)
    print_autoscaling_analysis(results)
    
    # Generate graph
    if args.graph:
        output_path = args.output or str(results_path.with_suffix(".png"))
        plot_tps_graph(results, output_path)


if __name__ == "__main__":
    main()
