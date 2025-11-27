# Document Intelligence オートスケール検証ツール

Azure Document Intelligence のオートスケール機能が正しく動作するかを検証するためのツールです。

[English README](./README.md)

## 背景

Azure Document Intelligence はデフォルトで 15 TPS（Transactions Per Second）の制限がありますが、オートスケールを有効にすることで最大 1000 TPS までスケールアップできます。ただし、スケールアップには最大5分程度かかる場合があります。

このツールは以下を検証します：
- オートスケールが正しく動作するか
- 429 エラー（Rate Limit）発生時の挙動
- スケールアップにかかる時間
- 再試行ロジックの効果

## 前提条件

- Python 3.9+
- Azure Document Intelligence リソース（Standard Tier、オートスケール有効）
- Azure CLI（オプション、リソース作成用）
- テスト用のPDFファイル（オプション、オンラインサンプル利用可）

## クイックスタート

### 1. セットアップ

```bash
cd di_eval_p

# 仮想環境を作成
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate  # Windows

# 依存関係をインストール
pip install -r requirements.txt
```

### 2. 環境設定

#### オプション A: 既存の Azure リソースを使用

```bash
# 対話形式でセットアップ（推奨）
python scripts/setup_env.py

# または手動でコピーして編集
cp .env.example .env
# .env をエンドポイントとキーで編集
```

#### オプション B: 新しい Azure リソースを作成

```bash
# Azure CLI で Document Intelligence リソースを作成
bash scripts/create_azure_resources.sh
```

### 3. 接続確認

```bash
python quick_test.py
```

### 4. 負荷テスト実行

```bash
# デフォルト: 60 TPS、60秒間、30秒のウォームアップ
python load_test.py

# カスタム設定
python load_test.py --tps 60 --duration 300 --warmup 120

# 高性能オートスケールテスト（300+ TPS検証に推奨）
python autoscale_test.py --tps 300 --duration 300
```

### 5. 結果分析

```bash
python analyze_results.py results/load_test_results_*.json --graph
```

## コマンドリファレンス

### autoscale_test.py

マルチセッション並列リクエストを使用した高性能オートスケール検証スクリプト。
高TPS（200+ TPS）のテストに最適です。

| オプション | 説明 | デフォルト |
|-----------|------|-----------|
| `--tps` | 目標TPS | 300 |
| `--duration` | テスト時間（秒） | 300 |
| `--sessions` | HTTPセッション数 | 10 |
| `--connections` | セッションあたりの接続数 | 200 |
| `--model` | 使用するモデル | `prebuilt-layout` |
| `--no-save` | 結果をファイルに保存しない | false |

```bash
# デフォルト: 300 TPS、5分間
python autoscale_test.py

# 高負荷テスト
python autoscale_test.py --tps 500 --duration 600

# 簡易確認
python autoscale_test.py --tps 200 --duration 120
```

### load_test.py

メインの負荷テストスクリプト。

| オプション | 説明 | デフォルト |
|-----------|------|-----------|
| `--tps` | 目標TPS（Transactions Per Second） | 60 |
| `--duration` | テスト時間（秒） | 60 |
| `--warmup` | ウォームアップ時間（秒） | 30 |
| `--workers` | 並行ワーカー数 | 30 |
| `--doc-path` | テスト用ドキュメントのパス | `samples/sample.pdf` |
| `--model` | 使用するモデル | `prebuilt-layout` |
| `--output` | 結果出力ファイル | `results/load_test_results.json` |

### analyze_results.py

テスト結果を分析してレポートを生成。

```bash
# 基本的な分析
python analyze_results.py results/load_test_results.json

# グラフも生成
python analyze_results.py results/load_test_results.json --graph
```

### quick_test.py

簡易接続テストとレートリミットテスト。

```bash
# 接続テストのみ
python quick_test.py

# レートリミットテストも含む
python quick_test.py --rate-limit
```

## テストシナリオ

### シナリオ1: ベースライン測定（最初に実行推奨）

デフォルトの 15 TPS 以下で正常に動作することを確認：

```bash
python load_test.py --tps 10 --duration 30 --warmup 0
```

期待結果：成功率 ~100%、429エラー ほぼ0

### シナリオ2: オートスケール検証

15 TPS を超える負荷をかけてオートスケールの動作を確認：

```bash
python load_test.py --tps 30 --duration 180 --warmup 60
```

期待結果：
- 最初の1-2分: 429エラーが発生
- その後: スケールアップにより429エラーが減少
- 最終的: 30 TPS 近くまで安定

### シナリオ3: 目標負荷テスト（60 TPS）

60 TPS の負荷でオートスケールが追従できるか確認：

```bash
python load_test.py --tps 60 --duration 300 --warmup 120
```

期待結果：
- ウォームアップ中: 徐々に TPS が増加
- 本番テスト: 60 TPS 付近まで到達
- 注意: フルスケールアップには最大5分かかる可能性あり

## プロジェクト構造

```
di_eval_p/
├── README.md              # 英語版README
├── README.ja.md           # このファイル（日本語）
├── LICENSE                # MIT ライセンス
├── CONTRIBUTING.md        # 貢献ガイド
├── TEST_GUIDE.md          # 詳細なテストガイド
├── requirements.txt       # Python 依存関係
├── .env.example           # 環境変数テンプレート
├── .gitignore
├── autoscale_test.py      # 高性能オートスケールテスト
├── load_test.py           # メインの負荷テストスクリプト
├── di_client.py           # 再試行ロジック実装クライアント
├── metrics.py             # メトリクス収集・分析モジュール
├── analyze_results.py     # 結果分析スクリプト
├── quick_test.py          # 簡易テストスクリプト
├── scripts/
│   ├── create_azure_resources.sh  # Azure リソース作成
│   ├── cleanup_azure_resources.sh # Azure リソース削除
│   ├── setup_env.sh              # 環境設定 (bash)
│   └── setup_env.py              # 環境設定 (Python)
├── samples/               # サンプルドキュメント
└── results/               # テスト結果出力先
```

## ベストプラクティス

Microsoft のドキュメントに基づく推奨事項：

1. **再試行ロジックの実装** - 429 エラー時は Exponential Backoff で再試行
2. **段階的な負荷増加** - 急激な負荷増加を避け、徐々に増やす
3. **オートスケールの有効化** - Azure Portal で設定
4. **GET リクエストの間隔** - 結果取得は最低2秒間隔を空ける

## 出力例

```
========================================
Document Intelligence Load Test Results
========================================
テスト時間: 300 秒
目標 TPS: 60

サマリー:
--------
合計リクエスト: 18000
成功: 17500 (97.2%)
失敗 (429): 450 (2.5%)
その他のエラー: 50 (0.3%)

レイテンシー (ms):
  P50: 1200
  P95: 2500
  P99: 4000
  Max: 8500

オートスケール分析:
  スケーリング検出: あり
  安定化までの時間: 約3分
  ピーク TPS: 59.8
========================================
```

## トラブルシューティング

### 429 エラーが多すぎる

**原因**: オートスケールが追いついていない

**対策**:
1. ウォームアップ時間を長くする: `--warmup 180`
2. 目標 TPS を下げる: `--tps 40`
3. 段階的に負荷を増やす（複数回のテスト実行）

### オートスケールが検出されない

**確認事項**:
1. Azure Portal でオートスケールが有効になっているか
2. 負荷が 15 TPS を超えているか
3. Standard (S0) プランを使用しているか

### 接続エラー

**401 Unauthorized**: API キーの有効性を確認

**404 Not Found**: エンドポイント URL を確認

**Timeout**: ネットワーク接続を確認

## 参考リンク

- [Document Intelligence サービスの制限](https://learn.microsoft.com/ja-jp/azure/ai-services/document-intelligence/service-limits)
- [オートスケールの有効化](https://learn.microsoft.com/ja-jp/azure/ai-services/autoscale)
- [ベストプラクティス](https://learn.microsoft.com/ja-jp/azure/ai-services/document-intelligence/service-limits#detailed-description-quota-adjustment-and-best-practices)

## ライセンス

MIT License
