# Results

This directory stores load test results.

## File Naming Convention

- `load_test_results_YYYYMMDD_HHMMSS.json` - Test results in JSON format
- `load_test_results_YYYYMMDD_HHMMSS.png` - TPS graph (optional)
- `autoscale_test_YYYYMMDD_HHMMSS.json` - Autoscale test results

## Analyzing Results

```bash
python analyze_results.py results/load_test_results_YYYYMMDD_HHMMSS.json --graph
```

## Result File Structure

```json
{
  "timestamp": "2025-01-01T12:00:00",
  "config": {
    "target_tps": 60,
    "duration_seconds": 300
  },
  "results": {
    "success": 17500,
    "rate_limited": 450,
    "errors": 50,
    "average_tps": 58.3,
    "peak_tps": 59.8
  }
}
```
