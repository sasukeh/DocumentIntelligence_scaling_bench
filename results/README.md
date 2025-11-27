# Results

このディレクトリには負荷テストの結果が保存されます。

## ファイル命名規則

- `load_test_results_YYYYMMDD_HHMMSS.json` - テスト結果のJSON
- `load_test_results_YYYYMMDD_HHMMSS.png` - TPSグラフ（オプション）

## 結果の分析

```bash
python analyze_results.py results/load_test_results_YYYYMMDD_HHMMSS.json --graph
```
