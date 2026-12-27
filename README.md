# 2026 STOCK MASTER（試作版）

iPhone Safariで操作できる、2026年の日本株・米国株・USD/JPY対応シミュレーターの試作です。

## 起動方法
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS:
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## 日本株データ
JPXのJ-Quants API v2を使用します。APIキーを環境変数 `JQUANTS_API_KEY` に設定するか、
Streamlit CloudのSecretsに次のように設定してください。

```toml
JQUANTS_API_KEY = "あなたのAPIキー"
```

J-Quants Freeプランは株価が12週間遅延します。2026年の全期間をリアルタイムに近い状態で揃えるには、
契約プランのデータ期間を確認してください。

## 米国株・為替
yfinance経由でYahoo Financeの日足データを取得します。個人利用・研究用途を前提とし、
Yahoo Financeの利用条件を確認してください。

## 注意
- この版は操作感を確認するための試作です。実際の証券口座への注文は行いません。
- 仮想注文は現時点では画面上の参考終値で即時記録する簡易方式です。
- 翌営業日始値約定、損益通算を含む正確な税額、配当、株式分割、手数料、永続保存は未実装です。
- Streamlit Cloud等へ公開する場合、J-Quantsデータの再配布・第三者への表示に関する利用条件を必ず確認してください。
