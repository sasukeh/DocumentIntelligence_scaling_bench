# Document Intelligence Autoscale Verification Tool

A tool for verifying that Azure Document Intelligence's autoscaling feature is working correctly.

[日本語版 README はこちら](./README.ja.md)

## Background

Azure Document Intelligence has a default limit of 15 TPS (Transactions Per Second), but can scale up to 1000 TPS with autoscaling enabled. However, scaling up may take up to 5 minutes.

This tool verifies:
- Whether autoscaling is working correctly
- Behavior when 429 errors (Rate Limit) occur
- Time required for scale-up
- Effectiveness of retry logic

## Prerequisites

- Python 3.9+
- Azure Document Intelligence resource (Standard Tier with autoscaling enabled)
- Azure CLI (optional, for resource creation)
- Test PDF files (optional, online samples available)

## Quick Start

### 1. Clone and Setup

```bash
cd di_eval_p

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment

#### Option A: Use existing Azure resource

```bash
# Interactive setup (recommended)
python scripts/setup_env.py

# Or manually copy and edit
cp .env.example .env
# Edit .env with your endpoint and key
```

#### Option B: Create new Azure resource

```bash
# Create Document Intelligence resource with Azure CLI
bash scripts/create_azure_resources.sh
```

### 3. Verify Connection

```bash
python quick_test.py
```

### 4. Run Load Test

```bash
# Default: 60 TPS for 60 seconds with 30s warmup
python load_test.py

# Custom configuration
python load_test.py --tps 60 --duration 300 --warmup 120

# High-performance autoscale test (recommended for verifying 300+ TPS)
python autoscale_test.py --tps 300 --duration 300
```

### 5. Analyze Results

```bash
python analyze_results.py results/load_test_results_*.json --graph
```

## Command Reference

### autoscale_test.py

High-performance autoscale verification script using multi-session parallel requests.
Best for testing high TPS scenarios (200+ TPS).

| Option | Description | Default |
|--------|-------------|---------|
| `--tps` | Target TPS | 300 |
| `--duration` | Test duration in seconds | 300 |
| `--sessions` | Number of HTTP sessions | 10 |
| `--connections` | Connections per session | 200 |
| `--model` | Model ID to use | `prebuilt-layout` |
| `--no-save` | Don't save results to file | false |

```bash
# Default: 300 TPS for 5 minutes
python autoscale_test.py

# High load test
python autoscale_test.py --tps 500 --duration 600

# Quick verification
python autoscale_test.py --tps 200 --duration 120
```

### load_test.py

Main load testing script.

| Option | Description | Default |
|--------|-------------|---------|
| `--tps` | Target TPS (Transactions Per Second) | 60 |
| `--duration` | Test duration in seconds | 60 |
| `--warmup` | Warmup duration in seconds | 30 |
| `--workers` | Number of concurrent workers | 30 |
| `--doc-path` | Path to test document | `samples/sample.pdf` |
| `--model` | Model ID to use | `prebuilt-layout` |
| `--output` | Output file path | `results/load_test_results.json` |

### analyze_results.py

Analyze test results and generate reports.

```bash
# Basic analysis
python analyze_results.py results/load_test_results.json

# With graph generation
python analyze_results.py results/load_test_results.json --graph
```

### quick_test.py

Quick connection and rate limit test.

```bash
# Connection test only
python quick_test.py

# Include rate limit test
python quick_test.py --rate-limit
```

## Test Scenarios

### Scenario 1: Baseline Test (Run First)

Verify normal operation below the default 15 TPS limit:

```bash
python load_test.py --tps 10 --duration 30 --warmup 0
```

Expected: ~100% success rate, minimal 429 errors

### Scenario 2: Autoscale Verification

Test with load exceeding 15 TPS to verify autoscaling:

```bash
python load_test.py --tps 30 --duration 180 --warmup 60
```

Expected:
- First 1-2 minutes: 429 errors occur
- After: Errors decrease as scaling completes
- Final: Stabilizes near 30 TPS

### Scenario 3: Target Load Test (60 TPS)

Test whether autoscaling can handle 60 TPS:

```bash
python load_test.py --tps 60 --duration 300 --warmup 120
```

Expected:
- Warmup: Gradual TPS increase
- Main test: Reaches ~60 TPS
- Note: Full scale-up may take up to 5 minutes

## Project Structure

```
di_eval_p/
├── README.md              # This file (English)
├── README.ja.md           # Japanese version
├── LICENSE                # MIT License
├── CONTRIBUTING.md        # Contribution guide
├── TEST_GUIDE.md          # Detailed test guide
├── requirements.txt       # Python dependencies
├── .env.example           # Environment template
├── .gitignore
├── autoscale_test.py      # High-performance autoscale test
├── load_test.py           # Main load test script
├── di_client.py           # DI client with retry logic
├── metrics.py             # Metrics collection/analysis
├── analyze_results.py     # Results analysis script
├── quick_test.py          # Quick connection test
├── scripts/
│   ├── create_azure_resources.sh  # Azure resource creation
│   ├── cleanup_azure_resources.sh # Azure resource cleanup
│   ├── setup_env.sh              # Environment setup (bash)
│   └── setup_env.py              # Environment setup (Python)
├── samples/               # Sample documents
└── results/               # Test results output
```

## Best Practices

Based on Microsoft documentation:

1. **Implement retry logic** - Use Exponential Backoff for 429 errors
2. **Gradual load increase** - Avoid sudden load spikes
3. **Enable autoscaling** - Configure in Azure Portal
4. **GET request intervals** - Wait at least 2 seconds between result polling

## Output Example

```
========================================
Document Intelligence Load Test Results
========================================
Test Duration: 300 seconds
Target TPS: 60

Summary:
--------
Total Requests: 18000
Successful: 17500 (97.2%)
Failed (429): 450 (2.5%)
Other Errors: 50 (0.3%)

Latency (ms):
  P50: 1200
  P95: 2500
  P99: 4000
  Max: 8500

Autoscaling Analysis:
  Scaling detected: YES
  Time to stabilize: ~3 minutes
  Peak TPS achieved: 59.8
========================================
```

## Troubleshooting

### Too many 429 errors

**Cause**: Autoscaling not keeping up

**Solutions**:
1. Increase warmup time: `--warmup 180`
2. Lower target TPS: `--tps 40`
3. Run multiple tests with gradual increase

### Autoscaling not detected

**Check**:
1. Autoscaling is enabled in Azure Portal
2. Load exceeds 15 TPS
3. Using Standard (S0) tier

### Connection errors

**401 Unauthorized**: Check API key validity

**404 Not Found**: Verify endpoint URL

**Timeout**: Check network connection

## References

- [Document Intelligence Service Limits](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/service-limits)
- [Autoscale Configuration](https://learn.microsoft.com/en-us/azure/ai-services/autoscale)
- [Best Practices](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/service-limits#detailed-description-quota-adjustment-and-best-practices)

## License

MIT License
