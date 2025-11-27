"""
Quick Test Script

For verifying environment configuration and connection.
"""

import asyncio
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from di_client import DocumentIntelligenceClient, RetryConfig

load_dotenv()
console = Console()


async def test_connection():
    """Connection test - send a single request to verify"""
    
    endpoint = os.getenv("DI_ENDPOINT")
    api_key = os.getenv("DI_KEY")
    
    if not endpoint or not api_key:
        console.print("[red]Error: DI_ENDPOINT and DI_KEY must be set in .env file[/red]")
        console.print("\nPlease copy .env.example to .env and fill in your credentials:")
        console.print("  cp .env.example .env")
        return False
        
    console.print("[bold]Testing Document Intelligence connection...[/bold]")
    console.print(f"  Endpoint: {endpoint}")
    
    retry_config = RetryConfig(max_retries=3)
    client = DocumentIntelligenceClient(
        endpoint=endpoint,
        api_key=api_key,
        retry_config=retry_config
    )
    
    try:
        # Use online sample
        sample_url = "https://raw.githubusercontent.com/Azure-Samples/cognitive-services-REST-api-samples/master/curl/form-recognizer/sample-layout.pdf"
        
        console.print("\n[cyan]Sending test request...[/cyan]")
        result = await client.analyze_document_from_url(
            model_id="prebuilt-layout",
            document_url=sample_url
        )
        
        if result.success:
            console.print("\n[green]✓ Connection successful![/green]")
            console.print(f"  Latency: {result.latency_ms:.0f}ms")
            console.print(f"  Retries: {result.retry_count}")
            return True
        else:
            console.print(f"\n[red]✗ Request failed: {result.error_message}[/red]")
            return False
            
    except Exception as e:
        console.print(f"\n[red]✗ Connection failed: {e}[/red]")
        
        if "401" in str(e):
            console.print("  → API key may be invalid")
        elif "404" in str(e):
            console.print("  → Endpoint may be incorrect")
        elif "429" in str(e):
            console.print("  → Rate limited - try again later")
            
        return False
        
    finally:
        await client.close()


async def test_rate_limit():
    """Rate limit test - send multiple requests rapidly"""
    
    endpoint = os.getenv("DI_ENDPOINT")
    api_key = os.getenv("DI_KEY")
    
    if not endpoint or not api_key:
        console.print("[red]Error: DI_ENDPOINT and DI_KEY must be set[/red]")
        return
        
    console.print("\n[bold]Testing rate limit behavior...[/bold]")
    console.print("  Sending 20 requests rapidly to trigger 429 errors")
    
    retry_config = RetryConfig(max_retries=0)  # No retries
    client = DocumentIntelligenceClient(
        endpoint=endpoint,
        api_key=api_key,
        retry_config=retry_config
    )
    
    sample_url = "https://raw.githubusercontent.com/Azure-Samples/cognitive-services-REST-api-samples/master/curl/form-recognizer/sample-layout.pdf"
    
    success_count = 0
    rate_limit_count = 0
    error_count = 0
    
    try:
        tasks = []
        for i in range(20):
            task = client.analyze_document_from_url(
                model_id="prebuilt-layout",
                document_url=sample_url
            )
            tasks.append(task)
            
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        for result in results:
            if isinstance(result, Exception):
                if "429" in str(result):
                    rate_limit_count += 1
                else:
                    error_count += 1
            elif result.success:
                success_count += 1
            else:
                error_count += 1
                
        console.print(f"\n  Results:")
        console.print(f"    [green]Successful: {success_count}[/green]")
        console.print(f"    [yellow]Rate Limited (429): {rate_limit_count}[/yellow]")
        console.print(f"    [red]Other Errors: {error_count}[/red]")
        
        if rate_limit_count > 0:
            console.print("\n[cyan]Rate limiting is working as expected.[/cyan]")
            console.print("  The autoscaling feature should help reduce 429 errors over time.")
        else:
            console.print("\n[yellow]No rate limiting observed.[/yellow]")
            console.print("  Either TPS is below the limit, or autoscaling is already active.")
            
    finally:
        await client.close()


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Quick tests for Document Intelligence")
    parser.add_argument(
        "--rate-limit",
        action="store_true",
        help="Test rate limiting behavior"
    )
    
    args = parser.parse_args()
    
    asyncio.run(test_connection())
    
    if args.rate_limit:
        asyncio.run(test_rate_limit())


if __name__ == "__main__":
    main()
