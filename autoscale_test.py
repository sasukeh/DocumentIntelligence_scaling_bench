#!/usr/bin/env python3
"""
Document Intelligence Autoscale Verification Test

This script tests the autoscaling capability of Azure Document Intelligence
by sending high-volume parallel requests and measuring actual throughput.

Usage:
    python autoscale_test.py [OPTIONS]

Examples:
    # Default test (300 TPS target, 5 minutes)
    python autoscale_test.py

    # High-load test (500 TPS target, 10 minutes)
    python autoscale_test.py --tps 500 --duration 600

    # Quick test (200 TPS, 2 minutes)
    python autoscale_test.py --tps 200 --duration 120
"""

import asyncio
import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import List, Optional

import aiohttp
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class TestConfig:
    """Test configuration"""
    target_tps: int = 300
    duration_seconds: int = 300
    num_sessions: int = 10
    connections_per_session: int = 200
    report_interval: int = 10
    output_dir: str = "results"
    
    # Azure Document Intelligence settings
    endpoint: str = ""
    api_key: str = ""
    model_id: str = "prebuilt-layout"
    api_version: str = "2024-11-30"
    sample_document_url: str = "https://raw.githubusercontent.com/Azure-Samples/cognitive-services-REST-api-samples/master/curl/form-recognizer/sample-layout.pdf"
    
    def __post_init__(self):
        if not self.endpoint:
            self.endpoint = os.getenv("DI_ENDPOINT", "").rstrip("/")
        if not self.api_key:
            self.api_key = os.getenv("DI_KEY", "")
        
        if not self.endpoint or not self.api_key:
            raise ValueError(
                "DI_ENDPOINT and DI_KEY must be set in environment variables or .env file"
            )


@dataclass
class TestResults:
    """Test results container"""
    success: int = 0
    rate_limited: int = 0
    errors: int = 0
    tps_history: List[dict] = field(default_factory=list)
    peak_tps: float = 0.0
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    
    @property
    def total_requests(self) -> int:
        return self.success + self.rate_limited + self.errors
    
    @property
    def duration(self) -> float:
        if self.start_time and self.end_time:
            return self.end_time - self.start_time
        return 0.0
    
    @property
    def average_tps(self) -> float:
        if self.duration > 0:
            return self.success / self.duration
        return 0.0
    
    def to_dict(self) -> dict:
        return {
            "success": self.success,
            "rate_limited": self.rate_limited,
            "errors": self.errors,
            "total_requests": self.total_requests,
            "duration_seconds": self.duration,
            "average_tps": self.average_tps,
            "peak_tps": self.peak_tps,
            "tps_history": self.tps_history,
        }


class AutoscaleTest:
    """Document Intelligence Autoscale Test Runner"""
    
    def __init__(self, config: TestConfig):
        self.config = config
        self.results = TestResults()
        self.sessions: List[aiohttp.ClientSession] = []
        
    async def _create_sessions(self):
        """Create multiple HTTP sessions for parallel requests"""
        for _ in range(self.config.num_sessions):
            connector = aiohttp.TCPConnector(
                limit=self.config.connections_per_session,
                limit_per_host=self.config.connections_per_session,
                ttl_dns_cache=300,
                force_close=False
            )
            session = aiohttp.ClientSession(connector=connector)
            self.sessions.append(session)
    
    async def _close_sessions(self):
        """Close all HTTP sessions"""
        for session in self.sessions:
            await session.close()
        self.sessions = []
    
    async def _send_request(self, session: aiohttp.ClientSession, url: str, 
                           headers: dict, body: dict):
        """Send a single analyze request"""
        try:
            async with session.post(url, headers=headers, json=body) as resp:
                if resp.status == 202:
                    self.results.success += 1
                elif resp.status == 429:
                    self.results.rate_limited += 1
                else:
                    self.results.errors += 1
        except Exception:
            self.results.errors += 1
    
    def _print_header(self):
        """Print test header"""
        print("=" * 70)
        print("🚀 Document Intelligence Autoscale Verification Test")
        print("=" * 70)
        print(f"Target TPS:     {self.config.target_tps}")
        print(f"Duration:       {self.config.duration_seconds}s")
        print(f"Sessions:       {self.config.num_sessions}")
        print(f"Connections:    {self.config.connections_per_session} per session")
        print(f"Model:          {self.config.model_id}")
        print(f"Endpoint:       {self.config.endpoint[:50]}...")
        print("=" * 70)
    
    def _print_progress(self, elapsed: float, window_tps: float, window_429: int):
        """Print progress line"""
        bar_len = int(window_tps / 10)
        bar = "█" * min(bar_len, 35) + "░" * max(0, 35 - bar_len)
        
        if window_tps >= 300:
            status = "🔥🔥🔥"
        elif window_tps >= 250:
            status = "🔥🔥"
        elif window_tps >= 200:
            status = "🔥"
        elif window_tps >= 100:
            status = "📈"
        else:
            status = "⏳"
        
        print(f"{status} [{elapsed:4.0f}s] TPS: {window_tps:6.1f} |{bar}| "
              f"✓{self.results.success:7} ✗{window_429:5} Peak:{self.results.peak_tps:.0f}")
    
    def _print_results(self):
        """Print final results"""
        print("\n" + "=" * 70)
        print("📊 FINAL RESULTS")
        print("=" * 70)
        print(f"Duration:        {self.results.duration:.1f}s")
        print(f"Total Sent:      {self.results.total_requests:,}")
        print(f"Success:         {self.results.success:,}")
        print(f"Rate Limited:    {self.results.rate_limited:,} "
              f"({self.results.rate_limited/max(1,self.results.total_requests)*100:.1f}%)")
        print(f"Errors:          {self.results.errors}")
        print(f"Average TPS:     {self.results.average_tps:.1f}")
        print(f"🏆 Peak TPS:      {self.results.peak_tps:.1f}")
        print("=" * 70)
        
        # Scaling analysis
        if len(self.results.tps_history) >= 6:
            initial_avg = sum(h["tps"] for h in self.results.tps_history[:3]) / 3
            final_avg = sum(h["tps"] for h in self.results.tps_history[-3:]) / 3
            
            print(f"\n📈 Scaling Analysis:")
            print(f"   Initial TPS (first 30s): {initial_avg:.1f}")
            print(f"   Final TPS (last 30s):    {final_avg:.1f}")
            if initial_avg > 0:
                print(f"   Improvement:             {((final_avg/initial_avg)-1)*100:.1f}%")
        
        # Status message
        if self.results.peak_tps >= 300:
            print("\n🎉 SUCCESS: Achieved 300+ TPS! Autoscaling is working great!")
        elif self.results.peak_tps >= 250:
            print("\n✅ GOOD: Very close to 300 TPS target!")
        elif self.results.peak_tps >= 200:
            print("\n👍 OK: Reached 200+ TPS - autoscaling is active")
        elif self.results.peak_tps >= 100:
            print("\n⚠️  PARTIAL: Scaling occurred but limited")
        else:
            print("\n❌ LOW: May need more time for autoscaling to activate")
    
    def save_results(self):
        """Save results to JSON file"""
        output_dir = Path(self.config.output_dir)
        output_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = output_dir / f"autoscale_test_{timestamp}.json"
        
        report = {
            "timestamp": datetime.now().isoformat(),
            "config": {
                "target_tps": self.config.target_tps,
                "duration_seconds": self.config.duration_seconds,
                "num_sessions": self.config.num_sessions,
                "connections_per_session": self.config.connections_per_session,
                "model_id": self.config.model_id,
            },
            "results": self.results.to_dict(),
        }
        
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)
        
        print(f"\n📁 Results saved to: {output_path}")
        return output_path
    
    async def run(self):
        """Run the autoscale test"""
        url = (f"{self.config.endpoint}/documentintelligence/documentModels/"
               f"{self.config.model_id}:analyze?api-version={self.config.api_version}")
        headers = {
            "Ocp-Apim-Subscription-Key": self.config.api_key,
            "Content-Type": "application/json"
        }
        body = {"urlSource": self.config.sample_document_url}
        
        self._print_header()
        
        await self._create_sessions()
        
        try:
            self.results.start_time = time.time()
            test_end = self.results.start_time + self.config.duration_seconds
            interval = 1.0 / self.config.target_tps
            
            tasks = []
            last_report = self.results.start_time
            last_success = 0
            last_429 = 0
            session_idx = 0
            
            while time.time() < test_end:
                # Round-robin across sessions
                session = self.sessions[session_idx % self.config.num_sessions]
                session_idx += 1
                
                task = asyncio.create_task(
                    self._send_request(session, url, headers, body)
                )
                tasks.append(task)
                
                now = time.time()
                if now - last_report >= self.config.report_interval:
                    elapsed = now - self.results.start_time
                    window_success = self.results.success - last_success
                    window_429 = self.results.rate_limited - last_429
                    window_tps = window_success / self.config.report_interval
                    
                    self.results.peak_tps = max(self.results.peak_tps, window_tps)
                    self.results.tps_history.append({
                        "elapsed": elapsed,
                        "tps": window_tps,
                        "success": self.results.success,
                        "rate_limited": window_429,
                    })
                    
                    self._print_progress(elapsed, window_tps, window_429)
                    
                    last_report = now
                    last_success = self.results.success
                    last_429 = self.results.rate_limited
                
                await asyncio.sleep(interval)
            
            print("\n⏳ Waiting for pending requests...")
            await asyncio.gather(*tasks, return_exceptions=True)
            
            self.results.end_time = time.time()
            
        finally:
            await self._close_sessions()
        
        self._print_results()
        return self.results


def parse_args():
    """Parse command line arguments"""
    parser = argparse.ArgumentParser(
        description="Document Intelligence Autoscale Verification Test",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python autoscale_test.py                    # Default: 300 TPS, 5 minutes
  python autoscale_test.py --tps 500          # Higher load test
  python autoscale_test.py --duration 600     # Longer test (10 minutes)
  python autoscale_test.py --tps 200 --duration 120  # Quick test
        """
    )
    
    parser.add_argument(
        "--tps", type=int, default=300,
        help="Target TPS (transactions per second). Default: 300"
    )
    parser.add_argument(
        "--duration", type=int, default=300,
        help="Test duration in seconds. Default: 300 (5 minutes)"
    )
    parser.add_argument(
        "--sessions", type=int, default=10,
        help="Number of HTTP sessions. Default: 10"
    )
    parser.add_argument(
        "--connections", type=int, default=200,
        help="Connections per session. Default: 200"
    )
    parser.add_argument(
        "--model", type=str, default="prebuilt-layout",
        help="Model ID to use. Default: prebuilt-layout"
    )
    parser.add_argument(
        "--no-save", action="store_true",
        help="Don't save results to file"
    )
    
    return parser.parse_args()


async def main():
    """Main entry point"""
    args = parse_args()
    
    try:
        config = TestConfig(
            target_tps=args.tps,
            duration_seconds=args.duration,
            num_sessions=args.sessions,
            connections_per_session=args.connections,
            model_id=args.model,
        )
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
        sys.exit(1)
    
    test = AutoscaleTest(config)
    
    try:
        results = await test.run()
        
        if not args.no_save:
            test.save_results()
        
        # Exit code based on results
        if results.peak_tps >= 200:
            sys.exit(0)  # Success
        else:
            sys.exit(1)  # Did not reach minimum threshold
            
    except KeyboardInterrupt:
        print("\n\n⚠️  Test interrupted by user")
        test._print_results()
        if not args.no_save:
            test.save_results()
        sys.exit(130)


if __name__ == "__main__":
    asyncio.run(main())
