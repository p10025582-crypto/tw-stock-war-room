import os
import re
import csv
import io
import math
import json
import time
import datetime
import requests
from bs4 import BeautifulSoup
import yfinance as yf
from google import genai

TW_TZ = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(TW_TZ)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, */*"
}

CENTRAL_BANK_EVENTS = {
    "2026-12-04": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月非農就業報告 & 失業率（牽動降息預期）", "hot": True}],
    "2026-12-10": [
        {"time": "03:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議 & 經濟預測點陣圖（03:30 記者會）", "hot": True},
        {"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月 CPI 消費者物價指數 & 核心 CPI", "hot": True}
    ],
    "2026-12-11": [{"time": "21:30", "type": "MACRO", "title": "美國 11 月 PPI 生產者物價指數", "hot": False}],
    "2026-12-17": [{"time": "16:30", "type": "MACRO", "title": "🇹🇼 台灣央行第四季理監事會利率決議 & 記者會", "hot": True}],
    "2026-12-18": [
        {"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策會議結果（14:30 總裁記者會）", "hot": True},
        {"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月 PCE 核心個人消費支出物價指數", "hot": True}
    ],
    "2027-01-22": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策 & 經濟展望報告", "hot": True}],
    "2027-01-28": [{"time": "03:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議（03:30 記者會）", "hot": True}],
    "2027-03-18": [
        {"time": "02:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議 & 點陣圖（02:30 記者會）", "hot": True},
        {"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策會議結果", "hot": True},
        {"time": "16:30", "type": "MACRO", "title": "🇹🇼 台灣央行第一季理監事會利率決議 & 記者會", "hot": True}
    ],
    "2027-04-28": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策 & 經濟展望報告", "hot": True}],
    "2027-04-29": [{"time": "02:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議（02:30 記者會）", "hot": True}],
    "2027-06-17": [{"time": "02:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議 & 點陣圖（02:30 記者會）", "hot": True}]
}

TRACKED_EARNINGS_COMPANIES = [
    {"symbol": "NVDA", "name": "NVIDIA 輝達", "market": "US", "hot": True},
    {"symbol": "AVGO", "name": "Broadcom 博通", "market": "US", "hot": True},
    {"symbol": "MRVL", "name": "Marvell 邁威爾", "market": "US", "hot": True},
    {"symbol": "AAPL", "name": "Apple 蘋果", "market": "US", "hot": True},
    {"symbol": "MSFT", "name": "Microsoft 微軟", "market": "US", "hot": True},
    {"symbol": "GOOGL", "name": "Alphabet 谷歌", "market": "US", "hot": True},
    {"symbol": "AMZN", "name": "Amazon 亞馬遜", "market": "US", "hot": True},
    {"symbol": "META", "name": "Meta", "market": "US", "hot": True},
    {"symbol": "MU", "name": "Micron 美光", "market": "US", "hot": True},
    {"symbol": "AMD", "name": "AMD 超微", "market": "US", "hot": False},
    {"symbol": "ORCL", "name": "Oracle 甲骨文", "market": "US", "hot": False},
    {"symbol": "CRM", "name": "Salesforce", "market": "US", "hot": False},
    {"symbol": "ASML", "name": "ASML 艾司摩爾", "market": "US", "hot": True},
    {"symbol": "BE", "name": "Bloom Energy", "market": "US", "hot": False},
    {"symbol": "TSLA", "name": "Tesla 特斯拉", "market": "US", "hot": True},
    {"symbol": "LITE", "name": "Lumentum", "market": "US", "hot": False},
    {"symbol": "COHR", "name": "Coherent", "market": "US", "hot": False},
    {"symbol": "HPQ", "name": "HP 惠普", "market": "US", "hot": False},
    {"symbol": "DELL", "name": "Dell 戴爾", "market": "US", "hot": True},
    {"symbol": "2330.TW", "name": "台積電 (2330)", "market": "TW", "hot": True},
    {"symbol": "2454.TW", "name": "聯發科 (2454)", "market": "TW", "hot": True},
    {"symbol": "2317.TW", "name": "鴻海 (2317)", "market": "TW", "hot": True},
    {"symbol": "3231.TW", "name": "緯創 (3231)", "market": "TW", "hot": False},
    {"symbol": "2382.TW", "name": "廣達 (2382)", "market": "TW", "hot": True},
    {"symbol": "2308.TW", "name": "台達電 (2308)", "market": "TW", "hot": False},
    {"symbol": "2383.TW", "name": "台光電 (2383)", "market": "TW", "hot": False}
]

STOCK_TO_TW_GROUP = {
    "NVDA": "台積電、鴻海、廣達等 AI 伺服器與先進封裝鏈",
    "AVGO": "世芯-KY、創意、智邦等客製化 ASIC 與高速網通",
    "MRVL": "聯亞、台光電、智邦等光通訊與高速 PCB 族群",
    "MU": "南亞科、華邦電、群聯等 HBM 與記憶體族群",
    "AMD": "台積電、健策、祥碩等伺服器與高速傳輸鏈",
    "TSM": "台積電權值表現及家登、弘塑等半導體設備廠",
    "AAPL": "大立光、玉晶光、華通等蘋概光學與 PCB 供應鏈",
    "TSLA": "台達電、貿聯-KY、亞光等電動車與機器人概念股",
    "MSFT": "緯穎、廣達、英業達等雲端資料中心伺服器鏈",
    "META": "廣達、緯穎、奇鋐等 AI 資料中心與散熱族群",
    "AMZN": "世芯-KY、緯穎、智邦等 AWS 自研晶片與伺服器鏈",
    "GOOGL": "廣達、金像電、台光電等 TPU 伺服器與高階板材",
    "INTC": "聯電、日月光投控等成熟製程與封測族群",
    "ASX": "日月光投控、京元電子等先進封測族群"
}

DEFAULT_EARNINGS_CHAIN = [
    {
        "us_stock": "NVIDIA (NVDA) & ASML (ASML)",
        "schedule": "先進製程設備與 AI 算力總指標",
        "focus": "EUV 設備出貨展望、Blackwell / Rubin 機櫃放量進度與資料中心毛利率",
        "tw_stocks": ["台積電 (2330)", "家登 (3680)", "帆宣 (6196)", "弘塑 (3131)", "辛耘 (3583)"]
    },
    {
        "us_stock": "Anthropic（未上市追蹤）& Amazon (AMZN) / Google (GOOGL)",
        "schedule": "前沿大模型算力與 CSP 自研 ASIC 晶片",
        "focus": "Claude 模型算力擴張帶動 AWS Trainium 與 Google TPU 伺服器、客製化晶片拉貨",
        "tw_stocks": ["世芯-KY (3661)", "創意 (3443)", "廣達 (2382)", "緯穎 (6669)", "台積電 (2330)"]
    },
    {
        "us_stock": "Dell (DELL) & HP (HPQ)",
        "schedule": "AI 伺服器組裝與 AI PC 換機潮",
        "focus": "企業級 AI 伺服器積壓訂單 (Backlog)、液冷機櫃滲透率與商用 PC 出貨回溫",
        "tw_stocks": ["鴻海 (2317)", "廣達 (2382)", "緯創 (3231)", "緯穎 (6669)", "仁寶 (2324)", "英業達 (2356)"]
    },
    {
        "us_stock": "Broadcom (AVGO) & Marvell (MRVL)",
        "schedule": "客製化 AI 晶片 (ASIC) 與高速網路晶片",
        "focus": "CSP 雲端巨頭自研 ASIC 訂單能見度、800G/1.6T 交換器晶片需求",
        "tw_stocks": ["聯發科 (2454)", "世芯-KY (3661)", "創意 (3443)", "智邦 (2345)", "台光電 (2383)"]
    },
    {
        "us_stock": "Lumentum (LITE) & Coherent (COHR)",
        "schedule": "CPO 矽光子與高速光收發模組",
        "focus": "800G / 1.6T 光收發模組拉貨動能、雷射二極體產能與資料中心光互連升級",
        "tw_stocks": ["台光電 (2383)", "聯亞 (3081)", "上詮 (3363)", "波若威 (3163)", "華星光 (4979)"]
    },
    {
        "us_stock": "Bloom Energy (BE)",
        "schedule": "AI 資料中心氫能燃料電池與電力基礎建設",
        "focus": "AI 算力中心電力缺口帶動燃料電池與微電網訂單、資料中心電源架構升級",
        "tw_stocks": ["台達電 (2308)", "光寶科 (2301)", "康舒 (6282)", "高力 (8996)", "中興電 (1513)"]
    },
    {
        "us_stock": "Tesla (TSLA) & SpaceX（未上市追蹤）",
        "schedule": "自駕機器人、儲能與低軌衛星通訊鏈",
        "focus": "FSD 與 Cybercab 進度、儲能業務成長；SpaceX 星鏈 (Starlink) 衛星發射與地面接收站拉貨",
        "tw_stocks": ["台達電 (2308)", "貿聯-KY (3665)", "昇達科 (3491)", "華通 (2313)", "啟碁 (6285)"]
    },
    {
        "us_stock": "Micron (MU) & Apple (AAPL)",
        "schedule": "HBM 高頻寬記憶體與 Edge AI 終端裝置",
        "focus": "HBM3E 產能與 DRAM 報價趨勢、Apple Intelligence 帶動 iPhone 換機週期",
        "tw_stocks": ["台積電 (2330)", "大立光 (3008)", "南亞科 (2408)", "群聯 (8299)", "欣興 (3037)"]
    }
]

def is_valid_num(val):
    try:
        f = float(val)
        return not (math.isnan(f) or math.isinf(f))
    except:
        return False

def clean_num(val_str):
    try:
        s = str(val_str).replace(",", "").replace("%", "").strip()
        f = float(s)
        return f if is_valid_num(f) else 0.0
    except:
        return 0.0

def parse_md_from_any_date_str(d_str):
    s = str(d_str).strip()
    m_sep = re.search(r'(\d{1,2})[/-](\d{1,2})$', s)
    if m_sep:
        return f"{int(m_sep.group(1)):02d}/{int(m_sep.group(2)):02d}"
    digits = re.sub(r'\D', '', s)
    if len(digits) >= 6:
        return f"{int(digits[-4:-2]):02d}/{int(digits[-2:]):02d}"
    return None

def _get_expected_night_trade_date():
    start_offset = 2 if (NOW.hour < 5 or (NOW.hour == 5 and NOW.minute < 15)) else 1
    for offset in range(start_offset, start_offset + 7):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() < 5:
            return dt.date()
    return (NOW - datetime.timedelta(days=1)).date()

def _pick_front_month_txf(quote_list):
    candidates = []
    for q in quote_list:
        sid = str(q.get("SymbolID", "")).strip()
        disp = str(q.get("DispCName", "")).strip()
        if sid.startswith("TXF") and "/" not in sid and "現貨" not in disp:
            lp = clean_num(q.get("CLastPrice"))
            if lp > 10000:
                vol = clean_num(q.get("CTotalVolume"))
                candidates.append((vol, sid, q))
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0][2]

def _get_taifex_day_settlement(expected_dt):
    try:
        query_date = expected_dt.strftime("%Y/%m/%d")
        url = "https://www.taifex.com.tw/cht/3/futDailyMarketReport"
        payload = {"queryType": "2", "marketCode": "0", "commodity_id": "TX", "queryDate": query_date}
        res = requests.post(url, data=payload, headers=HEADERS, timeout=12)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            for tr in soup.find_all("tr"):
                tds = [td.get_text(strip=True) for td in tr.find_all("td")]
                if len(tds) >= 8 and tds[0] == "TX" and re.match(r"^\d{6}$", tds[1]):
                    settle_p = clean_num(tds[7]) if len(tds) > 7 else 0.0
                    close_p = clean_num(tds[5])
                    target_p = settle_p if settle_p > 10000 else close_p
                    if target_p > 10000:
                        return target_p
    except Exception as e:
        print(f"Report day settlement check error: {e}")
    return 0.0

def _parse_taifex_mis_night(expected_dt):
    url = "https://mis.taifex.com.tw/futures/api/getQuoteList"
    headers = {
        "User-Agent": HEADERS["User-Agent"],
        "Content-Type": "application/json",
        "Origin": "https://mis.taifex.com.tw",
        "Referer": "https://mis.taifex.com.tw/futures/AfterHoursSession/EquityIndices/Options/"
    }
    payload = {
        "MarketType": "1", "SymbolType": "F", "KindID": "1", "CID": "TXF",
        "ExpireMonth": "", "RowSize": "全部", "PageNo": "", "SortColumn": "", "AscDesc": "A"
    }
    res = requests.post(url, json=payload, headers=headers, timeout=12)
    if res.status_code == 200:
        j = res.json()
        quote_list = j.get("RtData", {}).get("QuoteList", [])
        near = _pick_front_month_txf(quote_list)
        if near:
            close_p = clean_num(near.get("CLastPrice"))
            ref_p = clean_num(near.get("CRefPrice"))
            cdiff = clean_num(near.get("CDiff"))
            cdiff_rate = clean_num(near.get("CDiffRate"))

            cdate_str = str(near.get("CDate", "")).strip()
            trade_dt = expected_dt
            if len(cdate_str) == 8 and cdate_str.isdigit():
                c_dt = datetime.datetime.strptime(cdate_str, "%Y%m%d").date()
                ctime_str = str(near.get("CTime", "")).strip()
                if c_dt.weekday() == 5 and ctime_str < "060000":
                    c_dt = c_dt - datetime.timedelta(days=1)
                trade_dt = c_dt
            md_label = trade_dt.strftime("%m/%d")

            if ref_p > 10000 and abs(close_p - ref_p) < 3000:
                diff_val = cdiff if cdiff != 0 else (close_p - ref_p)
                pct = cdiff_rate if cdiff_rate != 0 else ((diff_val / ref_p) * 100.0)
            else:
                day_settle_p = _get_taifex_day_settlement(trade_dt)
                if day_settle_p > 10000 and abs(close_p - day_settle_p) < 3000:
                    diff_val = close_p - day_settle_p
                    pct = (diff_val / day_settle_p) * 100.0
                else:
                    diff_val = cdiff
                    pct = cdiff_rate

            return {
                "symbol": f"TXN · {md_label}夜盤",
                "name": "台指期夜盤",
                "trade_date": md_label,
                "is_stale": False,
                "price": round(close_p, 0),
                "change_pct": round(pct, 2),
                "diff_pts": round(diff_val, 0)
            }
    return None

def _parse_taifex_html_night(query_date, md_label):
    url = "https://www.taifex.com.tw/cht/3/futDailyMarketReport"
    payload = {"queryType": "2", "marketCode": "1", "commodity_id": "TX", "queryDate": query_date}
    res = requests.post(url, data=payload, headers=HEADERS, timeout=12)
    if res.status_code == 200:
        soup = BeautifulSoup(res.text, "html.parser")
        for tr in soup.find_all("tr"):
            tds = [td.get_text(strip=True) for td in tr.find_all("td")]
            if len(tds) >= 8 and tds[0] == "TX" and re.match(r"^\d{6}$", tds[1]):
                close_p = clean_num(tds[5])
                diff_str = tds[6].replace("▲", "+").replace("▼", "-").strip()
                diff_val = clean_num(diff_str)
                if close_p > 10000:
                    prev_p = close_p - diff_val
                    pct = (diff_val / prev_p) * 100 if prev_p > 0 else 0.0
                    return {
                        "symbol": f"TXN · {md_label}夜盤",
                        "name": "台指期夜盤",
                        "trade_date": md_label,
                        "is_stale": False,
                        "price": round(close_p, 0),
                        "change_pct": round(pct, 2),
                        "diff_pts": round(diff_val, 0)
                    }
    return None

def _parse_taifex_csv_night(query_date, md_label):
    url = "https://www.taifex.com.tw/cht/3/futDataDown"
    payload = {"down_type": "1", "commodity_id": "TX", "queryStartDate": query_date, "queryEndDate": query_date}
    res = requests.post(url, data=payload, headers=HEADERS, timeout=12)
    if res.status_code == 200 and "TX" in res.text:
        text = res.content.decode("cp950", errors="ignore")
        reader = csv.reader(io.StringIO(text))
        for row in reader:
            if len(row) >= 18:
                contract = row[1].strip()
                expiry = row[2].strip()
                session = row[17].strip()
                if contract == "TX" and re.match(r"^\d{6}$", expiry) and ("盤後" in session or session == "1"):
                    close_p = clean_num(row[6])
                    diff_val = clean_num(row[7])
                    if close_p > 10000:
                        prev_p = close_p - diff_val
                        pct = (diff_val / prev_p) * 100 if prev_p > 0 else 0.0
                        return {
                            "symbol": f"TXN · {md_label}夜盤",
                            "name": "台指期夜盤",
                            "trade_date": md_label,
                            "is_stale": False,
                            "price": round(close_p, 0),
                            "change_pct": round(pct, 2),
                            "diff_pts": round(diff_val, 0)
                        }
    return None

def get_tx_night_session():
    expected_dt = _get_expected_night_trade_date()
    expected_md = expected_dt.strftime("%m/%d")
    query_date = expected_dt.strftime("%Y/%m/%d")

    try:
        mis_data = _parse_taifex_mis_night(expected_dt)
        if mis_data and mis_data.get("price", 0) > 10000:
            return mis_data
    except Exception as e:
        print(f"TAIFEX MIS night session error: {e}")

    try:
        data = _parse_taifex_html_night(query_date, expected_md)
        if not data:
            data = _parse_taifex_csv_night(query_date, expected_md)
        if data:
            return data
    except Exception as e:
        print(f"TAIFEX report night session ({query_date}) error: {e}")

    return {
        "symbol": f"TXN · {expected_md}待更新",
        "name": "台指期夜盤",
        "trade_date": expected_md,
        "is_stale": True,
        "price": 0,
        "change_pct": 0.0,
        "diff_pts": 0
    }

def get_us_market(existing_us_market=None):
    existing_us_market = existing_us_market or {}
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
        old_map = {x.get("symbol"): x for x in existing_us_market.get(category, []) if isinstance(x, dict)}
        for symbol, name in items.items():
            fetched = False
            try:
                hist = yf.Ticker(symbol).history(period="7d")
                valid_closes = [float(v) for v in hist["Close"].tolist() if is_valid_num(v) and float(v) > 0]
                if len(valid_closes) >= 2:
                    close = valid_closes[-1]
                    prev = valid_closes[-2]
                    pct = ((close - prev) / prev) * 100
                    if is_valid_num(close) and is_valid_num(pct):
                        result[category].append({
                            "symbol": symbol,
                            "name": name,
                            "price": round(close, 3 if symbol == "TWD=X" else 2),
                            "change_pct": round(pct, 2)
                        })
                        fetched = True
                        if symbol == "^GSPC":
                            valid_idx = hist.dropna(subset=["Close"]).index
                            last_dt = valid_idx[-1].date()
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

            if not fetched and symbol in old_map:
                old_item = old_map[symbol]
                if is_valid_num(old_item.get("price")) and is_valid_num(old_item.get("change_pct")):
                    result[category].append(old_item)

    tx_night = get_tx_night_session()
    if not is_valid_num(tx_night.get("price")) or tx_night.get("price", 0) <= 0:
        old_indices = existing_us_market.get("indices", [])
        old_tx = next((x for x in old_indices if "台指期" in x.get("name", "") and is_valid_num(x.get("price")) and x.get("price", 0) > 0), None)
        if old_tx:
            tx_night = dict(old_tx)
            old_td = tx_night.get("trade_date", "前日")
            tx_night["symbol"] = f"TXN · {old_td}舊值"
            tx_night["is_stale"] = True
    if is_valid_num(tx_night.get("price")) and tx_night.get("price", 0) > 0:
        result["indices"].append(tx_night)

    result["market_status"] = {
        "is_closed": is_us_closed,
        "last_trade_date": latest_us_date_str,
        "label": f"🌙 美股昨日休市（顯示 {latest_us_date_str} 收盤）" if is_us_closed else ""
    }
    return result

def get_tpex_margin_from_histock():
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
            target_tables = [t for t in tables if "融資餘額" in t.get_text()] if idx == 0 else [
                t for t in tables if ("上櫃" in t.get_text() or "櫃買" in t.get_text()) and "融資餘額" in t.get_text()
            ]
            for tbl in target_tables:
                for row in tbl.find_all("tr")[1:]:
                    tds = [td.get_text(strip=True) for td in row.find_all(["td", "th"])]
                    if len(tds) >= 2:
                        m_d = parse_md_from_any_date_str(tds[0])
                        if m_d:
                            clean_v = tds[1].replace(",", "").replace("億", "").strip()
                            try:
                                v_f = float(clean_v)
                                if is_valid_num(v_f) and 300 <= v_f <= 2500:
                                    otc_table_map[m_d] = round(v_f, 1)
                                    if m_d not in days_order:
                                        days_order.append(m_d)
                            except ValueError:
                                pass
                if len(days_order) >= 2:
                    latest_d, prev_d = days_order[0], days_order[1]
                    curr_b, prev_b = otc_table_map[latest_d], otc_table_map[prev_d]
                    return latest_d, curr_b, round(curr_b - prev_b, 1)
        except Exception as e:
            print(f"HiStock error ({u}): {e}")
    return "", 0.0, 0.0

def get_tpex_margin_post(target_date):
    d_west = target_date.strftime("%Y/%m/%d")
    req_h = dict(HEADERS)
    req_h["Referer"] = "https://www.tpex.org.tw/zh-tw/mainboard/trading/margin-trading/transactions.html"
    try:
        res = requests.post("https://www.tpex.org.tw/www/zh-tw/margin/balance", data={"date": d_west, "id": "", "response": "json"}, headers=req_h, timeout=12)
        if res.status_code == 200 and res.text.strip().startswith("{"):
            j = res.json()
            for tbl in j.get("tables", []):
                for row in tbl.get("summary", []) + tbl.get("tfoot", []) + tbl.get("data", [])[-3:]:
                    big_nums = [int(str(c).replace(",", "").strip()) for c in row if str(c).replace(",", "").strip().isdigit() and int(str(c).replace(",", "").strip()) > 10000000]
                    if len(big_nums) >= 2:
                        prev_b, curr_b = round(big_nums[0] / 100000.0, 1), round(big_nums[1] / 100000.0, 1)
                        if 300 <= curr_b <= 2500 and abs(curr_b - prev_b) < 100:
                            return curr_b, round(curr_b - prev_b, 1)
    except Exception as e:
        print(f"TPEx POST [{d_west}] error: {e}")
    return 0.0, 0.0

def get_tw_margin(existing_margin):
    prev_tpex_bal = existing_margin.get("tpex_balance", 0.0)
    prev_tpex_diff = existing_margin.get("tpex_diff", 0.0)
    if not is_valid_num(prev_tpex_bal) or prev_tpex_bal > 1800 or abs(prev_tpex_diff) >= 100:
        prev_tpex_bal = prev_tpex_diff = 0.0

    margin = {
        "date": existing_margin.get("date", ""),
        "status_label": "",
        "twse_balance": existing_margin.get("twse_balance", 0.0) if is_valid_num(existing_margin.get("twse_balance")) else 0.0,
        "twse_diff": existing_margin.get("twse_diff", 0.0) if is_valid_num(existing_margin.get("twse_diff")) else 0.0,
        "tpex_balance": prev_tpex_bal,
        "tpex_diff": prev_tpex_diff
    }

    _, hs_tpex_bal, hs_tpex_diff = get_tpex_margin_from_histock()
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
        try:
            res_m = requests.get(f"https://www.twse.com.tw/rwd/zh/marginTrading/MI_MARGN?response=json&date={date_str}&selectType=MS", headers=HEADERS, timeout=12).json()
            if res_m.get("stat") == "OK":
                for tbl in res_m.get("tables", []):
                    for row in tbl.get("data", []):
                        if "融資金額" in str(row[0]):
                            prev_bal, curr_bal = clean_num(row[4]) / 1e5, clean_num(row[5]) / 1e5
                            if curr_bal > 0:
                                margin["twse_balance"] = round(curr_bal, 1)
                                margin["twse_diff"] = round(curr_bal - prev_bal, 1)
                                found_twse = True
                                break
        except Exception as e:
            print(f"TWSE margin {date_str} error: {e}")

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
    chips = {
        "date": existing_chips.get("date", NOW.strftime("%m/%d")),
        "is_closed": False,
        "status_label": "",
        "institutional": existing_chips.get("institutional", {"foreign": 0.0, "trust": 0.0, "dealer": 0.0, "total": 0.0}),
        "margin": get_tw_margin(existing_chips.get("margin", {}))
    }

    target_date, twse_inst_data = None, None
    for offset in range(0, 8):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() >= 5:
            continue
        if offset == 0 and (NOW.hour < 15 or (NOW.hour == 15 and NOW.minute < 15)):
            continue
        try:
            res = requests.get(f"https://www.twse.com.tw/rwd/zh/fund/BFI82U?response=json&dayDate={dt.strftime('%Y%m%d')}&type=day", headers=HEADERS, timeout=12).json()
            if res.get("stat") == "OK" and res.get("data"):
                target_date, twse_inst_data = dt, res["data"]
                break
        except Exception as e:
            print(f"TWSE check error: {e}")

    if not target_date:
        return chips

    chips["date"] = target_date.strftime("%m/%d")
    if NOW.weekday() < 5 and (NOW.hour > 15 or (NOW.hour == 15 and NOW.minute >= 15)) and target_date.date() < NOW.date():
        chips["is_closed"] = True
        chips["status_label"] = f"⏸ 台股今日休市（顯示 {chips['date']} 籌碼）"
    elif NOW.weekday() < 5:
        chips["status_label"] = f"顯示前日 {chips['date']} 收盤籌碼"

    twse_foreign = twse_trust = twse_dealer = 0.0
    for row in twse_inst_data:
        name, diff = str(row[0]), clean_num(row[3]) / 1e8
        if "自營商(自行買賣)" in name or "自營商(避險)" in name:
            twse_dealer += diff
        elif "投信" in name:
            twse_trust += diff
        elif "外資及陸資" in name:
            twse_foreign += diff

    tpex_foreign = tpex_trust = tpex_dealer = 0.0
    try:
        res_tpex = requests.get(f"https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade?type=Daily§=EW&date={target_date.strftime('%Y/%m/%d')}&response=json", headers=HEADERS, timeout=12).json()
        for tbl in res_tpex.get("tables", []):
            for row in tbl.get("data", []):
                label, diff = str(row[0]), clean_num(row[-1]) / 1e8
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

# =====================================================================
# 新增模組（獨立第 4 分頁）：上市大盤估值與外資持股水位（徹底修正版）
# =====================================================================

CORE_TW50_WEIGHTS = {
    "2330": 37.5, "2317": 3.8, "2454": 3.1, "2308": 1.8, "2881": 1.6,
    "2882": 1.5, "2382": 1.5, "2412": 1.3, "2891": 1.2, "3711": 1.1,
    "2886": 1.0, "2303": 0.9, "2884": 0.8, "2885": 0.8, "1216": 0.7,
    "2892": 0.7, "3231": 0.7, "2357": 0.7, "3008": 0.6, "2345": 0.6,
    "3034": 0.6, "2379": 0.6, "5880": 0.6, "2880": 0.6, "2002": 0.6,
    "3017": 0.5, "2383": 0.5, "2395": 0.5, "6669": 0.5, "3661": 0.5
}

def _is_clean_val_rec(rec):
    if not isinstance(rec, dict):
        return False
    pe = clean_num(rec.get("pe", 0))
    pb = clean_num(rec.get("pb", 0))
    dy = clean_num(rec.get("yield", 0))
    fp = clean_num(rec.get("foreign_pct", 0))
    # 嚴格排除舊殘留的 114.0（民國年誤讀）與 >8 的異常淨值比/殖利率
    if pe == 114.0 or pb > 8.0 or dy > 8.0:
        return False
    return (8.0 <= pe <= 45.0) and (1.0 <= pb <= 6.5) and (1.0 <= dy <= 8.0) and (30.0 <= fp <= 55.0)

def _fetch_foreign_pct_html(date_str):
    """透過證交所靜態 HTML 報表抓取全上市外資持股比例 (%) 與持有市值（兆元）"""
    # 1. HTML 靜態報表（GitHub Actions 美國機房可穩定讀取）
    try:
        url = f"https://www.twse.com.tw/fund/MI_QFIIS_cat?response=html&date={date_str}"
        res = requests.get(url, headers=HEADERS, timeout=12)
        if res.status_code == 200 and "<table" in res.text:
            soup = BeautifulSoup(res.text, "html.parser")
            total_mkt = 0.0
            foreign_mkt = 0.0
            for tr in soup.find_all("tr"):
                tds = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
                if len(tds) >= 4:
                    row_txt = "".join(tds)
                    if any(k in row_txt for k in ["合計", "全體", "總計"]):
                        bigs = sorted([clean_num(x) for x in tds if clean_num(x) > 1_000_000], reverse=True)
                        if len(bigs) >= 2:
                            total_mkt, foreign_mkt = bigs[0], bigs[1]
                            break
                        pcts = [clean_num(x) for x in tds if 30.0 <= clean_num(x) <= 55.0]
                        if pcts:
                            return round(pcts[-1], 2), (round(bigs[0] * pcts[-1] / 100.0 / 1e6, 2) if bigs else 0.0)
            if total_mkt > 0 and foreign_mkt > 0:
                fp = (foreign_mkt / total_mkt) * 100.0
                if 30.0 <= fp <= 55.0:
                    return round(fp, 2), round(foreign_mkt / 1_000_000.0, 2)
    except Exception as e:
        print(f"HTML MI_QFIIS_cat ({date_str}) error: {e}")

    # 2. 備援：證交所 OpenAPI MI_QFIIS_cat（最新交易日）
    try:
        open_url = "https://openapi.twse.com.tw/v1/fund/MI_QFIIS_cat"
        res_o = requests.get(open_url, headers=HEADERS, timeout=12).json()
        if isinstance(res_o, list):
            tot_m = for_m = 0.0
            for item in res_o:
                # 欄位通常包含 TotalMarketValue, ForeignInvestorsMarketValue 或中文鍵名
                vals = [clean_num(v) for v in item.values() if clean_num(v) > 10_000]
                vals.sort(reverse=True)
                if len(vals) >= 2 and vals[0] >= vals[1]:
                    tot_m += vals[0]
                    for_m += vals[1]
            if tot_m > 0 and for_m > 0:
                fp = (for_m / tot_m) * 100.0
                if 30.0 <= fp <= 55.0:
                    return round(fp, 2), round(for_m / 1_000_000.0, 2)
    except Exception as e:
        print(f"OpenAPI MI_QFIIS_cat error: {e}")

    return 0.0, 0.0

def _fetch_pe_pb_dy_from_openapi():
    """透過證交所官方 OpenAPI (BWIBBU_ALL) 具名欄位精算全上市核心權值加權 PE / PB / 殖利率"""
    try:
        url = "https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL"
        res = requests.get(url, headers=HEADERS, timeout=15).json()
        if isinstance(res, list) and len(res) > 100:
            sum_w_pe = sum_pe = 0.0
            sum_w_pb = sum_pb = 0.0
            sum_w_dy = sum_dy = 0.0
            for item in res:
                code = str(item.get("Code", "")).strip()
                if code not in CORE_TW50_WEIGHTS:
                    continue
                w = CORE_TW50_WEIGHTS[code]
                r_pe = clean_num(item.get("PEratio", 0))
                r_pb = clean_num(item.get("PBratio", 0))
                r_dy = clean_num(item.get("DividendYield", 0))

                if 5.0 <= r_pe <= 60.0:
                    sum_w_pe += w
                    sum_pe += w * r_pe
                if 0.5 <= r_pb <= 12.0:
                    sum_w_pb += w
                    sum_pb += w * r_pb
                if 0.2 <= r_dy <= 12.0:
                    sum_w_dy += w
                    sum_dy += w * r_dy

            if sum_w_pe > 20.0 and sum_w_pb > 20.0 and sum_w_dy > 20.0:
                return (
                    round(sum_pe / sum_w_pe, 2),
                    round(sum_pb / sum_w_pb, 2),
                    round(sum_dy / sum_w_dy, 2)
                )
    except Exception as e:
        print(f"OpenAPI BWIBBU_ALL error: {e}")
    return 0.0, 0.0

def _fetch_pe_pb_dy_from_html(date_str):
    """透過證交所 HTML 報表 BWIBBU_d 抓取指定日期之核心權值加權 PE / PB / 殖利率"""
    try:
        url = f"https://www.twse.com.tw/exchangeReport/BWIBBU_d?response=html&date={date_str}&selectType=ALL"
        res = requests.get(url, headers=HEADERS, timeout=12)
        if res.status_code == 200 and "<table" in res.text:
            soup = BeautifulSoup(res.text, "html.parser")
            # 先從表頭辨識「殖利率」、「本益比」、「股價淨值比」的精確欄位索引，杜絕抓到民國年 114
            pe_idx = pb_idx = dy_idx = -1
            for tr in soup.find_all("tr"):
                ths = [th.get_text(strip=True) for th in tr.find_all(["th", "td"])]
                if "證券代號" in ths and "本益比" in ths:
                    for i, h in enumerate(ths):
                        if "殖利率" in h:
                            dy_idx = i
                        elif "本益比" in h:
                            pe_idx = i
                        elif "股價淨值比" in h:
                            pb_idx = i
                    break

            if pe_idx > 0 and pb_idx > 0 and dy_idx > 0:
                sum_w_pe = sum_pe = sum_w_pb = sum_pb = sum_w_dy = sum_dy = 0.0
                for tr in soup.find_all("tr"):
                    tds = [td.get_text(strip=True) for td in tr.find_all("td")]
                    if len(tds) > max(pe_idx, pb_idx, dy_idx):
                        code = tds[0].strip()
                        if code not in CORE_TW50_WEIGHTS:
                            continue
                        w = CORE_TW50_WEIGHTS[code]
                        r_pe = clean_num(tds[pe_idx])
                        r_pb = clean_num(tds[pb_idx])
                        r_dy = clean_num(tds[dy_idx])
                        if 5.0 <= r_pe <= 60.0:
                            sum_w_pe += w
                            sum_pe += w * r_pe
                        if 0.5 <= r_pb <= 12.0:
                            sum_w_pb += w
                            sum_pb += w * r_pb
                        if 0.2 <= r_dy <= 12.0:
                            sum_w_dy += w
                            sum_dy += w * r_dy

                if sum_w_pe > 20.0 and sum_w_pb > 20.0 and sum_w_dy > 20.0:
                    return (
                        round(sum_pe / sum_w_pe, 2),
                        round(sum_pb / sum_w_pb, 2),
                        round(sum_dy / sum_w_dy, 2)
                    )
    except Exception as e:
        print(f"HTML BWIBBU_d ({date_str}) error: {e}")
    return 0.0, 0.0, 0.0

def get_twse_market_valuation(existing_val):
    """
    管理第 4 分頁「上市大盤估值與外資水位」：
    - 自動清除舊錯誤資料（如 114.0 倍）
    - 優先透過證交所 HTML 靜態報表回溯近 60 個交易日，並以官方 OpenAPI 作為最新交易日雙重保證
    """
    existing_val = existing_val or {}
    history_list = existing_val.get("history", [])
    if not isinstance(history_list, list):
        history_list = []

    by_date = {}
    for item in history_list:
        if _is_clean_val_rec(item) and item.get("date"):
            by_date[item["date"]] = item

    lookback_days = 6 if len(by_date) >= 55 else 95
    fetched_count = 0

    # 先取得最新交易日 OpenAPI 基準值，作為 HTML 偶發連線失敗時的兜底
    api_pe, api_pb, api_dy = _fetch_pe_pb_dy_from_openapi()
    api_fp, api_trillion = _fetch_foreign_pct_html(NOW.strftime("%Y%m%d"))
    print(f"[OpenAPI 最新基準] 外資水位={api_fp}%, PE={api_pe}, PB={api_pb}, 殖利率={api_dy}%")

    for offset in range(0, lookback_days):
        if len(by_date) >= 60 and offset > 5:
            break
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() >= 5:
            continue
        if offset == 0 and (NOW.hour < 15 or (NOW.hour == 15 and NOW.minute < 20)):
            continue

        iso_str = dt.strftime("%Y-%m-%d")
        date_str = dt.strftime("%Y%m%d")
        md_str = dt.strftime("%m/%d")

        if iso_str in by_date and offset >= 2:
            continue

        fp, trl = _fetch_foreign_pct_html(date_str)
        pe, pb, dy = _fetch_pe_pb_dy_from_html(date_str)

        # 若是最近 3 個日曆日且 HTML 暫未命中，使用 OpenAPI 最新值補齊
        if offset <= 3:
            if fp <= 0 and api_fp > 0:
                fp, trl = api_fp, api_trillion
            if pe <= 0 and api_pe > 0:
                pe, pb, dy = api_pe, api_pb, api_dy

        rec = {
            "date": iso_str,
            "md": md_str,
            "foreign_pct": round(fp, 2),
            "foreign_trillion": round(trl, 2),
            "pe": round(pe, 2),
            "pb": round(pb, 2),
            "yield": round(dy, 2)
        }
        if _is_clean_val_rec(rec):
            by_date[iso_str] = rec
            fetched_count += 1
            if lookback_days > 10:
                time.sleep(0.3)

    # 若歷史回溯因週末/休市僅抓到少數幾筆，至少確保最新一個交易日有 OpenAPI 真實數據
    if not by_date and api_pe > 0 and api_fp > 0:
        last_bd = NOW - datetime.timedelta(days=1 if NOW.weekday() != 6 else 2)
        iso_s = last_bd.strftime("%Y-%m-%d")
        by_date[iso_s] = {
            "date": iso_s,
            "md": last_bd.strftime("%m/%d"),
            "foreign_pct": api_fp,
            "foreign_trillion": api_trillion,
            "pe": api_pe,
            "pb": api_pb,
            "yield": api_dy
        }

    sorted_dates = sorted(by_date.keys())[-60:]
    clean_history = [by_date[d] for d in sorted_dates]

    if not clean_history:
        return {}

    latest = clean_history[-1]
    prev = clean_history[-2] if len(clean_history) >= 2 else latest

    def calc_stats(key):
        vals = [float(x.get(key, 0)) for x in clean_history if is_valid_num(x.get(key)) and float(x.get(key, 0)) > 0]
        if not vals:
            return {"current": 0.0, "diff": 0.0, "min60": 0.0, "max60": 0.0}
        curr_v = float(latest.get(key, vals[-1]))
        prev_v = float(prev.get(key, curr_v))
        return {
            "current": round(curr_v, 2),
            "diff": round(curr_v - prev_v, 2),
            "min60": round(min(vals), 2),
            "max60": round(max(vals), 2)
        }

    print(f"上市大盤估值與外資水位更新完成（本次新增/更新 {fetched_count} 筆，累計保留 {len(clean_history)} 個交易日）")
    return {
        "updated_date": latest.get("md", NOW.strftime("%m/%d")),
        "market_scope": "臺灣證券交易所 (TWSE) 上市集中市場加權統計",
        "foreign_holding": {
            **calc_stats("foreign_pct"),
            "trillion_ntd": latest.get("foreign_trillion", 0.0)
        },
        "pe": calc_stats("pe"),
        "pb": calc_stats("pb"),
        "dividend_yield": calc_stats("yield"),
        "history": clean_history
    }

def fetch_upcoming_corporate_earnings(start_date, end_date):
    events_by_iso = {}
    for comp in TRACKED_EARNINGS_COMPANIES:
        sym = comp["symbol"]
        cname = comp["name"]
        mkt = comp["market"]
        is_hot = comp["hot"]
        try:
            tk = yf.Ticker(sym)
            cal = tk.calendar
            target_dt = None

            if isinstance(cal, dict):
                ed_list = cal.get("Earnings Date")
                if isinstance(ed_list, list) and len(ed_list) > 0:
                    first_ed = ed_list[0]
                    if isinstance(first_ed, datetime.datetime):
                        target_dt = first_ed.date()
                    elif isinstance(first_ed, datetime.date):
                        target_dt = first_ed

            if target_dt:
                tw_event_date = target_dt + datetime.timedelta(days=1) if mkt == "US" else target_dt
                if start_date <= tw_event_date <= end_date:
                    iso_str = tw_event_date.strftime("%Y-%m-%d")
                    events_by_iso.setdefault(iso_str, [])
                    if mkt == "US":
                        title = f"{'🔥 ' if is_hot else ''}{cname} ({sym}) 盤後財報公布（台灣時間清晨）"
                        ev_time = "05:00"
                    else:
                        title = f"{'🔥 ' if is_hot else ''}🇹🇼 {cname} 財報 / 法說會重點日"
                        ev_time = "14:00"
                    events_by_iso[iso_str].append({
                        "time": ev_time,
                        "type": "EARNINGS",
                        "title": title,
                        "hot": is_hot
                    })
        except Exception as e:
            print(f"Earnings date check skipped for {sym}: {e}")

    return events_by_iso

def build_dynamic_calendar_and_48h():
    today = NOW.date()
    wd = today.weekday()
    diff_to_mon = 1 if wd == 6 else -wd
    w1_mon = today + datetime.timedelta(days=diff_to_mon)
    w2_mon = w1_mon + datetime.timedelta(days=7)
    w2_fri = w2_mon + datetime.timedelta(days=4)

    corp_earnings_map = fetch_upcoming_corporate_earnings(w1_mon, w2_fri)
    weekday_names = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]

    def get_events_for_date(d):
        iso_key = d.strftime("%Y-%m-%d")
        evs = []

        if iso_key in CENTRAL_BANK_EVENTS:
            for item in CENTRAL_BANK_EVENTS[iso_key]:
                evs.append(dict(item))

        if iso_key in corp_earnings_map:
            for item in corp_earnings_map[iso_key]:
                evs.append(dict(item))

        if d.day == 10:
            evs.append({"time": "17:00", "type": "EARNINGS", "title": "🇹🇼 台股上市櫃上月合併營收公布截止日（追蹤台積電/鴻海/廣達等）", "hot": False})
        elif d.day in (7, 8, 9) and d.weekday() == 0:
            evs.append({"time": "14:00", "type": "EARNINGS", "title": "🇹🇼 台股上市櫃月營收密集公布期", "hot": False})

        if d.weekday() == 2:
            if 15 <= d.day <= 21:
                evs.append({"time": "13:30", "type": "MACRO", "title": "🔥 台指期與月選擇權結算日（留意尾盤波動）", "hot": True})
            else:
                evs.append({"time": "13:30", "type": "MACRO", "title": "台股週選擇權結算", "hot": False})

        if d.weekday() == 3:
            evs.append({"time": "21:30", "type": "MACRO", "title": "美國當週初領失業金人數", "hot": False})

        if not evs:
            if d.weekday() == 0:
                evs.append({"time": "09:00", "type": "MACRO", "title": "本週國際股市開盤與台股資金輪動觀察", "hot": False})
            elif d.weekday() == 1:
                evs.append({"time": "14:30", "type": "EARNINGS", "title": "台股上市櫃法說會與法人籌碼動向", "hot": False})
            elif d.weekday() == 4:
                evs.append({"time": "22:00", "type": "MACRO", "title": "美國週末前總經指標與科技股表現", "hot": False})

        evs.sort(key=lambda x: str(x.get("time", "99:99")).zfill(5))
        return evs

    def build_week(mon_date, label_prefix):
        fri_date = mon_date + datetime.timedelta(days=4)
        days_list = []
        for i in range(5):
            d = mon_date + datetime.timedelta(days=i)
            md_str = d.strftime("%m/%d")
            days_list.append({
                "date": f"{weekday_names[d.weekday()]} {md_str}",
                "md": md_str,
                "is_today": (d == today),
                "is_past": (d < today),
                "events": get_events_for_date(d)
            })
        return {
            "week_label": f"{label_prefix} ({mon_date.strftime('%m/%d')} - {fri_date.strftime('%m/%d')})",
            "days": days_list
        }

    calendar_weeks = [
        build_week(w1_mon, "本週重點時程 (W1)"),
        build_week(w2_mon, "下週提前預警 (W2)")
    ]

    upcoming_48h = []
    for offset in range(0, 10):
        d = today + datetime.timedelta(days=offset)
        if d.weekday() >= 5:
            continue
        day_label = "今日" if offset == 0 else ("明日" if offset == 1 else f"{weekday_names[d.weekday()]} ({d.strftime('%m/%d')})")
        for ev in get_events_for_date(d):
            tag_name = "央行/決戰" if ev.get("hot") else ("美台財報" if ev.get("type") == "EARNINGS" else "總經/結算")
            upcoming_48h.append({
                "time": f"{day_label} {ev['time']}",
                "tag": tag_name,
                "title": ev["title"],
                "hot": bool(ev.get("hot", False))
            })
            if len(upcoming_48h) >= 3:
                break
        if len(upcoming_48h) >= 3:
            break

    return calendar_weeks, upcoming_48h

def detect_analysis_mode(market_data):
    indices = {x.get("symbol", ""): x for x in market_data.get("indices", [])}
    adr = {x.get("symbol", ""): x for x in market_data.get("adr", [])}

    ixic_pct = float(indices.get("^IXIC", {}).get("change_pct", 0.0))
    sox_pct = float(indices.get("^SOX", {}).get("change_pct", 0.0))
    tsm_pct = float(adr.get("TSM", {}).get("change_pct", 0.0))

    triggers = []
    if abs(ixic_pct) >= 1.5:
        triggers.append(f"那斯達克 ({ixic_pct:+.2f}%)")
    if abs(sox_pct) >= 2.0:
        triggers.append(f"費城半導體 ({sox_pct:+.2f}%)")
    if abs(tsm_pct) >= 2.5:
        triggers.append(f"台積電ADR ({tsm_pct:+.2f}%)")

    all_movers = market_data.get("mag7", []) + market_data.get("semi", []) + market_data.get("adr", [])
    top_mover = max(all_movers, key=lambda x: abs(float(x.get("change_pct", 0.0)))) if all_movers else None

    if len(triggers) > 0:
        return "STYLE_1", triggers, top_mover
    return "STYLE_2", [], top_mover

def build_rule_based_brief(market_data, tw_chips, upcoming_48h):
    mode, triggers, top_mover = detect_analysis_mode(market_data)
    indices = {x.get("symbol", ""): x for x in market_data.get("indices", [])}
    macro = {x.get("symbol", ""): x for x in market_data.get("macro", [])}
    tx = next((x for x in market_data.get("indices", []) if "台指期" in x.get("name", "")), {})

    tx_is_valid = (tx.get("price", 0) > 0) and (not tx.get("is_stale", False))
    ixic_pct = float(indices.get("^IXIC", {}).get("change_pct", 0.0))
    sox_pct = float(indices.get("^SOX", {}).get("change_pct", 0.0))
    tx_price = int(tx.get("price", 0))
    tx_diff = int(tx.get("diff_pts", 0))
    tx_pct = float(tx.get("change_pct", 0.0))
    tx_date = tx.get("trade_date", "")

    inst = tw_chips.get("institutional", {})
    margin = tw_chips.get("margin", {})
    foreign_val = float(inst.get("foreign", 0.0))
    trust_val = float(inst.get("trust", 0.0))
    twse_diff = float(margin.get("twse_diff", 0.0))
    tpex_diff = float(margin.get("tpex_diff", 0.0))
    twd_price = macro.get("TWD=X", {}).get("price", 0)
    vix_pct = float(macro.get("^VIX", {}).get("change_pct", 0.0))

    if mode == "STYLE_1":
        lead_str = "、".join(triggers[:2])
        is_bull = (sox_pct + ixic_pct) >= 0
        if is_bull:
            one_liner = f"{lead_str}強勢表態，電子權值與題材族群迎跳空攻勢"
        else:
            one_liner = f"{lead_str}明顯回檔，開盤留意電子權值與跳空缺口防守"

        mover_sym = top_mover.get("symbol", "NVDA") if top_mover else "NVDA"
        mover_name = top_mover.get("name", "指標股") if top_mover else "指標股"
        mover_pct = float(top_mover.get("change_pct", 0.0)) if top_mover else 0.0
        tw_group = STOCK_TO_TW_GROUP.get(mover_sym, "台股電子權值與 AI 供應鏈")

        points = [
            {
                "title": f"{mover_name}領軍族群風向",
                "desc": f"{mover_name} ({mover_sym}) 單日波動 {mover_pct:+.2f}%，直接牽動{tw_group}表現。"
            },
            {
                "title": "夜盤抗跌與開盤力道",
                "desc": f"{tx_date}夜盤收 {tx_price:,} 點（{tx_diff:+d} 點 / {tx_pct:+.2f}%），觀察開盤後缺口支撐強弱。" if tx_is_valid else f"費半 {sox_pct:+.2f}%、那指 {ixic_pct:+.2f}%，留意開盤電子權值跳空壓力。"
            },
            {
                "title": "外資現貨順勢追價觀察",
                "desc": f"前日外資 {foreign_val:+.1f} 億、投信 {trust_val:+.1f} 億，觀察外資今日現貨是否順勢擴大買賣超。"
            }
        ]
        return {"one_liner": one_liner, "points": points}

    else:
        next_ev = upcoming_48h[0] if upcoming_48h else {"time": "近期", "title": "重要總經數據公布"}
        one_liner = f"美股區間震盪（那指{ixic_pct:+.2f}%），盤面聚焦內資籌碼與事件節奏"

        points = [
            {
                "title": "內資籌碼與融資風向",
                "desc": f"前日投信 {trust_val:+.1f} 億、外資 {foreign_val:+.1f} 億，上市融資 {twse_diff:+.1f} 億、上櫃 {tpex_diff:+.1f} 億，留意中小型股輪動。"
            },
            {
                "title": "重大事件前夕避險節奏",
                "desc": f"緊盯「{next_ev['time']} {next_ev['title'][:18]}」，事件揭曉前資金傾向控管部位、區間操作。"
            },
            {
                "title": "匯率與波動率防禦指標",
                "desc": f"台幣匯率 {twd_price}、VIX 變動 {vix_pct:+.2f}%，{tx_date}夜盤 {tx_diff:+d} 點，留意大型權值股穩盤力道。" if (twd_price and tx_is_valid) else f"台幣匯率 {twd_price}、VIX 變動 {vix_pct:+.2f}%，建議高出低進不盲目追高。"
            }
        ]
        return {"one_liner": one_liner, "points": points}

def generate_ai_brief(market_data, tw_chips, upcoming_48h):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return build_rule_based_brief(market_data, tw_chips, upcoming_48h)

    mode, triggers, top_mover = detect_analysis_mode(market_data)
    is_us_closed = market_data.get("market_status", {}).get("is_closed", False)
    client = genai.Client(api_key=api_key)

    clean_indices = []
    for idx_item in market_data.get("indices", []):
        if "台指期" in idx_item.get("name", "") and idx_item.get("is_stale"):
            clean_indices.append({"name": "台指期夜盤", "status": "最新夜盤數據尚未結算或維護中，請勿引用舊夜盤漲跌"})
        else:
            clean_indices.append(idx_item)

    if mode == "STYLE_1":
        style_instruction = f"""
        【當前啟用模式：風格 1 — 盤勢與族群連動派】（觸發條件：{', '.join(triggers)}）
        - 寫作要求：昨晚美股科技／半導體指標出現顯著波動，台股開盤將由權值與供應鏈族群主導方向。
        - one_liner（22字內）：明確點出領漲或領跌指數／ADR 與台指期夜盤氣勢。
        - points（3個重點，每個標題 4-7 字、內文 35 字內）：
          第 1 點：必須點名昨晚波動最劇烈的 1～2 檔美股個股（例如 {top_mover.get('name') if top_mover else '半導體龍頭'}）及其漲跌幅，直接點出今日台股對應的受惠或受壓族群。
          第 2 點：結合台指期夜盤（05:00收盤）點數與漲跌（以日盤平盤參考價為基準計算），分析開盤跳空支撐或壓力。
          第 3 點：觀察外資現貨（前日數據）今日是否順勢追價或調節電子權值。
        """
    else:
        style_instruction = f"""
        【當前啟用模式：風格 2 — 籌碼與事件避險派】（美股區間震盪：那指未達 ±1.5%、費半未達 ±2.0%、TSM ADR 未達 ±2.5%）
        - 寫作要求：昨晚美股處於區間震盪、無單邊強趨勢，今日台股重心轉向內資籌碼與重大事件前的避險節奏。禁止寫出空泛的「留意權值股表現」。
        - one_liner（22字內）：點出美股震盪格局與內資／事件觀望重心。
        - points（3個重點，每個標題 4-7 字、內文 35 字內）：
          第 1 點：具體分析「外資、投信買賣超」與「上市／上櫃融資餘額增減」，判斷內資中小型股熱度或散戶槓桿動向。
          第 2 點：點名「未來 48 小時即將發生的重大財經事件」（參考：{json.dumps(upcoming_48h[:2], ensure_ascii=False)}），提醒事件前夕的資金避險或押寶節奏。
          第 3 點：結合台幣匯率、美債殖利率或 VIX 變化，給出偏多進攻、區間震盪或減碼觀望的具體節奏建議。
        """

    prompt = f"""
    你是一位專業的台股與美股戰情分析師。請根據以下最新數據與指定模式產出繁體中文盤前摘要：
    {style_instruction}

    【最新市場數據】
    - 美股是否休市：{"是（昨晚美股休市，聚焦台股內資與事件節奏）" if is_us_closed else "否（正常交易）"}
    - 四大指數與台指期夜盤：{json.dumps(clean_indices, ensure_ascii=False)}
    - 科技七巨頭：{json.dumps(market_data.get('mag7', []), ensure_ascii=False)}
    - 半導體指標股：{json.dumps(market_data.get('semi', []), ensure_ascii=False)}
    - 台灣 ADR：{json.dumps(market_data.get('adr', []), ensure_ascii=False)}
    - 宏觀與匯率：{json.dumps(market_data.get('macro', []), ensure_ascii=False)}
    - 台股籌碼與融資：{json.dumps(tw_chips, ensure_ascii=False)}

    請嚴格回傳純 JSON 格式（不要包含 markdown 標記），包含兩個欄位：
    1. "one_liner": 字串（不超過 22 字）
    2. "points": 陣列（包含 3 個物件，每個物件只有 "title" 與 "desc" 兩個字串欄位）
    """

    candidate_models = [
        "gemini-3.8-flash",
        "gemini-3.0-flash",
        "gemini-2.5-flash-latest",
        "gemini-flash-latest"
    ]
    for m_name in candidate_models:
        try:
            response = client.models.generate_content(model=m_name, contents=prompt)
            text = response.text.strip().removeprefix("```json").removesuffix("```").strip()
            parsed = json.loads(text)
            if parsed.get("one_liner") and isinstance(parsed.get("points"), list) and len(parsed["points"]) >= 3:
                print(f"AI 摘要生成成功（模式：{mode} / 模型：{m_name}）")
                return parsed
        except Exception as e:
            print(f"模型 {m_name} 呼叫失敗: {e}")

    print(f"AI 模型皆無法連線，自動切換至雙模式規則引擎（模式：{mode}）")
    return build_rule_based_brief(market_data, tw_chips, upcoming_48h)

def sanitize_json_obj(obj):
    if isinstance(obj, float):
        return 0.0 if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: sanitize_json_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_json_obj(v) for v in obj]
    return obj

def main():
    existing_data = {}
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                raw = f.read().replace(": NaN", ": 0").replace(":NaN", ":0")
                existing_data = json.loads(raw)
        except Exception as e:
            print(f"讀取舊 data.json 異常（將重建）: {e}")

    us_market = get_us_market(existing_data.get("us_market", {}))
    tw_chips = get_tw_chips(existing_data.get("tw_chips", {}))
    market_valuation = get_twse_market_valuation(existing_data.get("market_valuation", {}))
    calendar_weeks, upcoming_48h = build_dynamic_calendar_and_48h()
    ai_brief = generate_ai_brief(us_market, tw_chips, upcoming_48h)

    output = sanitize_json_obj({
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "version_label": "盤後籌碼更新版" if NOW.hour >= 15 else "盤前早報版",
        "us_market": us_market,
        "tw_chips": tw_chips,
        "market_valuation": market_valuation,
        "ai_brief": ai_brief,
        "upcoming_48h": upcoming_48h,
        "calendar_weeks": calendar_weeks,
        "earnings_chain": DEFAULT_EARNINGS_CHAIN
    })

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, allow_nan=False)
    print("data.json 更新成功！")

if __name__ == "__main__":
    main()
