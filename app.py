import os
from datetime import date, timedelta
import requests
import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(page_title="2026 Stock Master", page_icon="📈", layout="wide")

START = date(2026, 1, 5)
END = date(2026, 12, 31)
INITIAL_CASH = 6_000_000
TAX_RATE = 0.20315

st.title("📈 2026 STOCK MASTER")
st.caption("日本株・米国株・ドル円対応 / 600万円スタート / 日足シミュレーション")
st.info("これはシミュレーターです。実際の証券口座への発注は行いません。")

with st.sidebar:
    st.header("ゲーム設定")
    sim_date = st.date_input("シミュレーション日", value=START, min_value=START, max_value=date.today() if date.today() < END else END)
    st.caption("注文は原則、次の取引日の始値で約定する設計です。")
    st.divider()
    st.subheader("データ接続")
    st.write("日本株：J-Quants API v2")
    st.write("米国株・ドル円：Yahoo Finance（yfinance）")
    st.caption("J-Quants APIキーはStreamlit Secretsに保存してください。")

def get_jquants_key():
    try:
        return st.secrets.get("JQUANTS_API_KEY", "")
    except Exception:
        return os.getenv("JQUANTS_API_KEY", "")

@st.cache_data(ttl=3600, show_spinner=False)
def load_jp(code, start, end, api_key):
    if not api_key:
        raise ValueError("J-Quants APIキーが設定されていません。")
    url = "https://api.jquants.com/v2/equities/bars/daily"
    headers = {"x-api-key": api_key}
    params = {"code": str(code), "from": start, "to": end}
    rows = []
    while True:
        r = requests.get(url, headers=headers, params=params, timeout=30)
        r.raise_for_status()
        payload = r.json()
        rows.extend(payload.get("data", []))
        pkey = payload.get("pagination_key")
        if not pkey:
            break
        params["pagination_key"] = pkey
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError(f"{code} の株価データがありません。")
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    return df.set_index("Date").sort_index()

@st.cache_data(ttl=3600, show_spinner=False)
def load_yahoo(ticker, start, end):
    df = yf.download(ticker, start=start, end=(pd.to_datetime(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
                     auto_adjust=False, actions=True, progress=False)
    if df.empty:
        raise ValueError(f"{ticker} のデータがありません。")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df.index = pd.to_datetime(df.index).date
    return df.sort_index()

def norm_jp(df):
    # 未調整価格を使用。実際の当時の取引価格を再現するため。
    out = df.rename(columns={"O":"Open","H":"High","L":"Low","C":"Close","Vo":"Volume"})
    return out[["Open","High","Low","Close","Volume"]].apply(pd.to_numeric, errors="coerce").dropna(subset=["Open","Close"])

st.subheader("銘柄データ")
st.write("銘柄コード・ティッカーを入力して、2026年の日足データを取得します。")
c1, c2, c3 = st.columns(3)
with c1:
    market = st.selectbox("市場", ["日本株", "米国株"])
with c2:
    symbol = st.text_input("銘柄コード / ticker", value="7203" if market == "日本株" else "NVDA")
with c3:
    label = st.text_input("表示名（任意）", value="トヨタ" if market == "日本株" else "NVIDIA")

if "prices" not in st.session_state:
    st.session_state.prices = {}
if "portfolio" not in st.session_state:
    st.session_state.portfolio = {}
if "cash_jpy" not in st.session_state:
    st.session_state.cash_jpy = INITIAL_CASH
if "cash_usd" not in st.session_state:
    st.session_state.cash_usd = 0.0
if "trades" not in st.session_state:
    st.session_state.trades = []

if st.button("株価データを取得", type="primary", use_container_width=True):
    try:
        with st.spinner("2026年の日足データを取得中…"):
            if market == "日本株":
                raw = load_jp(symbol.strip(), START.isoformat(), min(sim_date, END).isoformat(), get_jquants_key())
                df = norm_jp(raw)
                key = "JP:" + symbol.strip()
            else:
                raw = load_yahoo(symbol.strip().upper(), START.isoformat(), min(sim_date, END).isoformat())
                df = raw[["Open","High","Low","Close","Volume"]].copy()
                key = "US:" + symbol.strip().upper()
            st.session_state.prices[key] = {"name": label or symbol, "df": df, "market": market}
            st.success(f"{label or symbol}：{len(df)}営業日分を取得しました。")
    except Exception as e:
        st.error(f"取得できませんでした：{e}")

# FX series
try:
    fx = load_yahoo("JPY=X", START.isoformat(), min(sim_date, END).isoformat())
    fx_close = fx["Close"].dropna()
    fx_today = float(fx_close.loc[:sim_date].iloc[-1]) if len(fx_close.loc[:sim_date]) else None
except Exception:
    fx_close = pd.Series(dtype=float)
    fx_today = None

st.divider()
st.subheader("マーケット")
if st.session_state.prices:
    tabs = st.tabs(list(st.session_state.prices.keys()))
    for tab, (key, item) in zip(tabs, st.session_state.prices.items()):
        with tab:
            df = item["df"].loc[:sim_date]
            st.write(f"**{item['name']}**")
            if not df.empty:
                st.line_chart(df["Close"])
                last = df.iloc[-1]
                st.metric("直近終値", f"{last['Close']:,.2f}" + (" USD" if item["market"]=="米国株" else " 円"))
                st.caption(f"価格日：{df.index[-1]}")
else:
    st.warning("まず銘柄データを取得してください。")

st.subheader("為替")
if fx_today is not None:
    st.metric("USD/JPY（直近終値）", f"¥{fx_today:,.3f} / USD")
else:
    st.warning("為替データを取得できません。ネット接続後に再読み込みしてください。")

st.divider()
st.subheader("仮想売買")
if st.session_state.prices:
    available = list(st.session_state.prices.keys())
    selected = st.selectbox("売買する銘柄", available)
    item = st.session_state.prices[selected]
    df = item["df"]
    eligible = df.loc[:sim_date]
    if len(eligible):
        trade_day = eligible.index[-1]
        price = float(eligible.iloc[-1]["Close"])
        st.caption(f"参考価格：{trade_day} 終値 {price:,.2f}")
        side = st.radio("売買", ["買い", "売り"], horizontal=True)
        qty = st.number_input("株数", min_value=1, max_value=1000000, value=100 if item["market"]=="日本株" else 1, step=1)
        if item["market"] == "日本株":
            st.caption("日本株は通常100株単位を基本にします。単元未満株の再現は今後追加予定です。")
        else:
            st.caption("米国株は1株単位。")
        if st.button("仮想注文を記録", use_container_width=True):
            if side == "買い":
                if item["market"] == "日本株":
                    cost = price * qty
                    if st.session_state.cash_jpy >= cost:
                        st.session_state.cash_jpy -= cost
                        st.session_state.portfolio[selected] = st.session_state.portfolio.get(selected, 0) + qty
                        st.session_state.trades.append({"日付": str(trade_day), "銘柄": selected, "売買": side, "株数": qty, "価格": price, "通貨": "JPY"})
                        st.success("仮想買付を記録しました。")
                    else: st.error("円の現金が不足しています。")
                else:
                    if fx_today is None: st.error("為替データがないため注文できません。")
                    else:
                        cost_usd = price * qty
                        cost_jpy = cost_usd * fx_today
                        if st.session_state.cash_jpy >= cost_jpy:
                            st.session_state.cash_jpy -= cost_jpy
                            st.session_state.cash_usd += cost_usd
                            st.session_state.portfolio[selected] = st.session_state.portfolio.get(selected, 0) + qty
                            st.session_state.trades.append({"日付": str(trade_day), "銘柄": selected, "売買": side, "株数": qty, "価格": price, "通貨": "USD"})
                            st.success(f"仮想買付を記録（円換算 約¥{cost_jpy:,.0f}）。")
                        else: st.error("円の現金が不足しています。")
            else:
                held = st.session_state.portfolio.get(selected, 0)
                if held < qty: st.error("保有株数が不足しています。")
                else:
                    st.session_state.portfolio[selected] = held - qty
                    if item["market"] == "日本株":
                        proceeds = price * qty
                        st.session_state.cash_jpy += proceeds * (1-TAX_RATE)
                        st.session_state.trades.append({"日付": str(trade_day), "銘柄": selected, "売買": side, "株数": qty, "価格": price, "通貨": "JPY"})
                    else:
                        if fx_today is not None:
                            proceeds = price * qty
                            selfx = proceeds * fx_today
                            st.session_state.cash_jpy += selfx * (1-TAX_RATE)
                            st.session_state.trades.append({"日付": str(trade_day), "銘柄": selected, "売買": side, "株数": qty, "価格": price, "通貨": "USD"})
                    st.success("仮想売却を記録しました。")
    else:
        st.warning("選択した日までの価格データがありません。")

st.divider()
st.subheader("資産状況")
st.metric("円現金", f"¥{st.session_state.cash_jpy:,.0f}")
st.metric("ドル現金", f"${st.session_state.cash_usd:,.2f}")
if st.session_state.portfolio:
    st.write("**保有株数**")
    st.dataframe(pd.DataFrame([{"銘柄":k,"株数":v} for k,v in st.session_state.portfolio.items() if v>0]), use_container_width=True)
if st.session_state.trades:
    st.write("**売買履歴**")
    st.dataframe(pd.DataFrame(st.session_state.trades), use_container_width=True)
    csv = pd.DataFrame(st.session_state.trades).to_csv(index=False).encode("utf-8-sig")
    st.download_button("売買履歴CSVを保存", csv, "trades.csv", "text/csv")
else:
    st.caption("まだ売買履歴はありません。")

st.caption("試作版：注文は画面上の参考終値で即時記録する簡易方式です。翌営業日始値約定、実現損益ベースの税計算、配当・分割・売買手数料、永続保存は次の開発段階で実装します。")
