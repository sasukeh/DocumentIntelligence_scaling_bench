"""
Metrics Collection and Analysis Module

Collects load test results and generates analysis reports.
"""

import statistics
import time
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional


@dataclass
class TestResult:
    """Individual test result"""
    timestamp: float
    latency_ms: float
    success: bool
    status_code: int
    retry_count: int
    error_message: str = ""


class MetricsCollector:
    """
    Class for collecting metrics and calculating statistics
    """
    
    def __init__(self):
        self.results: List[TestResult] = []
        self.start_time: Optional[float] = None
        self.end_time: Optional[float] = None
        
        # TPS tracking by time
        self._requests_per_second: Dict[int, int] = defaultdict(int)
        self._rate_limits_per_second: Dict[int, int] = defaultdict(int)
        
    def record_success(self, metrics) -> None:
        """Record successful request"""
        if self.start_time is None:
            self.start_time = time.time()
            
        result = TestResult(
            timestamp=metrics.start_time,
            latency_ms=metrics.latency_ms,
            success=True,
            status_code=200,
            retry_count=metrics.retry_count
        )
        self.results.append(result)
        
        # TPS tracking
        second = int(metrics.start_time)
        self._requests_per_second[second] += 1
        
        self.end_time = time.time()
        
    def record_error(self, error: Exception) -> None:
        """Record error"""
        if self.start_time is None:
            self.start_time = time.time()
            
        current_time = time.time()
        
        # Determine error type
        status_code = 0
        error_message = str(error)
        
        if "429" in error_message or "Rate" in error_message.lower():
            status_code = 429
            second = int(current_time)
            self._rate_limits_per_second[second] += 1
            
        result = TestResult(
            timestamp=current_time,
            latency_ms=0,
            success=False,
            status_code=status_code,
            retry_count=0,
            error_message=error_message
        )
        self.results.append(result)
        
        self.end_time = time.time()
        
    def get_latencies(self) -> List[float]:
        """Get latency list of successful requests"""
        return [r.latency_ms for r in self.results if r.success and r.latency_ms > 0]
        
    def get_success_count(self) -> int:
        """Get number of successful requests"""
        return sum(1 for r in self.results if r.success)
        
    def get_rate_limit_count(self) -> int:
        """Get number of 429 errors"""
        return sum(1 for r in self.results if r.status_code == 429)
        
    def get_other_error_count(self) -> int:
        """Get number of other errors"""
        return sum(1 for r in self.results if not r.success and r.status_code != 429)
        
    def calculate_percentile(self, percentile: float) -> float:
        """Calculate latency at specified percentile"""
        latencies = self.get_latencies()
        if not latencies:
            return 0.0
            
        sorted_latencies = sorted(latencies)
        index = int(len(sorted_latencies) * percentile / 100)
        index = min(index, len(sorted_latencies) - 1)
        return sorted_latencies[index]
        
    def get_tps_over_time(self, bucket_seconds: int = 10) -> List[Dict[str, Any]]:
        """
        Get TPS transition over time
        
        Args:
            bucket_seconds: Size of time bucket for aggregation (seconds)
            
        Returns:
            List of TPS information per time bucket
        """
        if not self.results:
            return []
            
        min_time = min(r.timestamp for r in self.results)
        max_time = max(r.timestamp for r in self.results)
        
        tps_data = []
        current_bucket = min_time
        
        while current_bucket < max_time:
            bucket_end = current_bucket + bucket_seconds
            
            # Count successful requests in this bucket
            success_count = sum(
                1 for r in self.results
                if r.success and current_bucket <= r.timestamp < bucket_end
            )
            
            # Count 429 errors in this bucket
            rate_limit_count = sum(
                1 for r in self.results
                if r.status_code == 429 and current_bucket <= r.timestamp < bucket_end
            )
            
            tps = success_count / bucket_seconds
            
            bucket_time = datetime.fromtimestamp(current_bucket)
            tps_data.append({
                "timestamp": bucket_time.strftime("%H:%M:%S"),
                "tps": round(tps, 2),
                "success_count": success_count,
                "rate_limit_count": rate_limit_count
            })
            
            current_bucket = bucket_end
            
        return tps_data
        
    def generate_report(
        self,
        target_tps: int,
        duration: int,
        warmup_duration: int
    ) -> Dict[str, Any]:
        """
        Generate test results report
        
        Args:
            target_tps: Target TPS
            duration: Test duration (seconds)
            warmup_duration: Warmup duration (seconds)
            
        Returns:
            Report dictionary
        """
        total_requests = len(self.results)
        successful = self.get_success_count()
        rate_limited = self.get_rate_limit_count()
        other_errors = self.get_other_error_count()
        
        # Actual test duration
        actual_duration = 0
        if self.start_time and self.end_time:
            actual_duration = self.end_time - self.start_time
            
        # Actual TPS
        actual_tps = successful / actual_duration if actual_duration > 0 else 0
        
        # Latency statistics
        latencies = self.get_latencies()
        latency_stats = {}
        if latencies:
            latency_stats = {
                "min": min(latencies),
                "max": max(latencies),
                "mean": statistics.mean(latencies),
                "median": statistics.median(latencies),
                "p50": self.calculate_percentile(50),
                "p90": self.calculate_percentile(90),
                "p95": self.calculate_percentile(95),
                "p99": self.calculate_percentile(99),
                "stdev": statistics.stdev(latencies) if len(latencies) > 1 else 0
            }
            
        # Success rate
        success_rate = (successful / total_requests * 100) if total_requests > 0 else 0
        
        # Retry statistics
        retry_counts = [r.retry_count for r in self.results if r.success]
        avg_retries = statistics.mean(retry_counts) if retry_counts else 0
        max_retries = max(retry_counts) if retry_counts else 0
        
        report = {
            "metadata": {
                "test_date": datetime.now().isoformat(),
                "target_tps": target_tps,
                "configured_duration": duration,
                "warmup_duration": warmup_duration,
                "actual_duration": round(actual_duration, 2)
            },
            "summary": {
                "total_requests": total_requests,
                "successful": successful,
                "rate_limited": rate_limited,
                "other_errors": other_errors,
                "success_rate": round(success_rate, 2),
                "actual_tps": round(actual_tps, 2),
                "target_tps_achieved": actual_tps >= target_tps * 0.9  # Consider achieved if >= 90%
            },
            "latency": latency_stats,
            "retry_stats": {
                "average_retries": round(avg_retries, 2),
                "max_retries": max_retries,
                "requests_with_retries": sum(1 for r in retry_counts if r > 0)
            },
            "tps_over_time": self.get_tps_over_time(bucket_seconds=10),
            "errors": self._collect_error_summary()
        }
        
        return report
        
    def _collect_error_summary(self) -> Dict[str, Any]:
        """Collect error summary"""
        error_counts = defaultdict(int)
        
        for result in self.results:
            if not result.success:
                # Categorize by simplifying error message
                if result.status_code == 429:
                    error_counts["429 Rate Limit"] += 1
                elif "timeout" in result.error_message.lower():
                    error_counts["Timeout"] += 1
                elif "connection" in result.error_message.lower():
                    error_counts["Connection Error"] += 1
                else:
                    error_counts["Other"] += 1
                    
        return dict(error_counts)


class RealTimeMetrics:
    """
    Class for tracking metrics in real-time
    
    Used for progress display during test execution
    """
    
    def __init__(self, window_seconds: int = 10):
        self.window_seconds = window_seconds
        self._requests: List[float] = []
        self._successes: List[float] = []
        self._rate_limits: List[float] = []
        
    def record_request(self, timestamp: float, success: bool, rate_limited: bool = False):
        """Record request"""
        self._requests.append(timestamp)
        
        if success:
            self._successes.append(timestamp)
        elif rate_limited:
            self._rate_limits.append(timestamp)
            
        # Cleanup old data
        self._cleanup(timestamp)
        
    def _cleanup(self, current_time: float):
        """Remove data outside window"""
        cutoff = current_time - self.window_seconds
        
        self._requests = [t for t in self._requests if t > cutoff]
        self._successes = [t for t in self._successes if t > cutoff]
        self._rate_limits = [t for t in self._rate_limits if t > cutoff]
        
    def get_current_tps(self) -> float:
        """Get current TPS (within window)"""
        return len(self._successes) / self.window_seconds
        
    def get_current_rate_limit_rate(self) -> float:
        """Get current 429 error rate"""
        total = len(self._requests)
        if total == 0:
            return 0.0
        return len(self._rate_limits) / total * 100
        
    def get_summary(self) -> Dict[str, float]:
        """Get current summary"""
        return {
            "current_tps": round(self.get_current_tps(), 2),
            "rate_limit_rate": round(self.get_current_rate_limit_rate(), 2),
            "requests_in_window": len(self._requests),
            "successes_in_window": len(self._successes),
            "rate_limits_in_window": len(self._rate_limits)
        }
