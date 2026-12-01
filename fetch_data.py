import os
import re
import json
import datetime
import requests
from bs4 import BeautifulSoup
import yfinance as yf
from google import genai

TW_TZ = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(TW_TZ)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
}

def clean_num(val_str):
    try:
        return float(str(val_str).replace(",", "").strip())
    except:
        return 0.0

def parse_md_from_any_date_str(d_str):
    """相容 '20261130'、'1151130'、'115/11/30'、'2026-11-30' 等格式，統一轉為 'MM/DD'"""
    s = str(d_str).strip()
    m_sep = re.search(r'(\d{1,2})[/-](\d{1,2})$', s)
    if m_sep:
        return f"{int(m_sep.group(1)):02d}/{int(m_sep.group(2)):02d}"
    digits = re.sub(r'\D', '', s)
    if len(digits) >= 6:
        return f"{int(digits[-4:-2]):02d}/{int(digits[-2:]):02d}"
    return None

def get_us_market():
    """抓取美股四大指數、科技股、ADR 與宏觀指標，並自動偵測美股是否休市"""
    tickers = {
        "indices": {"^DJI": "道瓊指數", "^GSPC": "S&P 500", "^IXIC": "那斯達克", "^SOX": "費城半導體"},
        "mag7": {"AAPL": "Apple", "MSFT": "Microsoft", "NVDA": "NVIDIA", "GOOGL": "Alphabet", "AMZN": "Amazon", "META": "Meta", "TSLA": "Tesla"},
        "semi": {"AMD": "AMD", "MU": "美光", "INTC": "英特爾", "AVGO": "博通", "MRVL": "Marvell"},
        "adr": {"TSM": "台積電 ADR", "ASX": "日月光 ADR", "UMC": "聯電 ADR", "CHT": "中華電信 ADR"},
        "macro": {"^TNX": "美債10年期", "CL=F": "WTI原油", "^VIX": "VIX恐慌指數", "DX-Y.NYB": "美元指數", "TWD=X": "美元/台幣"}
    }

    result = {}
    latest_us_date_str = ""
    is_us_closed = False

    for category, items in tickers.items():
        result[category] = []
        for symbol, name in items.items():
            try:
                hist = yf.Ticker(symbol).history(period="7d")
                if len(hist) >= 2:
                    close = hist["Close"].iloc[-1]
                    prev = hist["Close"].iloc[-2]
                    pct = ((close - prev) / prev) * 100
                    result[category].append({
                        "symbol": symbol,
                        "name": name,
                        "price": round(float(close), 3 if symbol == "TWD=X" else 2),
                        "change_pct": round(float(pct), 2)
                    })
                    if symbol == "^GSPC":
                        last_dt = hist.index[-1].date()
                        latest_us_date_str = last_dt.strftime("%m/%d")
                        expected_us_date = (NOW - datetime.timedelta(days=1)).date()
                        if NOW.weekday() == 0:
                            expected_us_date = (NOW - datetime.timedelta(days=3)).date()
                        elif NOW.weekday() == 6:
                            expected_us_date = (NOW - datetime.timedelta(days=2)).date()
                        if last_dt < expected_us_date:
                            is_us_closed = True
            except Exception as e:
                print(f"Error fetching {symbol}: {e}")

    result["market_status"] = {
        "is_closed": is_us_closed,
        "last_trade_date": latest_us_date_str,
        "label": f"🌙 美股昨日休市（顯示 {latest_us_date_str} 收盤）" if is_us_closed else ""
    }
    return result

def get_tpex_margin_from_histock():
    """
    第一順位：直接抓取 HiStock 已結算好的全市場「上櫃融資餘額（億元）」現成總表，
    一次取得近幾日精準官方結算金額並計算較前日增減（億元）
    """
    otc_table_map = {}
    days_order = []
    candidate_urls = [
        "https://histock.tw/stock/three.aspx?m=otcmg",
        "https://histock.tw/stock/three.aspx?m=mg"
    ]
    for idx, u in enumerate(candidate_urls):
        try:
            res = requests.get(u, headers=HEADERS, timeout=12)
            if res.status_code != 200:
                continue
            soup = BeautifulSoup(res.text, "html.parser")
            tables = soup.find_all("table")
            if idx == 0:
                target_tables = [t for t in tables if "融資餘額" in t.get_text()]
            else:
                target_tables = [t for t in tables if ("上櫃" in t.get_text() or "櫃買" in t.get_text()) and "融資餘額" in t.get_text()]

            for tbl in target_tables:
                for row in tbl.find_all("tr")[1:]:
                    tds = [td.get_text(strip=True) for td in row.find_all(["td", "th"])]
                    if len(tds) >= 2:
                        m_d = parse_md_from_any_date_str(tds[0])
                        if m_d:
                            clean_v = tds[1].replace(",", "").replace("億", "").strip()
                            try:
                                v_f = float(clean_v)
                                if 300 <= v_f <= 2500:
                                    otc_table_map[m_d] = round(v_f, 1)
                                    if m_d not in days_order:
                                        days_order.append(m_d)
                            except ValueError:
                                pass
                if len(days_order) >= 2:
                    # 21:30 前若表格已提前出現當日占位，確保取已結算之最新一筆與前一筆
                    latest_d = days_order[0]
                    prev_d = days_order[1]
                    curr_b = otc_table_map[latest_d]
                    prev_b = otc_table_map[prev_d]
                    return latest_d, curr_b, round(curr_b - prev_b, 1)
        except Exception as e:
            print(f"HiStock 上櫃融資總表 ({u}) 抓取異常: {e}")
    return "", 0.0, 0.0

def get_tpex_margin_post(target_date):
    """
    第二順位備援：以 POST 請求向櫃買中心官方新版網頁報表端點查詢指定日期的全市場上櫃融資餘額（億元）
    """
    d_west = target_date.strftime("%Y/%m/%d")
    req_h = dict(HEADERS)
    req_h["Referer"] = "https://www.tpex.org.tw/zh-tw/mainboard/trading/margin-trading/transactions.html"
    try:
        url_post = "https://www.tpex.org.tw/www/zh-tw/margin/balance"
        res = requests.post(url_post, data={"date": d_west, "id": "", "response": "json"}, headers=req_h, timeout=12)
        if res.status_code == 200 and res.text.strip().startswith("{"):
            j = res.json()
            for tbl in j.get("tables", []):
                rows_to_check = tbl.get("summary", []) + tbl.get("tfoot", []) + tbl.get("data", [])[-3:]
                for row in rows_to_check:
                    big_nums = []
                    for c in row:
                        c_clean = str(c).replace(",", "").strip()
                        if c_clean.isdigit() and int(c_clean) > 10000000:
                            big_nums.append(int(c_clean))
                    if len(big_nums) >= 2:
                        # 通常為 [前日融資餘額(仟元), 今日融資餘額(仟元)]
                        prev_b = round(big_nums[0] / 100000.0, 1)
                        curr_b = round(big_nums[1] / 100000.0, 1)
                        if 300 <= curr_b <= 2500 and abs(curr_b - prev_b) < 100:
                            return curr_b, round(curr_b - prev_b, 1)
    except Exception as e:
        print(f"櫃買中心 POST 查詢 [{d_west}] 異常: {e}")
    return 0.0, 0.0

def get_tw_margin(existing_margin):
    """獨立抓取上市(TWSE)與上櫃(TPEx)融資餘額，若當日尚未結算(21:30前)則保留最近有效數據"""
    prev_tpex_bal = existing_margin.get("tpex_balance", 0.0)
    prev_tpex_diff = existing_margin.get("tpex_diff", 0.0)
    # 清除先前錯誤估算的數值（如 > 1800 億或異常波動）
    if prev_tpex_bal > 1800 or abs(prev_tpex_diff) >= 100:
        prev_tpex_bal = 0.0
        prev_tpex_diff = 0.0

    margin = {
        "date": existing_margin.get("date", ""),
        "status_label": "",
        "twse_balance": existing_margin.get("twse_balance", 0.0),
        "twse_diff": existing_margin.get("twse_diff", 0.0),
        "tpex_balance": prev_tpex_bal,
        "tpex_diff": prev_tpex_diff
    }

    # 先取得上櫃融資億元總表
    hs_date, hs_tpex_bal, hs_tpex_diff = get_tpex_margin_from_histock()
    if hs_tpex_bal > 0:
        margin["tpex_balance"] = hs_tpex_bal
        margin["tpex_diff"] = hs_tpex_diff

    for offset in range(0, 8):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() >= 5:
            continue
        if offset == 0 and (NOW.hour < 21 or (NOW.hour == 21 and NOW.minute < 30)):
            continue

        date_str = dt.strftime("%Y%m%d")
        found_twse = False

        # 1. 上市融資餘額 (TWSE MI_MARGN)
        try:
            twse_m_url = f"https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?response=json&date={date_str}&selectType=MS"
            res_m = requests.get(twse_m_url, headers=HEADERS, timeout=12).json()
            if res_m.get("stat") == "OK":
                for tbl in res_m.get("tables", []):
                    for row in tbl.get("data", []):
                        if "融資金額" in str(row[0]):
                            prev_bal = clean_num(row[4]) / 1e5
                            curr_bal = clean_num(row[5]) / 1e5
                            if curr_bal > 0:
                                margin["twse_balance"] = round(curr_bal, 1)
                                margin["twse_diff"] = round(curr_bal - prev_bal, 1)
                                found_twse = True
                                break
        except Exception as e:
            print(f"TWSE margin {date_str} error: {e}")

        # 2. 若第一順位 HiStock 未抓到上櫃融資，啟動第二順位櫃買中心 POST 查詢補齊
        if found_twse:
            if hs_tpex_bal <= 0:
                post_bal, post_diff = get_tpex_margin_post(dt)
                if post_bal > 0:
                    margin["tpex_balance"] = post_bal
                    margin["tpex_diff"] = post_diff

            margin["date"] = dt.strftime("%m/%d")
            if NOW.weekday() < 5 and (NOW.hour > 15 or (NOW.hour == 15 and NOW.minute >= 15)) and dt.date() < NOW.date():
                margin["status_label"] = f"{margin['date']} 數據（當日約 21:30 公布）"
            else:
                margin["status_label"] = f"{margin['date']} 最新結算"
            break

    return margin

def get_tw_chips(existing_chips):
    """抓取上市(TWSE)與上櫃(TPEx)三大法人買賣超，並整合獨立融資餘額"""
    chips = {
        "date": existing_chips.get("date", NOW.strftime("%m/%d")),
        "is_closed": False,
        "status_label": "",
        "institutional": existing_chips.get("institutional", {"foreign": 0.0, "trust": 0.0, "dealer": 0.0, "total": 0.0}),
        "margin": get_tw_margin(existing_chips.get("margin", {}))
    }

    target_date = None
    twse_inst_data = None

    for offset in range(0, 8):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() >= 5:
            continue
        if offset == 0 and (NOW.hour < 15 or (NOW.hour == 15 and NOW.minute < 15)):
            continue

        date_str = dt.strftime("%Y%m%d")
        try:
            url = f"https://www.twse.com.tw/rwd/zh/fund/BFI82U?response=json&dayDate={date_str}&type=day"
            res = requests.get(url, headers=HEADERS, timeout=12).json()
            if res.get("stat") == "OK" and res.get("data"):
                target_date = dt
                twse_inst_data = res["data"]
                break
        except Exception as e:
            print(f"TWSE check {date_str} error: {e}")

    if not target_date:
        return chips

    chips["date"] = target_date.strftime("%m/%d")

    if NOW.weekday() < 5 and (NOW.hour > 15 or (NOW.hour == 15 and NOW.minute >= 15)):
        if target_date.date() < NOW.date():
            chips["is_closed"] = True
            chips["status_label"] = f"⏸ 台股今日休市（顯示 {chips['date']} 籌碼）"
    elif NOW.weekday() < 5:
        chips["status_label"] = f"顯示前日 {chips['date']} 收盤籌碼"

    # 1. 上市三大法人買賣超 (元 -> 億元)
    twse_foreign = twse_trust = twse_dealer = 0.0
    for row in twse_inst_data:
        name = str(row[0])
        diff = clean_num(row[3]) / 1e8
        if "自營商(自行買賣)" in name or "自營商(避險)" in name:
            twse_dealer += diff
        elif "投信" in name:
            twse_trust += diff
        elif "外資及陸資" in name:
            twse_foreign += diff

    # 2. 上櫃三大法人買賣超（櫃買中心新版 JSON 介面）
    tpex_foreign = tpex_trust = tpex_dealer = 0.0
    try:
        date_slash = target_date.strftime("%Y/%m/%d")
        tpex_inst_url = f"https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade?type=Daily§=EW&date={date_slash}&response=json"
        res_tpex = requests.get(tpex_inst_url, headers=HEADERS, timeout=12).json()
        for tbl in res_tpex.get("tables", []):
            for row in tbl.get("data", []):
                label = str(row[0])
                diff = clean_num(row[-1]) / 1e8
                if "外資及陸資" in label and "合計" in label:
                    tpex_foreign = diff
                elif "投信" in label:
                    tpex_trust = diff
                elif "自營商" in label and "合計" in label:
                    tpex_dealer = diff
    except Exception as e:
        print(f"TPEx inst error: {e}")

    total_foreign = round(twse_foreign + tpex_foreign, 1)
    total_trust = round(twse_trust + tpex_trust, 1)
    total_dealer = round(twse_dealer + tpex_dealer, 1)
    chips["institutional"] = {
        "foreign": total_foreign,
        "trust": total_trust,
        "dealer": total_dealer,
        "total": round(total_foreign + total_trust + total_dealer, 1)
    }

    return chips

def generate_ai_brief(market_data, tw_chips):
    """呼叫 Gemini AI 生成今日一句話與 3 個盤前觀察重點"""
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return {"one_liner": "請設定 GEMINI_API_KEY 以啟用自動盤勢分析", "points": []}

    is_us_closed = market_data.get("market_status", {}).get("is_closed", False)
    client = genai.Client(api_key=api_key)
    prompt = f"""
    你是一位專業的台股與美股戰情分析師。請根據以下最新數據產出繁體中文盤前摘要：
    - 美股是否休市：{"是（昨晚美股休市，今日聚焦台股自身資金與內資動向）" if is_us_closed else "否（正常交易）"}
    - 美股四大指數：{json.dumps(market_data.get('indices', []), ensure_ascii=False)}
    - 台灣 ADR：{json.dumps(market_data.get('adr', []), ensure_ascii=False)}
    - 台股最新籌碼：{json.dumps(tw_chips, ensure_ascii=False)}

    請嚴格回傳純 JSON 格式（不要包含 markdown 標記），包含兩個欄位：
    1. "one_liner": 不超過 22 字的今日一句話核心定調（若美股休市請明確點出美股休市、聚焦台股內資）。
    2. "points": 包含 3 個物件的陣列，每個物件有 "title"（4-7字標題）與 "desc"（35字內對台股開盤、籌碼或族群的具體觀察）。
    """
    try:
        response = client.models.generate_content(model="gemini-2.5-flash", contents=prompt)
        text = response.text.strip().removeprefix("```json").removesuffix("```").strip()
        return json.loads(text)
    except Exception as e:
        print(f"AI generation error: {e}")
        return {"one_liner": "市場數據已更新，留意權值股與法人籌碼動向", "points": []}

def main():
    existing_data = {}
    if os.path.exists("data.json"):
        with open("data.json", "r", encoding="utf-8") as f:
            existing_data = json.load(f)

    us_market = get_us_market()
    tw_chips = get_tw_chips(existing_data.get("tw_chips", {}))
    ai_brief = generate_ai_brief(us_market, tw_chips)

    output = {
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "version_label": "盤後籌碼更新版" if NOW.hour >= 15 else "盤前早報版",
        "us_market": us_market,
        "tw_chips": tw_chips,
        "ai_brief": ai_brief,
        "upcoming_48h": existing_data.get("upcoming_48h", []),
        "calendar_weeks": existing_data.get("calendar_weeks", []),
        "earnings_chain": existing_data.get("earnings_chain", [])
    }

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print("data.json 更新成功！")

if __name__ == "__main__":
    main()
