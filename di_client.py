"""
Document Intelligence Client - Exponential Backoff Retry Logic Implementation

This module handles async requests to Azure Document Intelligence API
and implements retry logic for 429 errors.
"""

import asyncio
import logging
import random
import time
from dataclasses import dataclass
from typing import Optional, Any, Dict

import aiohttp
from azure.core.credentials import AzureKeyCredential
from azure.ai.documentintelligence import DocumentIntelligenceClient as SyncClient
from azure.ai.documentintelligence.models import AnalyzeResult, AnalyzeDocumentRequest
from azure.core.exceptions import HttpResponseError

logger = logging.getLogger(__name__)


@dataclass
class RetryConfig:
    """Retry configuration"""
    max_retries: int = 5
    initial_delay: float = 1.0
    max_delay: float = 30.0
    exponential_base: float = 2.0
    jitter: bool = True
    
    def calculate_delay(self, attempt: int, retry_after: Optional[float] = None) -> float:
        """
        Calculate delay using Exponential Backoff
        
        Args:
            attempt: Current attempt number (starting from 0)
            retry_after: Wait time specified by server (seconds)
            
        Returns:
            Time to wait (seconds)
        """
        if retry_after is not None:
            return retry_after
            
        delay = self.initial_delay * (self.exponential_base ** attempt)
        delay = min(delay, self.max_delay)
        
        if self.jitter:
            # Add jitter (random variation) to prevent collision of simultaneous requests
            delay = delay * (0.5 + random.random())
            
        return delay


@dataclass
class RequestMetrics:
    """Request metrics"""
    start_time: float = 0.0
    end_time: float = 0.0
    latency_ms: float = 0.0
    status_code: int = 0
    retry_count: int = 0
    success: bool = False
    error_message: str = ""
    
    def calculate_latency(self):
        """Calculate latency"""
        if self.end_time > self.start_time:
            self.latency_ms = (self.end_time - self.start_time) * 1000


class RateLimitError(Exception):
    """429 Rate Limit error"""
    def __init__(self, message: str, retry_after: Optional[float] = None):
        super().__init__(message)
        self.retry_after = retry_after


class DocumentIntelligenceClient:
    """
    Document Intelligence API client
    
    Implements retry logic with Exponential Backoff
    """
    
    def __init__(
        self,
        endpoint: str,
        api_key: str,
        retry_config: Optional[RetryConfig] = None
    ):
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.retry_config = retry_config or RetryConfig()
        self._session: Optional[aiohttp.ClientSession] = None
        
        # Azure SDK client (sync version)
        self._sync_client = SyncClient(
            endpoint=endpoint,
            credential=AzureKeyCredential(api_key)
        )
        
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "Ocp-Apim-Subscription-Key": self.api_key,
                    "Content-Type": "application/json"
                }
            )
        return self._session
        
    async def close(self):
        """Clean up resources"""
        if self._session and not self._session.closed:
            await self._session.close()
            
    async def analyze_document(
        self,
        model_id: str,
        document_bytes: bytes,
    ) -> RequestMetrics:
        """
        Analyze document from byte data
        
        Args:
            model_id: Model ID to use
            document_bytes: Document byte data
            
        Returns:
            RequestMetrics: Request metrics
        """
        metrics = RequestMetrics(start_time=time.time())
        
        for attempt in range(self.retry_config.max_retries + 1):
            try:
                # Execute analysis using Azure SDK
                poller = self._sync_client.begin_analyze_document(
                    model_id=model_id,
                    body=document_bytes,
                    content_type="application/pdf"
                )
                
                # Wait for result (polling)
                result = await self._poll_result_async(poller, metrics)
                
                metrics.end_time = time.time()
                metrics.calculate_latency()
                metrics.success = True
                metrics.retry_count = attempt
                
                return metrics
                
            except HttpResponseError as e:
                metrics.status_code = e.status_code or 0
                
                if e.status_code == 429:
                    # Rate Limit error
                    retry_after = self._extract_retry_after(e)
                    metrics.error_message = f"Rate limited (429). Retry after: {retry_after}s"
                    
                    if attempt < self.retry_config.max_retries:
                        delay = self.retry_config.calculate_delay(attempt, retry_after)
                        logger.warning(
                            f"Rate limited (attempt {attempt + 1}). "
                            f"Waiting {delay:.1f}s before retry..."
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        metrics.end_time = time.time()
                        metrics.calculate_latency()
                        metrics.error_message = f"Rate limit exceeded after {attempt + 1} attempts"
                        raise RateLimitError(metrics.error_message, retry_after)
                else:
                    # Other errors
                    metrics.end_time = time.time()
                    metrics.calculate_latency()
                    metrics.error_message = str(e)
                    raise
                    
            except Exception as e:
                metrics.end_time = time.time()
                metrics.calculate_latency()
                metrics.error_message = str(e)
                raise
                
        return metrics
        
    async def analyze_document_from_url(
        self,
        model_id: str,
        document_url: str,
    ) -> RequestMetrics:
        """
        Analyze document from URL
        
        Args:
            model_id: Model ID to use
            document_url: Document URL
            
        Returns:
            RequestMetrics: Request metrics
        """
        metrics = RequestMetrics(start_time=time.time())
        
        for attempt in range(self.retry_config.max_retries + 1):
            try:
                # Execute analysis using Azure SDK
                poller = self._sync_client.begin_analyze_document(
                    model_id=model_id,
                    body=AnalyzeDocumentRequest(url_source=document_url)
                )
                
                # Wait for result (polling)
                result = await self._poll_result_async(poller, metrics)
                
                metrics.end_time = time.time()
                metrics.calculate_latency()
                metrics.success = True
                metrics.retry_count = attempt
                
                return metrics
                
            except HttpResponseError as e:
                metrics.status_code = e.status_code or 0
                
                if e.status_code == 429:
                    # Rate Limit error
                    retry_after = self._extract_retry_after(e)
                    
                    if attempt < self.retry_config.max_retries:
                        delay = self.retry_config.calculate_delay(attempt, retry_after)
                        logger.warning(
                            f"Rate limited (attempt {attempt + 1}). "
                            f"Waiting {delay:.1f}s before retry..."
                        )
                        await asyncio.sleep(delay)
                        continue
                    else:
                        metrics.end_time = time.time()
                        metrics.calculate_latency()
                        metrics.error_message = f"Rate limit exceeded after {attempt + 1} attempts"
                        raise RateLimitError(metrics.error_message, retry_after)
                else:
                    # Other errors
                    metrics.end_time = time.time()
                    metrics.calculate_latency()
                    metrics.error_message = str(e)
                    raise
                    
            except Exception as e:
                metrics.end_time = time.time()
                metrics.calculate_latency()
                metrics.error_message = str(e)
                raise
                
        return metrics
        
    async def _poll_result_async(self, poller, metrics: RequestMetrics) -> AnalyzeResult:
        """
        Execute polling asynchronously
        
        Document Intelligence analysis is performed asynchronously,
        so polling is required until the result is ready.
        """
        # Poll at minimum 2 second intervals (Microsoft recommendation)
        polling_interval = 2.0
        
        while not poller.done():
            await asyncio.sleep(polling_interval)
            
            try:
                # Check status
                poller.status()
            except HttpResponseError as e:
                if e.status_code == 429:
                    # GET requests can also be rate limited
                    retry_after = self._extract_retry_after(e)
                    delay = max(retry_after or 5.0, polling_interval)
                    logger.warning(f"Polling rate limited. Waiting {delay:.1f}s...")
                    await asyncio.sleep(delay)
                else:
                    raise
                    
        return poller.result()
        
    def _extract_retry_after(self, error: HttpResponseError) -> Optional[float]:
        """
        Extract Retry-After header from error response
        """
        if hasattr(error, 'response') and error.response:
            retry_after = error.response.headers.get('Retry-After')
            if retry_after:
                try:
                    return float(retry_after)
                except ValueError:
                    pass
        return None


class SimpleDocumentIntelligenceClient:
    """
    Simple Document Intelligence client (direct REST API version)
    
    Use when finer control is needed
    """
    
    def __init__(
        self,
        endpoint: str,
        api_key: str,
        retry_config: Optional[RetryConfig] = None
    ):
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.retry_config = retry_config or RetryConfig()
        self._session: Optional[aiohttp.ClientSession] = None
        
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session"""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
        
    async def close(self):
        """Cleanup resources"""
        if self._session and not self._session.closed:
            await self._session.close()
            
    async def analyze_document_from_url(
        self,
        model_id: str,
        document_url: str,
        fire_and_forget: bool = False,
    ) -> RequestMetrics:
        """
        Analyze document by directly calling REST API
        
        Args:
            model_id: Model ID to use
            document_url: URL of document to analyze
            fire_and_forget: If True, return immediately after POST (don't wait for result)
        """
        metrics = RequestMetrics(start_time=time.time())
        session = await self._get_session()
        
        analyze_url = f"{self.endpoint}/documentintelligence/documentModels/{model_id}:analyze"
        params = {"api-version": "2024-11-30"}
        headers = {
            "Ocp-Apim-Subscription-Key": self.api_key,
            "Content-Type": "application/json"
        }
        body = {"urlSource": document_url}
        
        for attempt in range(self.retry_config.max_retries + 1):
            try:
                # POST: Start analysis
                async with session.post(
                    analyze_url,
                    params=params,
                    headers=headers,
                    json=body
                ) as response:
                    metrics.status_code = response.status
                    
                    if response.status == 202:
                        # Success - analysis started
                        metrics.end_time = time.time()
                        metrics.calculate_latency()
                        metrics.success = True
                        metrics.retry_count = attempt
                        
                        # Fire and forget mode: return immediately without polling
                        if fire_and_forget:
                            return metrics
                        
                        # Normal mode: wait for result
                        operation_location = response.headers.get("Operation-Location")
                        
                        if operation_location:
                            # Poll to get result
                            result = await self._poll_operation(
                                session, operation_location, headers, metrics
                            )
                            
                            metrics.end_time = time.time()
                            metrics.calculate_latency()
                            
                            return metrics
                            
                    elif response.status == 429:
                        # Rate Limit
                        retry_after = response.headers.get("Retry-After")
                        retry_after_float = float(retry_after) if retry_after else None
                        
                        if attempt < self.retry_config.max_retries:
                            delay = self.retry_config.calculate_delay(attempt, retry_after_float)
                            logger.warning(
                                f"Rate limited (attempt {attempt + 1}). "
                                f"Waiting {delay:.1f}s..."
                            )
                            await asyncio.sleep(delay)
                            continue
                        else:
                            metrics.end_time = time.time()
                            metrics.calculate_latency()
                            metrics.error_message = "Rate limit exceeded"
                            raise RateLimitError(metrics.error_message, retry_after_float)
                            
                    else:
                        # Other errors
                        error_text = await response.text()
                        metrics.end_time = time.time()
                        metrics.calculate_latency()
                        metrics.error_message = f"HTTP {response.status}: {error_text}"
                        raise Exception(metrics.error_message)
                        
            except aiohttp.ClientError as e:
                metrics.end_time = time.time()
                metrics.calculate_latency()
                metrics.error_message = str(e)
                raise
                
        return metrics
        
    async def _poll_operation(
        self,
        session: aiohttp.ClientSession,
        operation_url: str,
        headers: Dict[str, str],
        metrics: RequestMetrics
    ) -> Dict[str, Any]:
        """
        Poll for operation completion
        """
        polling_interval = 2.0  # Minimum 2 second interval (Microsoft recommendation)
        max_polls = 300  # Maximum 10 minutes (600 seconds)
        
        for _ in range(max_polls):
            await asyncio.sleep(polling_interval)
            
            async with session.get(operation_url, headers=headers) as response:
                if response.status == 429:
                    # Polling can also be rate limited
                    retry_after = response.headers.get("Retry-After")
                    delay = float(retry_after) if retry_after else 5.0
                    await asyncio.sleep(delay)
                    continue
                    
                if response.status == 200:
                    result = await response.json()
                    status = result.get("status")
                    
                    if status == "succeeded":
                        return result
                    elif status == "failed":
                        raise Exception(f"Analysis failed: {result.get('error')}")
                    # Continue if running or notStarted
                    
                else:
                    error_text = await response.text()
                    raise Exception(f"Polling failed: HTTP {response.status}: {error_text}")
                    
        raise Exception("Polling timeout exceeded")
