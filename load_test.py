"""
Document Intelligence Autoscale Verification Load Test Script

This script sends concurrent requests to Azure Document Intelligence
to verify the autoscaling feature.
"""

import argparse
import asyncio
import json
import os
import time
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from rich.console import Console
from rich.live import Live
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from tqdm import tqdm

from di_client import DocumentIntelligenceClient, SimpleDocumentIntelligenceClient, RetryConfig
from metrics import MetricsCollector, TestResult

# Load environment variables
load_dotenv()

console = Console()


@dataclass
class LoadTestConfig:
    """Load test configuration"""
    target_tps: int = 60
    duration_seconds: int = 60
    warmup_seconds: int = 30
    workers: int = 30
    document_path: str = "samples/sample.pdf"
    model_id: str = "prebuilt-layout"
    output_path: str = "results/load_test_results.json"
    endpoint: str = ""
    api_key: str = ""
    fire_and_forget: bool = False  # High TPS mode: don't wait for result
    
    def __post_init__(self):
        if not self.endpoint:
            self.endpoint = os.getenv("DI_ENDPOINT", "")
        if not self.api_key:
            self.api_key = os.getenv("DI_KEY", "")
        
        if not self.endpoint or not self.api_key:
            raise ValueError(
                "DI_ENDPOINT and DI_KEY must be set in environment variables or .env file"
            )


class LoadTestRunner:
    """Class that manages load test execution"""
    
    def __init__(self, config: LoadTestConfig):
        self.config = config
        self.metrics = MetricsCollector()
        self.client: Optional[DocumentIntelligenceClient] = None
        self.simple_client: Optional[SimpleDocumentIntelligenceClient] = None
        self.document_bytes: Optional[bytes] = None
        self._stop_event = asyncio.Event()
        self._current_tps = 0.0
        self._requests_in_progress = 0
        
    async def setup(self):
        """Prepare for test"""
        # Initialize Document Intelligence client
        retry_config = RetryConfig(
            max_retries=5,
            initial_delay=1.0,
            max_delay=30.0,
            exponential_base=2.0
        )
        
        self.client = DocumentIntelligenceClient(
            endpoint=self.config.endpoint,
            api_key=self.config.api_key,
            retry_config=retry_config
        )
        
        # Simple client for fire_and_forget mode (high TPS)
        self.simple_client = SimpleDocumentIntelligenceClient(
            endpoint=self.config.endpoint,
            api_key=self.config.api_key,
            retry_config=retry_config
        )
        
        # Load test document
        doc_path = Path(self.config.document_path)
        if not doc_path.exists():
            # If sample PDF doesn't exist, use online sample
            console.print(
                f"[yellow]Warning: {doc_path} not found. Using online sample document.[/yellow]"
            )
            self.document_bytes = None  # Test using URL-based approach
        else:
            self.document_bytes = doc_path.read_bytes()
            
        # Create output directory
        output_dir = Path(self.config.output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)
        
    async def warmup(self):
        """Warmup phase - gradually increase load"""
        if self.config.warmup_seconds <= 0:
            return
            
        console.print("\n[bold blue]Starting warmup phase...[/bold blue]")
        
        warmup_tps_steps = [5, 10, 15, 20, 25, 30]
        step_duration = self.config.warmup_seconds / len(warmup_tps_steps)
        
        for tps in warmup_tps_steps:
            if tps > self.config.target_tps:
                break
                
            console.print(f"  Warmup: {tps} TPS for {step_duration:.0f}s")
            await self._run_at_tps(tps, step_duration)
            
    async def run_load_test(self):
        """Run main load test"""
        console.print(f"\n[bold green]Starting load test at {self.config.target_tps} TPS...[/bold green]")
        
        await self._run_at_tps(
            self.config.target_tps,
            self.config.duration_seconds,
            show_progress=True
        )
        
    async def _run_at_tps(self, target_tps: int, duration: float, show_progress: bool = False):
        """Send requests at specified TPS"""
        start_time = time.time()
        end_time = start_time + duration
        interval = 1.0 / target_tps if target_tps > 0 else 1.0
        
        tasks = []
        request_count = 0
        
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console,
            disable=not show_progress
        ) as progress:
            task = progress.add_task(
                f"Running at {target_tps} TPS",
                total=int(duration)
            )
            
            last_update = start_time
            
            while time.time() < end_time and not self._stop_event.is_set():
                current_time = time.time()
                
                # Update progress
                elapsed = current_time - start_time
                progress.update(task, completed=int(elapsed))
                
                # Schedule new request
                if len(tasks) < self.config.workers:
                    task_coro = self._send_request()
                    tasks.append(asyncio.create_task(task_coro))
                    request_count += 1
                    
                # Process completed tasks
                done = [t for t in tasks if t.done()]
                for t in done:
                    tasks.remove(t)
                    try:
                        await t
                    except Exception as e:
                        console.print(f"[red]Task error: {e}[/red]")
                
                # Wait to control TPS
                await asyncio.sleep(interval)
                
        # Wait for remaining tasks
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
            
    async def _send_request(self):
        """Send a single request"""
        self._requests_in_progress += 1
        
        try:
            if self.config.fire_and_forget:
                # Fire and forget mode: use simple client, don't wait for result
                sample_url = "https://raw.githubusercontent.com/Azure-Samples/cognitive-services-REST-api-samples/master/curl/form-recognizer/sample-layout.pdf"
                result = await self.simple_client.analyze_document_from_url(
                    model_id=self.config.model_id,
                    document_url=sample_url,
                    fire_and_forget=True
                )
            elif self.document_bytes:
                result = await self.client.analyze_document(
                    model_id=self.config.model_id,
                    document_bytes=self.document_bytes
                )
            else:
                # Use online sample
                sample_url = "https://raw.githubusercontent.com/Azure-Samples/cognitive-services-REST-api-samples/master/curl/form-recognizer/sample-layout.pdf"
                result = await self.client.analyze_document_from_url(
                    model_id=self.config.model_id,
                    document_url=sample_url
                )
                
            self.metrics.record_success(result)
            
        except Exception as e:
            self.metrics.record_error(e)
            
        finally:
            self._requests_in_progress -= 1
            
    def generate_report(self) -> dict:
        """Generate test results report"""
        return self.metrics.generate_report(
            target_tps=self.config.target_tps,
            duration=self.config.duration_seconds,
            warmup_duration=self.config.warmup_seconds
        )
        
    def save_results(self, report: dict):
        """Save results to JSON file"""
        output_path = Path(self.config.output_path)
        
        # Add timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = output_path.with_stem(f"{output_path.stem}_{timestamp}")
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False, default=str)
            
        console.print(f"\n[green]Results saved to: {output_path}[/green]")
        
    def print_summary(self, report: dict):
        """Display results summary"""
        console.print("\n" + "=" * 50)
        console.print("[bold]Document Intelligence Load Test Results[/bold]")
        console.print("=" * 50)
        
        summary = report.get("summary", {})
        
        # Basic statistics
        table = Table(title="Summary Statistics")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")
        
        table.add_row("Total Requests", str(summary.get("total_requests", 0)))
        table.add_row("Successful", f"{summary.get('successful', 0)} ({summary.get('success_rate', 0):.1f}%)")
        table.add_row("Failed (429)", str(summary.get("rate_limited", 0)))
        table.add_row("Other Errors", str(summary.get("other_errors", 0)))
        table.add_row("Actual TPS", f"{summary.get('actual_tps', 0):.1f}")
        
        console.print(table)
        
        # Latency statistics
        latency = report.get("latency", {})
        if latency:
            latency_table = Table(title="Latency (ms)")
            latency_table.add_column("Percentile", style="cyan")
            latency_table.add_column("Value", style="green")
            
            latency_table.add_row("P50", f"{latency.get('p50', 0):.0f}")
            latency_table.add_row("P95", f"{latency.get('p95', 0):.0f}")
            latency_table.add_row("P99", f"{latency.get('p99', 0):.0f}")
            latency_table.add_row("Max", f"{latency.get('max', 0):.0f}")
            
            console.print(latency_table)
            
        # TPS over time
        tps_over_time = report.get("tps_over_time", [])
        if tps_over_time:
            console.print("\n[bold]TPS Over Time:[/bold]")
            for entry in tps_over_time[-10:]:  # Show only last 10 entries
                console.print(f"  {entry['timestamp']}: {entry['tps']:.1f} TPS")
                
        console.print("=" * 50)
        
    async def cleanup(self):
        """Cleanup resources"""
        if self.client:
            await self.client.close()
        if self.simple_client:
            await self.simple_client.close()


async def main():
    parser = argparse.ArgumentParser(
        description="Document Intelligence Autoscale Load Test"
    )
    parser.add_argument(
        "--tps", type=int, default=60,
        help="Target TPS (Transactions Per Second)"
    )
    parser.add_argument(
        "--duration", type=int, default=60,
        help="Test duration in seconds"
    )
    parser.add_argument(
        "--warmup", type=int, default=30,
        help="Warmup duration in seconds (0 to skip)"
    )
    parser.add_argument(
        "--workers", type=int, default=30,
        help="Number of concurrent workers"
    )
    parser.add_argument(
        "--doc-path", type=str, default="samples/sample.pdf",
        help="Path to test document"
    )
    parser.add_argument(
        "--model", type=str, default="prebuilt-layout",
        help="Model ID to use"
    )
    parser.add_argument(
        "--output", type=str, default="results/load_test_results.json",
        help="Output file path for results"
    )
    parser.add_argument(
        "--fire-and-forget", action="store_true",
        help="High TPS mode: send requests without waiting for completion (tests rate limiting)"
    )
    
    args = parser.parse_args()
    
    config = LoadTestConfig(
        target_tps=args.tps,
        duration_seconds=args.duration,
        warmup_seconds=args.warmup,
        workers=args.workers,
        document_path=args.doc_path,
        model_id=args.model,
        output_path=args.output,
        fire_and_forget=args.fire_and_forget
    )
    
    runner = LoadTestRunner(config)
    
    try:
        console.print("[bold]Document Intelligence Autoscale Load Test[/bold]")
        console.print(f"  Target TPS: {config.target_tps}")
        console.print(f"  Duration: {config.duration_seconds}s")
        console.print(f"  Warmup: {config.warmup_seconds}s")
        console.print(f"  Workers: {config.workers}")
        console.print(f"  Model: {config.model_id}")
        if config.fire_and_forget:
            console.print("  [yellow]Mode: Fire-and-Forget (High TPS)[/yellow]")
        
        await runner.setup()
        
        # Warmup
        await runner.warmup()
        
        # Main test
        await runner.run_load_test()
        
        # Generate report
        report = runner.generate_report()
        runner.save_results(report)
        runner.print_summary(report)
        
    except KeyboardInterrupt:
        console.print("\n[yellow]Test interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Error: {e}[/red]")
        raise
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
