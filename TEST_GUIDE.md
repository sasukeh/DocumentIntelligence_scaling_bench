# Document Intelligence オートスケール検証 - テスト実行ガイド

## クイックスタート

### 1. 環境のセットアップ

```bash
# リポジトリに移動
cd di_eval_p

# 仮想環境を作成
python -m venv .venv

# 仮想環境をアクティベート
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate  # Windows

# 依存関係をインストール
pip install -r requirements.txt
```

### 2. 環境変数の設定

```bash
# .env ファイルを作成
cp .env.example .env

# .env ファイルを編集
# DI_ENDPOINT と DI_KEY を設定
```

Azure Portal から取得する情報：
- **DI_ENDPOINT**: Document Intelligence リソースの「エンドポイント」
- **DI_KEY**: Document Intelligence リソースの「キー」

### 3. 接続テスト

```bash
# 接続確認
python quick_test.py

# レートリミットの動作確認
python quick_test.py --rate-limit
```

---

## テストシナリオ

### シナリオ1: ベースライン測定（推奨：最初に実行）

デフォルトの15TPS以下で正常に動作することを確認：

```bash
python load_test.py --tps 10 --duration 30 --warmup 0
```

期待結果：
- 成功率: 100% に近い
- 429エラー: ほぼ 0

### シナリオ2: オートスケール検証（15TPSを超える負荷）

15TPSを超える負荷をかけて、オートスケールが動作するか確認：

```bash
python load_test.py --tps 30 --duration 180 --warmup 60
```

期待結果：
- 最初の1-2分: 429エラーが発生
- その後: スケールアップにより429エラーが減少
- 最終的: 30TPS近くまで安定

### シナリオ3: 60TPS負荷テスト（お客様の目標）

60TPSの負荷でオートスケールが追従できるか確認：

```bash
python load_test.py --tps 60 --duration 300 --warmup 120
```

期待結果：
- ウォームアップ中: 徐々にTPSが増加
- 本番テスト: 60TPS付近まで到達
- スケールアップには最大5分かかる可能性あり

### シナリオ4: 長時間テスト

オートスケールが完全に安定するまでの時間を測定：

```bash
python load_test.py --tps 60 --duration 600 --warmup 180
```

---

## 結果の分析

### テスト結果の確認

```bash
# 結果ファイルを分析
python analyze_results.py results/load_test_results_YYYYMMDD_HHMMSS.json

# グラフも生成
python analyze_results.py results/load_test_results_YYYYMMDD_HHMMSS.json --graph
```

### 確認ポイント

1. **Target TPS achieved**: 目標TPSに達したか
2. **429 Rate Limited**: 429エラーの数と割合
3. **TPS Over Time**: 時間経過に伴うTPSの推移
4. **Scaling Phases**: スケーリングのフェーズ検出

---

## トラブルシューティング

### 問題: 429エラーが多すぎる

**原因**: オートスケールが追いついていない

**対策**:
1. ウォームアップ時間を長くする: `--warmup 180`
2. 目標TPSを下げる: `--tps 40`
3. 段階的に負荷を増やす（複数回のテスト実行）

### 問題: オートスケールが検出されない

**確認事項**:
1. Azure Portal でオートスケールが有効になっているか
2. 負荷が15TPSを超えているか
3. Standard (S0) プランを使用しているか

**Azure Portal での確認方法**:
1. Document Intelligence リソースを開く
2. 「監視」→「メトリック」を選択
3. 「Transactions」メトリックを確認

### 問題: 接続エラー

**401 Unauthorized**:
- API キーが正しいか確認
- キーの有効期限が切れていないか確認

**404 Not Found**:
- エンドポイントURLが正しいか確認
- `/` で終わっているか確認

**Timeout**:
- ネットワーク接続を確認
- Azure のリージョンが遠い場合は待ち時間を増やす

---

## Azure Portal での設定確認

### オートスケールの有効化

1. Azure Portal にログイン
2. Document Intelligence リソースを開く
3. 「概要」ページの「機能」セクション
4. 「Auto scaling」が「Enabled」になっているか確認

### 現在の制限値の確認

1. リソースの「監視」→「メトリック」
2. 「TransactionsPerSecondLimit」メトリックを追加
3. 現在の制限値を確認

---

## レポート例

テスト後、以下のような情報を顧客に共有できます：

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
  オートスケール機能は正常に動作しています。
  60TPS程度の負荷であれば、約3分のウォームアップ後に
  安定して処理可能です。
========================================
```
