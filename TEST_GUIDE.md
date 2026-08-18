# Document Intelligence Autoscale Verification - Test Execution Guide

## Quick Start

### 1. Environment Setup

```bash
# Navigate to repository
cd di_eval_p

# Create virtual environment
python -m venv .venv

# Activate virtual environment
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables

```bash
# Create .env file
cp .env.example .env

# Edit .env file
# Set DI_ENDPOINT and DI_KEY
```

Information to obtain from Azure Portal:
- **DI_ENDPOINT**: Document Intelligence resource "Endpoint"
- **DI_KEY**: Document Intelligence resource "Key"

### 3. Connection Test

```bash
# Verify connection
python quick_test.py

# Test rate limiting behavior
python quick_test.py --rate-limit
```

---

## Test Scenarios

### Scenario 1: Baseline Measurement (Recommended: Run First)

Verify normal operation below the default 15 TPS limit:

```bash
python load_test.py --tps 10 --duration 30 --warmup 0
```

Expected Results:
- Success rate: Close to 100%
- 429 errors: Nearly 0

### Scenario 2: Autoscale Verification (Load Exceeding 15 TPS)

Apply load exceeding 15 TPS to verify autoscaling behavior:

```bash
python load_test.py --tps 30 --duration 180 --warmup 60
```

Expected Results:
- First 1-2 minutes: 429 errors occur
- After: 429 errors decrease as scaling completes
- Finally: Stabilizes near 30 TPS

### Scenario 3: 60 TPS Load Test (Customer Target)

Verify if autoscaling can handle 60 TPS load:

```bash
python load_test.py --tps 60 --duration 300 --warmup 120
```

Expected Results:
- During warmup: TPS gradually increases
- Main test: Reaches approximately 60 TPS
- Note: Full scale-up may take up to 5 minutes

### Scenario 4: High-Performance Test (200+ TPS)

For testing high TPS scenarios, use the autoscale_test.py script:

```bash
# Target 300 TPS for 5 minutes
python autoscale_test.py --tps 300 --duration 300

# Higher load test
python autoscale_test.py --tps 500 --duration 600
```

### Scenario 5: Long Duration Test

Measure time for autoscale to fully stabilize:

```bash
python load_test.py --tps 60 --duration 600 --warmup 180
```

---

## Analyzing Results

### Check Test Results

```bash
# Analyze results file
python analyze_results.py results/load_test_results_YYYYMMDD_HHMMSS.json

# Generate graph as well
python analyze_results.py results/load_test_results_YYYYMMDD_HHMMSS.json --graph
```

### Key Points to Check

1. **Target TPS achieved**: Was the target TPS reached?
2. **429 Rate Limited**: Number and percentage of 429 errors
3. **TPS Over Time**: TPS trends over time
4. **Scaling Phases**: Detection of scaling phases

---

## Troubleshooting

### Problem: Too Many 429 Errors

**Cause**: Autoscaling not keeping up with demand

**Solutions**:
1. Increase warmup time: `--warmup 180`
2. Lower target TPS: `--tps 40`
3. Gradually increase load (multiple test runs)

### Problem: Autoscaling Not Detected

**Check**:
1. Verify autoscaling is enabled in Azure Portal
2. Confirm load exceeds 15 TPS
3. Verify using Standard (S0) tier

**How to verify in Azure Portal**:
1. Open Document Intelligence resource
2. Select "Monitoring" → "Metrics"
3. Check "Transactions" metric

### Problem: Connection Errors

**401 Unauthorized**:
- Verify API key is correct
- Check if key has expired

**404 Not Found**:
- Verify endpoint URL is correct
- Ensure URL ends with `/`

**Timeout**:
- Check network connection
- Increase wait time if Azure region is distant

---

## Azure Portal Configuration

### Enabling Autoscale

1. Log in to Azure Portal
2. Open Document Intelligence resource
3. Check "Features" section on "Overview" page
4. Verify "Auto scaling" is "Enabled"

### Checking Current Limits

1. Go to resource's "Monitoring" → "Metrics"
2. Add "TransactionsPerSecondLimit" metric
3. Check current limit value

---

## Sample Report

After testing, you can share the following information with customers:

```
========================================
Document Intelligence Autoscale Test Report
========================================

Test Configuration:
  - Target TPS: 60
  - Duration: 300 seconds
  - Warmup: 120 seconds
  - Model: prebuilt-layout

Results:
  - Total Requests: 18,000
  - Successful: 17,500 (97.2%)
  - Rate Limited: 450 (2.5%)
  - Actual TPS Achieved: 58.3

Autoscaling Behavior:
  - Scaling detected: YES
  - Time to stabilize: ~3 minutes
  - Peak TPS achieved: 59.8

Conclusion:
  Autoscaling feature is working correctly.
  For loads around 60 TPS, stable processing is
  possible after approximately 3 minutes of warmup.
========================================
```

---

## Additional Resources

- [Document Intelligence Service Limits](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/service-limits)
- [Autoscale Configuration](https://learn.microsoft.com/en-us/azure/ai-services/autoscale)
- [Best Practices](https://learn.microsoft.com/en-us/azure/ai-services/document-intelligence/service-limits#detailed-description-quota-adjustment-and-best-practices)
