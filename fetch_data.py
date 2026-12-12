import os
import json
import datetime
import requests
import yfinance as yf
from google import genai

# 設定台灣時區 (UTC+8)
TW_TZ = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(TW_TZ)


def get_us_market():
    """抓取美股四大指數、科技股、ADR 與宏觀指標"""
    tickers = {
        "indices": {
            "^DJI": "道瓊指數",
            "^GSPC": "S&P 500",
            "^IXIC": "那斯達克",
            "^SOX": "費城半導體",
        },
        "mag7": {
            "AAPL": "Apple",
            "MSFT": "Microsoft",
            "NVDA": "NVIDIA",
            "GOOGL": "Alphabet",
            "AMZN": "Amazon",
            "META": "Meta",
            "TSLA": "Tesla",
        },
        "semi": {
            "AMD": "AMD",
            "MU": "美光",
            "INTC": "英特爾",
            "AVGO": "博通",
            "MRVL": "Marvell",
        },
        "adr": {
            "TSM": "台積電 ADR",
            "ASX": "日月光 ADR",
            "UMC": "聯電 ADR",
            "CHT": "中華電信 ADR",
        },
        "macro": {
            "^TNX": "美債10年期",
            "BZ=F": "布蘭特原油",
            "^VIX": "VIX恐慌指數",
            "DX-Y.NYB": "美元指數",
            "TWD=X": "美元/台幣",
        },
    }

    result = {}
    for category, items in tickers.items():
        result[category] = []
        for symbol, name in items.items():
            try:
                hist = yf.Ticker(symbol).history(period="5d")
                if len(hist) >= 2:
                    close = hist["Close"].iloc[-1]
                    prev = hist["Close"].iloc[-2]
                    pct = ((close - prev) / prev) * 100
                    result[category].append({
                        "symbol": symbol,
                        "name": name,
                        "price": round(float(close), 2),
                        "change_pct": round(float(pct), 2),
                    })
            except Exception as e:
                print(f"Error fetching {symbol}: {e}")
    return result


def get_tw_chips():
    """抓取台股上市櫃三大法人買賣超與融資餘額（盤後更新）"""
    # 註：證交所 (TWSE) 與櫃買中心 (TPEx) Open API 每日約 15:00 後更新
    chips = {
        "date": NOW.strftime("%m/%d"),
        "institutional": {"foreign": 0.0, "trust": 0.0, "dealer": 0.0, "total": 0.0},
        "margin": {"twse_balance": 0.0, "twse_diff": 0.0, "tpex_balance": 0.0, "tpex_diff": 0.0},
    }
    try:
        # 1. 上市三大法人買賣超 (TWSE BFI82U)
        res_twse = requests.get("https://www.twse.com.tw/rwd/zh/fund/BFI82U?response=json", timeout=10).json()
        if res_twse.get("stat") == "OK":
            for row in res_twse["data"]:
                diff_billion = round(float(row[3].replace(",", "")) / 1e8, 1)
                if "自營商(自行買賣)" in row[0]:
                    chips["institutional"]["dealer"] += diff_billion
                elif "自營商(避險)" in row[0]:
                    chips["institutional"]["dealer"] += diff_billion
                elif "投信" in row[0]:
                    chips["institutional"]["trust"] = diff_billion
                elif "外資及陸資" in row[0]:
                    chips["institutional"]["foreign"] = diff_billion
            chips["institutional"]["dealer"] = round(chips["institutional"]["dealer"], 1)
            chips["institutional"]["total"] = round(
                chips["institutional"]["foreign"] + chips["institutional"]["trust"] + chips["institutional"]["dealer"], 1
            )

        # 2. 上市融資餘額 (TWSE MI_MARGN)
        res_margin = requests.get("https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?selectType=MS&response=json", timeout=10).json()
        if res_margin.get("stat") == "OK":
            for row in res_margin["tables"][0]["data"]:
                if "融資金額" in row[0]:
                    prev_bal = float(row[4].replace(",", "")) / 1e5  # 仟元轉億元
                    curr_bal = float(row[5].replace(",", "")) / 1e5
                    chips["margin"]["twse_balance"] = round(curr_bal, 1)
                    chips["margin"]["twse_diff"] = round(curr_bal - prev_bal, 1)
    except Exception as e:
        print(f"Error fetching TW chips: {e}")
    return chips


def generate_ai_brief(market_data):
    """呼叫 Gemini AI 生成今日一句話與 3 個盤前觀察重點"""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return {"one_liner": "請設定 GEMINI_API_KEY 以啟用自動盤勢分析", "points": []}

    client = genai.Client(api_key=api_key)
    prompt = f"""
    你是一位專業的台股與美股戰情分析師。請根據以下最新收盤數據，產出繁體中文盤前摘要：
    數據：{json.dumps(market_data['indices'], ensure_ascii=False)} / ADR：{json.dumps(market_data['adr'], ensure_ascii=False)}

    請嚴格回傳純 JSON 格式（不要包含 markdown 標記），包含兩個欄位：
    1. "one_liner": 不超過 20 字的今日一句話核心定調。
    2. "points": 包含 3 個物件的陣列，每個物件有 "title"（4-6字標題）與 "desc"（35字內對台股開盤與族群的具體觀察）。
    """
    try:
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        text = response.text.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(text)
    except Exception as e:
        print(f"AI generation error: {e}")
        return {"one_liner": "美股收盤數據已更新，留意台積電 ADR 與權值股開盤表現", "points": []}


def main():
    existing_data = {}
    if os.path.exists("data.json"):
        with open("data.json", "r", encoding="utf-8") as f:
            existing_data = json.load(f)

    us_market = get_us_market()
    tw_chips = get_tw_chips() if NOW.hour >= 15 else existing_data.get("tw_chips", get_tw_chips())
    ai_brief = generate_ai_brief(us_market)

    output = {
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "version_label": "盤後籌碼更新版" if NOW.hour >= 15 else "盤前早報版",
        "us_market": us_market,
        "tw_chips": tw_chips,
        "ai_brief": ai_brief,
        "calendar": existing_data.get("calendar", []),
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("data.json 更新成功！")


if __name__ == "__main__":
    main()
