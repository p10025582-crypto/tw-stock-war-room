import os
import re
import csv
import io
import math
import json
import datetime
import calendar
import urllib.parse
import xml.etree.ElementTree as ET
import requests
from bs4 import BeautifulSoup
import yfinance as yf
from google import genai

try:
    from youtube_transcript_api import YouTubeTranscriptApi
except ImportError:
    YouTubeTranscriptApi = None

try:
    from googlenewsdecoder import new_decoderv1
except ImportError:
    new_decoderv1 = None

TW_TZ = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(TW_TZ)
IS_MORNING_BRIEF = NOW.hour < 12

CHANNEL_ID = "UC0SDKT4nH1JRYfPsAJV02yQ"
CHANNEL_URL = f"https://www.youtube.com/channel/{CHANNEL_ID}"
CHANNEL_RSS_URL = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"

AFTER_HOURS_EXACT_KEYWORDS = ["盤後"]
CORE_STOCK_KEYWORDS = [
    "台股", "加權", "大盤", "外資", "法人", "收盤",
    "反彈", "止穩", "長下影線", "夜盤", "台指期", "權值", "記憶體", "ASIC"
]

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/html, application/xml, */*"
}

RAW_65D_PE_SERIES = [
    ("2026-09-01", "09/01", 23.19), ("2026-09-02", "09/02", 22.66), ("2026-09-03", "09/03", 22.49),
    ("2026-09-04", "09/04", 22.79), ("2026-09-07", "09/07", 23.16), ("2026-09-08", "09/08", 23.03),
    ("2026-09-09", "09/09", 23.03), ("2026-09-10", "09/10", 22.88), ("2026-09-11", "09/11", 22.49),
    ("2026-09-14", "09/14", 22.30), ("2026-09-15", "09/15", 22.10), ("2026-09-16", "09/16", 22.24),
    ("2026-09-17", "09/17", 22.42), ("2026-09-18", "09/18", 22.83), ("2026-09-21", "09/21", 23.06),
    ("2026-09-22", "09/22", 23.07), ("2026-09-23", "09/23", 23.21), ("2026-09-24", "09/24", 23.12),
    ("2026-09-29", "09/29", 22.90), ("2026-09-30", "09/30", 23.02), ("2026-10-01", "10/01", 23.22),
    ("2026-10-02", "10/02", 23.28), ("2026-10-05", "10/05", 23.88), ("2026-10-06", "10/06", 23.93),
    ("2026-10-07", "10/07", 23.93), ("2026-10-08", "10/08", 23.70), ("2026-10-12", "10/12", 23.69),
    ("2026-10-13", "10/13", 23.23), ("2026-10-14", "10/14", 23.37), ("2026-10-15", "10/15", 22.58),
    ("2026-10-16", "10/16", 22.65), ("2026-10-19", "10/19", 22.52), ("2026-10-20", "10/20", 22.26),
    ("2026-10-21", "10/21", 22.55), ("2026-10-22", "10/22", 22.15), ("2026-10-27", "10/27", 22.18),
    ("2026-10-28", "10/28", 22.63), ("2026-10-29", "10/29", 22.32), ("2026-10-30", "10/30", 21.76),
    ("2026-11-02", "11/02", 21.63), ("2026-11-03", "11/03", 20.85), ("2026-11-04", "11/04", 20.68),
    ("2026-11-05", "11/05", 20.02), ("2026-11-06", "11/06", 19.12), ("2026-11-09", "11/09", 20.07),
    ("2026-11-10", "11/10", 20.58), ("2026-11-11", "11/11", 21.32), ("2026-11-12", "11/12", 20.76),
    ("2026-11-13", "11/13", 21.05), ("2026-11-16", "11/16", 19.79), ("2026-11-17", "11/17", 19.33),
    ("2026-11-18", "11/18", 19.38), ("2026-11-19", "11/19", 18.54), ("2026-11-20", "11/20", 17.39),
    ("2026-11-23", "11/23", 17.77), ("2026-11-24", "11/24", 19.37), ("2026-11-25", "11/25", 18.44),
    ("2026-11-26", "11/26", 18.90), ("2026-11-27", "11/27", 18.98), ("2026-11-30", "11/30", 19.86),
    ("2026-12-01", "12/01", 20.07), ("2026-12-02", "12/02", 19.93), ("2026-12-03", "12/03", 20.31),
    ("2026-12-04", "12/04", 19.80)
]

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
    {"symbol": "2317.TW", "name": "鴻海 (2317)", "market": "TW", "hot": True},
    {"symbol": "2454.TW", "name": "聯發科 (2454)", "market": "TW", "hot": True},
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

ETF_CACHE_VERSION = "v5_tip_official_and_gnews"
FTSE_BATCH_QUERY = "臺灣指數公司 富時 臺灣50 臺灣中型100 納入 刪除"

ETF_TRACKED_TARGETS = [
    {
        "id": "MSCI",
        "code": "MSCI 台灣指數",
        "index_name": "MSCI 台灣指數（標準型／小型型）",
        "category": "MSCI",
        "months": [2, 5, 8, 11],
        "query": "MSCI 台灣指數 調整 新增 刪除",
        "official_url": "https://www.msci.com/index-review",
        "official_label": "MSCI 官方公告",
        "note": "生效日最後一盤（13:25）爆量"
    },
    {
        "id": "0050",
        "code": "0050 / 006208",
        "index_name": "富時臺灣 50 指數",
        "category": "FTSE",
        "months": [3, 6, 9, 12],
        "query": "臺灣50 0050 成分股 納入 刪除",
        "official_url": "https://www.taiwanindex.com.tw/news",
        "official_label": "臺灣指數公司公告",
        "note": "首週五公告、第三週五盤後生效"
    },
    {
        "id": "0051",
        "code": "0051",
        "index_name": "富時臺灣中型 100 指數",
        "category": "FTSE",
        "months": [3, 6, 9, 12],
        "query": "臺灣中型100 0051 成分股 納入 刪除",
        "official_url": "https://www.taiwanindex.com.tw/news",
        "official_label": "臺灣指數公司公告",
        "note": "搭配 0050 觀察中大型股升降"
    },
    {
        "id": "0052",
        "code": "0052",
        "index_name": "富時臺灣資訊科技指數",
        "category": "FTSE",
        "months": [3, 6, 9, 12],
        "query": "臺灣資訊科技指數 0052 富邦科技 納入 刪除",
        "official_url": "https://www.taiwanindex.com.tw/news",
        "official_label": "臺灣指數公司公告",
        "note": "高度集中半導體與 AI 權值股"
    },
    {
        "id": "0056",
        "code": "0056",
        "index_name": "富時臺灣高股息指數",
        "category": "FTSE",
        "months": [6, 12],
        "query": "臺灣高股息 0056 成分股 納入 刪除",
        "official_url": "https://www.taiwanindex.com.tw/news",
        "official_label": "臺灣指數公司公告",
        "note": "生效日後 5 日過渡期引發投信連續調整"
    },
    {
        "id": "00878",
        "code": "00878",
        "index_name": "MSCI 臺灣 ESG 永續高股息",
        "category": "HIGH_DIV",
        "months": [5, 11],
        "query": "00878 國泰永續高股息 換股 納入 刪除",
        "official_url": "https://www.cathaysite.com.tw/ETF/detail/BP",
        "official_label": "國泰投信官網",
        "note": "與 00919 等高息股重疊度高"
    },
    {
        "id": "00919",
        "code": "00919",
        "index_name": "臺灣精選高息指數",
        "category": "HIGH_DIV",
        "months": [5, 12],
        "query": "00919 群益台灣精選高息 換股 納入 刪除",
        "official_url": "https://www.capitalfund.com.tw/etf/product/detail/399/portfolio",
        "official_label": "群益投信官網",
        "note": "對中小型高息股拉抬／調節明顯"
    },
    {
        "id": "00929",
        "code": "00929",
        "index_name": "特選臺灣科技優息指數",
        "category": "HIGH_DIV",
        "months": [6],
        "query": "00929 復華台灣科技優息 換股 納入 刪除",
        "official_url": "https://www.fhtrust.com.tw/ETF/etf_detail/ETF21",
        "official_label": "復華投信官網",
        "note": "一年集中換股一次，衝擊電子股"
    }
]

SPECULATIVE_KEYWORDS = ["預測", "預估", "點名", "有望", "潛在", "搶先看", "猜測", "搶卡位", "有望納入"]

def is_valid_num(val):
    try:
        f = float(val)
        return not (math.isnan(f) or math.isinf(f))
    except:
        return False

def clean_num(val_str):
    try:
        s = str(val_str).replace(",", "").replace("%", "").replace("-", "").strip()
        if not s or s == ".":
            return 0.0
        if str(val_str).strip().startswith("-"):
            s = "-" + s
        f = float(s)
        return f if is_valid_num(f) else 0.0
    except:
        return 0.0

def safe_get_json(url, params=None, timeout=15):
    res = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
    if res.status_code != 200:
        return None
    txt = res.text.strip()
    if not txt or not (txt.startswith("{") or txt.startswith("[")):
        return None
    return json.loads(txt)

def parse_md_from_any_date_str(d_str):
    s = str(d_str).strip()
    m_sep = re.search(r'(\d{1,2})[/-](\d{1,2})$', s)
    if m_sep:
        return f"{int(m_sep.group(1)):02d}/{int(m_sep.group(2)):02d}"
    digits = re.sub(r'\D', '', s)
    if len(digits) >= 6:
        return f"{int(digits[-4:-2]):02d}/{int(digits[-2:]):02d}"
    return None

def _get_first_friday(year, month):
    first_day = datetime.date(year, month, 1)
    days_to_fri = (4 - first_day.weekday()) % 7
    return first_day + datetime.timedelta(days=days_to_fri)

def _get_third_friday(year, month):
    return _get_first_friday(year, month) + datetime.timedelta(days=14)

def _get_last_trading_day(year, month):
    last_dom = calendar.monthrange(year, month)[1]
    d = datetime.date(year, month, last_dom)
    while d.weekday() >= 5:
        d -= datetime.timedelta(days=1)
    return d

def _get_prev_n_trading_days_range(end_date, n=5):
    days = []
    d = end_date
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d -= datetime.timedelta(days=1)
    return days[-1], days[0]

def _get_next_n_trading_days_range(start_date, n=5):
    days = []
    d = start_date + datetime.timedelta(days=1)
    while len(days) < n:
        if d.weekday() < 5:
            days.append(d)
        d += datetime.timedelta(days=1)
    return days[0], days[-1]

def _get_expected_night_trade_date():
    for offset in range(1, 8):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() < 5:
            return dt.date()
    return (NOW - datetime.timedelta(days=1)).date()

def _get_target_afterhours_date_str():
    d = NOW.date()
    if NOW.hour < 13 or (NOW.hour == 13 and NOW.minute < 30):
        d = d - datetime.timedelta(days=1)
    while d.weekday() >= 5:
        d = d - datetime.timedelta(days=1)
    return d.isoformat()

def _pick_front_month_txf(quote_list):
    candidates = []
    for q in quote_list:
        sid = str(q.get("SymbolID", "")).strip()
        disp = str(q.get("DispCName", "")).strip()
        if sid.startswith("TXF") and "/" not in sid and "現貨" not in disp:
            lp = clean_num(q.get("CLastPrice"))
            if 15000 < lp < 50000:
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
                    target_p = settle_p if 15000 < settle_p < 50000 else close_p
                    if 15000 < target_p < 50000:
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

            if 15000 < ref_p < 50000 and abs(close_p - ref_p) < 3000:
                diff_val = close_p - ref_p
                pct = (diff_val / ref_p) * 100.0
            else:
                day_settle_p = _get_taifex_day_settlement(trade_dt)
                if 15000 < day_settle_p < 50000 and abs(close_p - day_settle_p) < 3000:
                    diff_val = close_p - day_settle_p
                    pct = (diff_val / day_settle_p) * 100.0
                else:
                    diff_val = cdiff
                    pct = cdiff_rate

            if abs(pct) > 15.0:
                return None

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
                if 15000 < close_p < 50000 and abs(diff_val) < 3000:
                    prev_p = close_p - diff_val
                    pct = (diff_val / prev_p) * 100 if prev_p > 0 else 0.0
                    if abs(pct) <= 15.0:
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
                    if 15000 < close_p < 50000 and abs(diff_val) < 3000:
                        prev_p = close_p - diff_val
                        pct = (diff_val / prev_p) * 100 if prev_p > 0 else 0.0
                        if abs(pct) <= 15.0:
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
        data = _parse_taifex_mis_night(expected_dt)
        source_used = "MIS"
        if not data:
            data = _parse_taifex_html_night(query_date, expected_md)
            source_used = "HTML"
        if not data:
            data = _parse_taifex_csv_night(query_date, expected_md)
            source_used = "CSV"
        if data and 15000 < data.get("price", 0) < 50000:
            print(f"[Night Debug] source={source_used}, date={query_date}, price={data['price']}, diff={data['diff_pts']}, pct={data['change_pct']}")
            return data
    except Exception as e:
        print(f"TAIFEX night session ({query_date}) error: {e}")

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
        "macro": {"^TNX": "美債10年期", "BZ=F": "布蘭特原油", "^VIX": "VIX恐慌指數", "DX-Y.NYB": "美元指數", "TWD=X": "美元/台幣"}
    }

    old_indices = existing_us_market.get("indices", [])
    old_tx = next((x for x in old_indices if "台指期" in x.get("name", "") and is_valid_num(x.get("price")) and x.get("price", 0) > 0), None)

    if not IS_MORNING_BRIEF and existing_us_market.get("indices"):
        out = {
            "indices": list(old_indices),
            "mag7": list(existing_us_market.get("mag7", [])),
            "semi": list(existing_us_market.get("semi", [])),
            "adr": list(existing_us_market.get("adr", [])),
            "macro": list(existing_us_market.get("macro", [])),
            "market_status": dict(existing_us_market.get("market_status", {"is_closed": False, "last_trade_date": "", "label": ""}))
        }
        for m_item in out["macro"]:
            if isinstance(m_item, dict) and m_item.get("symbol") == "BZ=F":
                m_item["name"] = "布蘭特原油"
        return out

    expected_us_date = (NOW - datetime.timedelta(days=1)).date()
    if NOW.weekday() == 0:
        expected_us_date = (NOW - datetime.timedelta(days=3)).date()
    elif NOW.weekday() == 6:
        expected_us_date = (NOW - datetime.timedelta(days=2)).date()

    result = {}
    latest_us_date_str = ""
    is_us_closed = False

    for category, items in tickers.items():
        result[category] = []
        old_map = {x.get("symbol"): x for x in existing_us_market.get(category, []) if isinstance(x, dict)}
        for symbol, name in items.items():
            fetched = False
            price_val = 0.0
            pct_val = 0.0
            item_date_str = ""
            try:
                tk = yf.Ticker(symbol)
                hist = tk.history(period="7d")
                valid_hist = hist.dropna(subset=["Close"]) if hist is not None and not hist.empty else None

                hist_last_dt = None
                if valid_hist is not None and len(valid_hist) >= 2:
                    closes = [float(v) for v in valid_hist["Close"].tolist() if is_valid_num(v) and float(v) > 0]
                    if len(closes) >= 2:
                        price_val = closes[-1]
                        prev_val = closes[-2]
                        pct_val = ((price_val - prev_val) / prev_val) * 100
                        hist_last_dt = valid_hist.index[-1].date()
                        item_date_str = hist_last_dt.strftime("%m/%d")
                        fetched = True

                if (not fetched) or (category != "macro" and hist_last_dt and hist_last_dt < expected_us_date):
                    try:
                        fi = tk.fast_info
                        fi_last = float(getattr(fi, "last_price", 0) or 0)
                        fi_prev = float(getattr(fi, "previous_close", 0) or 0)
                        if is_valid_num(fi_last) and is_valid_num(fi_prev) and fi_last > 0 and fi_prev > 0:
                            if (not fetched) or abs(fi_last - price_val) > 1e-4:
                                price_val = fi_last
                                pct_val = ((fi_last - fi_prev) / fi_prev) * 100
                                item_date_str = expected_us_date.strftime("%m/%d")
                                fetched = True
                                print(f"[US FastInfo] {symbol} 補抓更新: {price_val:.2f} ({pct_val:+.2f}%)")
                    except Exception as fe:
                        print(f"fast_info fallback error ({symbol}): {fe}")

                if fetched and is_valid_num(price_val) and is_valid_num(pct_val):
                    result[category].append({
                        "symbol": symbol,
                        "name": name,
                        "price": round(price_val, 3 if symbol == "TWD=X" else 2),
                        "change_pct": round(pct_val, 2),
                        "trade_date": item_date_str
                    })
                    if symbol == "^GSPC":
                        latest_us_date_str = item_date_str
                        if hist_last_dt and hist_last_dt < expected_us_date and item_date_str != expected_us_date.strftime("%m/%d"):
                            is_us_closed = True
            except Exception as e:
                print(f"Error fetching {symbol}: {e}")

            if not fetched and symbol in old_map:
                old_item = dict(old_map[symbol])
                if category == "macro" and symbol == "BZ=F":
                    old_item["name"] = "布蘭特原油"
                if is_valid_num(old_item.get("price")) and is_valid_num(old_item.get("change_pct")):
                    result[category].append(old_item)

    tx_night = get_tx_night_session()
    if not is_valid_num(tx_night.get("price")) or tx_night.get("price", 0) <= 0 or tx_night.get("is_stale"):
        if old_tx:
            tx_night = dict(old_tx)
            old_td = tx_night.get("trade_date", "前日")
            tx_night["symbol"] = f"TXN · {old_td}夜盤"
            tx_night["is_stale"] = False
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
        "status_label": existing_margin.get("status_label", ""),
        "twse_balance": existing_margin.get("twse_balance", 0.0) if is_valid_num(existing_margin.get("twse_balance")) else 0.0,
        "twse_diff": existing_margin.get("twse_diff", 0.0) if is_valid_num(existing_margin.get("twse_diff")) else 0.0,
        "tpex_balance": prev_tpex_bal,
        "tpex_diff": prev_tpex_diff
    }

    if not IS_MORNING_BRIEF:
        return margin

    _, hs_tpex_bal, hs_tpex_diff = get_tpex_margin_from_histock()
    if hs_tpex_bal > 0:
        margin["tpex_balance"] = hs_tpex_bal
        margin["tpex_diff"] = hs_tpex_diff

    for offset in range(1, 8):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() >= 5:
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

DEFAULT_TOP100_SYMBOLS = [
    "2330", "2454", "2317", "2308", "2881", "2882", "2382", "3711", "2891", "2886",
    "1216", "2002", "2412", "3008", "2884", "2885", "3231", "2303", "1301", "1303",
    "2603", "2892", "2379", "2880", "3034", "2345", "2383", "3661", "3017", "6669",
    "2207", "1101", "5880", "2883", "2887", "2609", "2615", "2357", "4938", "2408",
    "3037", "6505", "1590", "2912", "5871", "9910", "1326", "2890", "2327", "3443"
]

PE_BASIS_VERSION = "top100_v2_rebased"

def _extract_by_key_keywords(item_dict, keywords):
    if not isinstance(item_dict, dict):
        return ""
    for k, v in item_dict.items():
        ks = str(k).lower()
        if any(str(kw).lower() in ks for kw in keywords):
            return v
    return ""

def _parse_roc_or_iso_date(raw_d):
    s = str(raw_d).strip()
    if len(s) == 7 and s.isdigit():
        y = int(s[:3]) + 1911
        m = int(s[3:5])
        d = int(s[5:7])
        return f"{y:04d}-{m:02d}-{d:02d}", f"{m:02d}/{d:02d}"
    if len(s) == 8 and s.isdigit():
        y = int(s[:4])
        m = int(s[4:6])
        d = int(s[6:8])
        return f"{y:04d}-{m:02d}-{d:02d}", f"{m:02d}/{d:02d}"
    m_obj = re.search(r'(\d{4})[/-](\d{1,2})[/-](\d{1,2})', s)
    if m_obj:
        y, m, d = int(m_obj.group(1)), int(m_obj.group(2)), int(m_obj.group(3))
        return f"{y:04d}-{m:02d}-{d:02d}", f"{m:02d}/{d:02d}"
    return "", ""

def _is_clean_val_rec(rec):
    if not isinstance(rec, dict):
        return False
    pe = clean_num(rec.get("pe", 0))
    fp = clean_num(rec.get("foreign_pct", 0))
    if pe == 114.0:
        return False
    return (8.0 <= pe <= 45.0) or (30.0 <= fp <= 70.0)

def _get_twse_price_and_date():
    price_map = {}
    px_date_iso = ""
    px_date_md = ""
    try:
        res_px = safe_get_json("https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL", timeout=15)
        if isinstance(res_px, list):
            for row in res_px:
                if not px_date_iso:
                    raw_d = _extract_by_key_keywords(row, ["Date", "日期"])
                    d_iso, d_md = _parse_roc_or_iso_date(raw_d)
                    if d_iso:
                        px_date_iso, px_date_md = d_iso, d_md
                c = str(_extract_by_key_keywords(row, ["Code", "證券代號"])).strip()
                cp = clean_num(_extract_by_key_keywords(row, ["ClosingPrice", "收盤價"]))
                if c and cp > 0:
                    price_map[c] = cp
    except Exception as e:
        print(f"TWSE STOCK_DAY_ALL error: {e}")
    return price_map, px_date_iso, px_date_md

def _resolve_top100_symbols(existing_meta, price_map):
    curr_ym = NOW.strftime("%Y-%m")
    saved_ym = (existing_meta or {}).get("month", "")
    saved_syms = [str(s).strip() for s in (existing_meta or {}).get("symbols", []) if str(s).strip()]

    is_after_close = (NOW.hour > 15 or (NOW.hour == 15 and NOW.minute >= 30))
    need_refresh = (len(saved_syms) < 50) or (saved_ym != curr_ym and is_after_close and NOW.weekday() < 5)

    if not need_refresh and saved_syms:
        return existing_meta

    try:
        res_qf = safe_get_json("https://openapi.twse.com.tw/v1/fund/MI_QFIIS", timeout=15)
        cap_ranked = []
        if isinstance(res_qf, list) and len(res_qf) > 100:
            for item in res_qf:
                c = str(_extract_by_key_keywords(item, ["Code", "證券代號"])).strip()
                cp = price_map.get(c, 0.0)
                issued = clean_num(_extract_by_key_keywords(item, ["IssuanceShares", "發行股數"]))
                if len(c) == 4 and c.isdigit() and cp > 0 and issued > 0:
                    cap_ranked.append((issued * cp, c))
        if len(cap_ranked) >= 100:
            cap_ranked.sort(key=lambda x: x[0], reverse=True)
            top100 = [c for _, c in cap_ranked[:100]]
            return {
                "month": curr_ym,
                "updated_date": NOW.strftime("%Y-%m-%d"),
                "symbols": top100
            }
    except Exception as e:
        print(f"Top100 ranking fetch error: {e}")

    if saved_syms:
        return {
            "month": saved_ym or curr_ym,
            "updated_date": (existing_meta or {}).get("updated_date", NOW.strftime("%Y-%m-%d")),
            "symbols": saved_syms[:100]
        }

    return {
        "month": curr_ym,
        "updated_date": "seed",
        "symbols": DEFAULT_TOP100_SYMBOLS
    }

def _fetch_finmind_shareholding_rows(stock_id, start_date_str, end_date_str):
    params = {
        "dataset": "TaiwanStockShareholding",
        "data_id": stock_id,
        "start_date": start_date_str,
        "end_date": end_date_str
    }
    j = safe_get_json("https://api.finmindtrade.com/api/v4/data", params=params, timeout=15)
    if isinstance(j, dict) and j.get("msg") == "success" and isinstance(j.get("data"), list):
        return j["data"]
    return []

def _fetch_twse_top100_pe_and_cap(top100_symbols, price_map, px_date_iso, px_date_md, saved_earnings_map=None, fallback_pe=0.0):
    pe = 0.0
    pe_source_tag = "fallback"
    trade_date_iso = px_date_iso
    trade_date_md = px_date_md
    top100_set = set(top100_symbols)
    mkt_cap_map = {}
    earnings_map = dict(saved_earnings_map) if isinstance(saved_earnings_map, dict) else {}

    try:
        res_qf = safe_get_json("https://openapi.twse.com.tw/v1/fund/MI_QFIIS", timeout=15)
        if isinstance(res_qf, list):
            for item in res_qf:
                if not trade_date_iso:
                    raw_d = _extract_by_key_keywords(item, ["Date", "日期"])
                    d_iso, d_md = _parse_roc_or_iso_date(raw_d)
                    if d_iso:
                        trade_date_iso, trade_date_md = d_iso, d_md
                c = str(_extract_by_key_keywords(item, ["Code", "證券代號"])).strip()
                if c not in top100_set:
                    continue
                cp = price_map.get(c, 0.0)
                issued = clean_num(_extract_by_key_keywords(item, ["IssuanceShares", "發行股數"]))
                if c and cp > 0 and issued > 0:
                    mkt_cap_map[c] = issued * cp
    except Exception as e:
        print(f"TWSE MI_QFIIS cap error: {e}")

    bw_pe_map = {}
    try:
        res_bw = safe_get_json("https://openapi.twse.com.tw/v1/exchangeReport/BWIBBU_ALL", timeout=15)
        if isinstance(res_bw, list) and len(res_bw) > 50:
            for item in res_bw:
                raw_d = _extract_by_key_keywords(item, ["Date", "日期"])
                bw_iso, bw_md = _parse_roc_or_iso_date(raw_d)
                if bw_iso and (not trade_date_iso or bw_iso >= trade_date_iso):
                    trade_date_iso, trade_date_md = bw_iso, bw_md
                c = str(_extract_by_key_keywords(item, ["Code", "證券代號"])).strip()
                if c not in top100_set:
                    continue
                r_pe = clean_num(_extract_by_key_keywords(item, ["PEratio", "本益比", "P/E"]))
                if 0.5 < r_pe < 300.0:
                    bw_pe_map[c] = r_pe
                    cap = mkt_cap_map.get(c, 0.0)
                    if cap > 0:
                        earnings_map[c] = cap / r_pe
    except Exception as e:
        print(f"TWSE BWIBBU_ALL error: {e}")

    total_valid_cap = 0.0
    total_earnings_ntd = 0.0
    for c in top100_symbols:
        cap = mkt_cap_map.get(c, 0.0)
        ern = clean_num(earnings_map.get(c, 0.0))
        if cap > 0 and ern > 0:
            total_valid_cap += cap
            total_earnings_ntd += ern

    if total_valid_cap > 0 and total_earnings_ntd > 0:
        calc_pe = total_valid_cap / total_earnings_ntd
        if 8.0 <= calc_pe <= 45.0:
            pe = round(calc_pe, 2)
            pe_source_tag = "cap_weighted_earnings"

    if pe <= 0 and bw_pe_map:
        valid_bw = [v for v in bw_pe_map.values() if 8.0 <= v <= 45.0]
        if valid_bw:
            pe = round(sum(valid_bw) / len(valid_bw), 2)
            pe_source_tag = "bwibbu_avg"

    if pe <= 0 and fallback_pe > 0:
        pe = round(fallback_pe, 2)
        pe_source_tag = "prev_pe"

    cleaned_earnings = {
        k: round(float(v), 2)
        for k, v in earnings_map.items()
        if k in top100_set and clean_num(v) > 0
    }
    return trade_date_iso, trade_date_md, pe, cleaned_earnings, pe_source_tag

def _compute_top100_foreign_pct_map(top100_symbols, price_map, start_date_str, end_date_str):
    by_date_agg = {}
    for sym in top100_symbols:
        cp = price_map.get(sym, 0.0)
        if cp <= 0:
            continue
        rows = _fetch_finmind_shareholding_rows(sym, start_date_str, end_date_str)
        for r in rows:
            d_str = str(r.get("date", "")).strip()
            if not d_str:
                continue
            f_shares = clean_num(r.get("ForeignInvestmentShares", 0))
            ratio_pct = clean_num(r.get("ForeignInvestmentSharesRatio", 0))
            if f_shares <= 0 and ratio_pct <= 0:
                continue
            if f_shares > 0 and ratio_pct > 0:
                est_issued = f_shares / (ratio_pct / 100.0)
            elif f_shares > 0:
                est_issued = f_shares / 0.45
            else:
                continue

            f_mkt = f_shares * cp
            tot_mkt = est_issued * cp
            bucket = by_date_agg.setdefault(d_str, {"f_mkt": 0.0, "tot_mkt": 0.0})
            bucket["f_mkt"] += f_mkt
            bucket["tot_mkt"] += tot_mkt

    result_map = {}
    for d_str, agg in by_date_agg.items():
        if agg["tot_mkt"] > 0 and agg["f_mkt"] > 0:
            fp = (agg["f_mkt"] / agg["tot_mkt"]) * 100.0
            if 30.0 <= fp <= 70.0:
                result_map[d_str] = {
                    "foreign_pct": round(fp, 2),
                    "foreign_trillion": round(agg["f_mkt"] / 1e12, 2)
                }
    return result_map

def _align_series_to_twse(series_list, anchor_date="2026-12-04", twse_anchor_pe=18.24):
    anchor_raw_pe = None
    for d_iso, _, p_val in series_list:
        if d_iso == anchor_date and p_val > 0:
            anchor_raw_pe = float(p_val)
            break
    if anchor_raw_pe is None and series_list:
        anchor_raw_pe = float(series_list[-1][2])

    ratio = (float(twse_anchor_pe) / anchor_raw_pe) if (anchor_raw_pe and anchor_raw_pe > 0) else 1.0
    aligned_map = {}
    for d_iso, md_str, p_val in series_list:
        adj_pe = round(float(p_val) * ratio, 2)
        if 8.0 <= adj_pe <= 45.0:
            aligned_map[d_iso] = {
                "date": d_iso,
                "md": md_str,
                "foreign_pct": 0.0,
                "foreign_trillion": 0.0,
                "pe": adj_pe
            }
    return aligned_map

def get_twse_market_valuation(existing_val):
    existing_val = existing_val or {}
    history_list = existing_val.get("history", [])
    if not isinstance(history_list, list):
        history_list = []

    if not IS_MORNING_BRIEF and history_list and existing_val.get("pe"):
        out = dict(existing_val)
        out["pe_basis_version"] = PE_BASIS_VERSION
        out["market_scope"] = "臺灣證券交易所 (TWSE) 上市市值前 100 名每日滾動計算"
        return out

    price_map, px_date_iso, px_date_md = _get_twse_price_and_date()
    top100_meta = _resolve_top100_symbols(
        existing_val.get("top100_meta") or existing_val.get("top50_meta"),
        price_map
    )
    top100_syms = top100_meta.get("symbols", DEFAULT_TOP100_SYMBOLS)

    need_60d_rebase = (existing_val.get("pe_basis_version") != PE_BASIS_VERSION) or (len(history_list) < 55)
    prev_saved_pe = clean_num((existing_val.get("pe") or {}).get("current", 0))
    t_iso, t_md, twse_pe, top100_earnings_ntd, pe_source_tag = _fetch_twse_top100_pe_and_cap(
        top100_syms,
        price_map,
        px_date_iso,
        px_date_md,
        saved_earnings_map=existing_val.get("top100_earnings_ntd"),
        fallback_pe=prev_saved_pe
    )
    twse_ref_pe = twse_pe if twse_pe > 0 else (prev_saved_pe if prev_saved_pe > 0 else 18.24)

    if need_60d_rebase:
        by_date = _align_series_to_twse(RAW_65D_PE_SERIES, anchor_date="2026-12-04", twse_anchor_pe=twse_ref_pe)
        for item in history_list:
            if item.get("date") and clean_num(item.get("foreign_pct", 0)) > 0:
                d_key = item["date"]
                try:
                    d_obj = datetime.datetime.strptime(d_key, "%Y-%m-%d").date()
                    if d_obj.weekday() >= 5:
                        continue
                except Exception:
                    continue
                if d_key in by_date:
                    by_date[d_key]["foreign_pct"] = round(clean_num(item.get("foreign_pct", 0)), 2)
                    item_trl = clean_num(item.get("foreign_trillion", 0))
                    if item_trl > 0:
                        by_date[d_key]["foreign_trillion"] = round(item_trl, 2)
    else:
        by_date = {}
        for item in history_list:
            if _is_clean_val_rec(item) and item.get("date"):
                d_key = item["date"]
                try:
                    d_obj = datetime.datetime.strptime(d_key, "%Y-%m-%d").date()
                    if d_obj.weekday() >= 5:
                        continue
                except Exception:
                    pass
                by_date[d_key] = {
                    "date": d_key,
                    "md": item.get("md", d_key[5:].replace("-", "/")),
                    "foreign_pct": round(clean_num(item.get("foreign_pct", 0)), 2) if clean_num(item.get("foreign_pct", 0)) > 0 else 0.0,
                    "foreign_trillion": round(clean_num(item.get("foreign_trillion", 0)), 2) if clean_num(item.get("foreign_trillion", 0)) > 0 else 0.0,
                    "pe": round(clean_num(item.get("pe", 0)), 2) if clean_num(item.get("pe", 0)) > 0 else 0.0
                }

    end_str = NOW.strftime("%Y-%m-%d")
    start_str = (NOW - datetime.timedelta(days=100 if need_60d_rebase else 10)).strftime("%Y-%m-%d")

    fp_map = _compute_top100_foreign_pct_map(top100_syms, price_map, start_str, end_str)
    for d_str, fp_info in fp_map.items():
        try:
            d_obj = datetime.datetime.strptime(d_str, "%Y-%m-%d").date()
            if d_obj.weekday() >= 5:
                continue
        except Exception:
            continue
        md_str = d_str[5:].replace("-", "/")
        entry = by_date.get(d_str, {
            "date": d_str,
            "md": md_str,
            "foreign_pct": 0.0,
            "foreign_trillion": 0.0,
            "pe": twse_ref_pe
        })
        entry["foreign_pct"] = fp_info["foreign_pct"]
        entry["foreign_trillion"] = fp_info["foreign_trillion"]
        by_date[d_str] = entry

    if t_iso:
        try:
            t_obj = datetime.datetime.strptime(t_iso, "%Y-%m-%d").date()
            if t_obj.weekday() < 5 and twse_pe > 0:
                prev_day = by_date.get(t_iso, {})
                by_date[t_iso] = {
                    "date": t_iso,
                    "md": t_md or t_iso[5:].replace("-", "/"),
                    "foreign_pct": prev_day.get("foreign_pct", 0.0),
                    "foreign_trillion": prev_day.get("foreign_trillion", 0.0),
                    "pe": twse_pe
                }
        except Exception:
            pass

    sorted_dates = sorted(by_date.keys())[-60:]
    clean_history = [by_date[d] for d in sorted_dates]
    if not clean_history:
        return {}

    latest = clean_history[-1]
    latest_fp_date = max(
        (x.get("date", "") for x in clean_history if is_valid_num(x.get("foreign_pct")) and float(x.get("foreign_pct", 0)) > 0),
        default=""
    )
    print(f"[Valuation Debug] mode={'rebase60d' if need_60d_rebase else 'incremental'}; TWSE Top100 PE date={t_iso or 'none'}, pe={twse_pe} ({pe_source_tag}), earnings_count={len(top100_earnings_ntd)}; Latest Foreign date={latest_fp_date or 'none'}, history_latest={latest.get('date')}")

    def calc_stats(key):
        valid_entries = [
            float(x.get(key, 0))
            for x in clean_history
            if is_valid_num(x.get(key)) and float(x.get(key, 0)) > 0
        ]
        if not valid_entries:
            return {"current": 0.0, "diff": 0.0, "min60": 0.0, "max60": 0.0}
        curr_v = valid_entries[-1]
        prev_v = valid_entries[-2] if len(valid_entries) >= 2 else curr_v
        return {
            "current": round(curr_v, 2),
            "diff": round(curr_v - prev_v, 2),
            "min60": round(min(valid_entries), 2),
            "max60": round(max(valid_entries), 2)
        }

    pe_stats = calc_stats("pe")
    fp_stats = calc_stats("foreign_pct")
    latest_trl = next(
        (float(x.get("foreign_trillion", 0)) for x in reversed(clean_history) if is_valid_num(x.get("foreign_trillion")) and float(x.get("foreign_trillion", 0)) > 0),
        0.0
    )

    return {
        "updated_date": latest.get("md", "12/04"),
        "pe_basis_version": PE_BASIS_VERSION,
        "market_scope": "臺灣證券交易所 (TWSE) 上市市值前 100 名每日滾動計算",
        "top100_meta": top100_meta,
        "top100_earnings_ntd": top100_earnings_ntd,
        "foreign_holding": {
            **fp_stats,
            "trillion_ntd": round(latest_trl, 2)
        },
        "pe": pe_stats,
        "history": clean_history
    }

DEFAULT_CHANNEL_BRIEF = {
    "title": "等待每日 07:00 自動同步最新一集",
    "published_md": "",
    "url": CHANNEL_URL,
    "market_group": "尚未取得最新影片摘要。",
    "news_chips": "將於每日 07:00 更新任務自動擷取最新一集重點。",
    "watch_points": "可點擊上方頻道連結前往 YouTube 查看最新解析。"
}

def _score_channel_entry(entry, target_date_str=""):
    title = (entry.get("title") or "").strip()
    t_lower = title.lower()
    pub_raw = (entry.get("published_raw") or "").strip()
    pub_date = pub_raw[:10]

    date_match = 0
    if target_date_str:
        try:
            dt = datetime.date.fromisoformat(target_date_str)
            m_d_1 = f"{dt.month}/{dt.day}"
            m_d_2 = f"{dt.month:02d}/{dt.day:02d}"
            if (target_date_str in pub_date) or (m_d_1 in title) or (m_d_2 in title):
                date_match = 1
        except ValueError:
            pass

    has_after_hours = 1 if any(kw in title for kw in AFTER_HOURS_EXACT_KEYWORDS) else 0
    kw_hits = sum(1 for kw in CORE_STOCK_KEYWORDS if (kw in title) or (kw.lower() in t_lower))

    return (date_match, has_after_hours, kw_hits, pub_raw)

def _fetch_latest_channel_video():
    target_date_str = _get_target_afterhours_date_str()
    try:
        res = requests.get(CHANNEL_RSS_URL, headers=HEADERS, timeout=12)
        if res.status_code == 200 and res.text.strip():
            root = ET.fromstring(res.text)
            ns = {
                "atom": "http://www.w3.org/2005/Atom",
                "yt": "http://www.youtube.com/xml/schemas/2015",
                "media": "http://search.yahoo.com/mrss/"
            }
            entries = root.findall("atom:entry", ns)
            parsed_entries = []
            for ent in entries:
                vid_el = ent.find("yt:videoId", ns)
                title_el = ent.find("atom:title", ns)
                pub_el = ent.find("atom:published", ns)
                desc_el = ent.find("media:group/media:description", ns)
                if vid_el is not None and vid_el.text:
                    vid = vid_el.text.strip()
                    title = title_el.text.strip() if (title_el is not None and title_el.text) else "小綾談世界財經"
                    pub_raw = pub_el.text.strip() if (pub_el is not None and pub_el.text) else ""
                    pub_md = ""
                    if len(pub_raw) >= 10:
                        pub_md = f"{pub_raw[5:7]}/{pub_raw[8:10]}"
                    desc = desc_el.text.strip() if (desc_el is not None and desc_el.text) else ""
                    parsed_entries.append({
                        "video_id": vid,
                        "title": title,
                        "published_raw": pub_raw,
                        "published_md": pub_md,
                        "url": f"https://www.youtube.com/watch?v={vid}",
                        "description": desc
                    })

            if parsed_entries:
                scored = []
                for item in parsed_entries:
                    sc = _score_channel_entry(item, target_date_str=target_date_str)
                    scored.append((sc, item))
                    print(
                        f"[Channel Candidate] id={item['video_id']} | date={item['published_md']} "
                        f"| score={sc[:3]} | title={item['title']}"
                    )

                matched = [pair for pair in scored if (pair[0][1] > 0) or (pair[0][2] > 0)]
                if matched:
                    matched.sort(key=lambda pair: pair[0], reverse=True)
                    chosen = matched[0][1]
                    print(f"[Channel Selected] {chosen['video_id']} | {chosen['published_md']} | {chosen['title']}")
                    return chosen

                fallback = parsed_entries[0]
                print(f"[Channel Fallback Latest] {fallback['video_id']} | {fallback['published_md']} | {fallback['title']}")
                return fallback
    except Exception as e:
        print(f"RSS fetch error: {e}")

    try:
        res_html = requests.get(f"{CHANNEL_URL}/videos", headers=HEADERS, timeout=12)
        if res_html.status_code == 200:
            matches = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})".*?"title":\{"runs":\[\{"text":"([^"]+)"\}\]', res_html.text)
            if matches:
                vid, t = matches[0]
                print(f"[Channel Debug] HTML latest video: {vid} | {t}")
                return {
                    "video_id": vid,
                    "title": t,
                    "published_raw": NOW.strftime("%Y-%m-%d"),
                    "published_md": NOW.strftime("%m/%d"),
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "description": ""
                }
    except Exception as e:
        print(f"Channel HTML fallback error: {e}")

    return None

def _fetch_video_transcript_text(video_id):
    if not video_id or YouTubeTranscriptApi is None:
        return ""
    try:
        if hasattr(YouTubeTranscriptApi, "get_transcript"):
            t_list = YouTubeTranscriptApi.get_transcript(video_id, languages=["zh-TW", "zh-Hant", "zh", "en"])
            return " ".join([x.get("text", "").strip() for x in t_list if x.get("text")])[:9000]
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id, languages=["zh-TW", "zh-Hant", "zh", "en"])
        snippets = getattr(fetched, "snippets", None) or list(fetched)
        parts = []
        for s in snippets:
            txt = getattr(s, "text", None) if not isinstance(s, dict) else s.get("text")
            if txt:
                parts.append(str(txt).strip())
        return " ".join(parts)[:9000]
    except Exception as e:
        print(f"Transcript fetch error ({video_id}): {e}")
        return ""

def _build_metadata_fallback_fields(latest_vid, existing_brief, vid_changed):
    title = latest_vid.get("title", "小綾談世界財經")
    desc_text = (latest_vid.get("description") or "").strip()
    cleaned_lines = [
        line.strip()
        for line in desc_text.splitlines()
        if line.strip() and not line.strip().startswith("http") and not line.strip().startswith("#")
    ]
    summary_excerpt = " ".join(cleaned_lines[:5])[:220] if cleaned_lines else ""

    market_group = summary_excerpt if summary_excerpt else f"最新解盤主題：{title}"
    news_chips = (
        f"影片：{title}（雲端暫無法直接取得完整逐字稿，已依說明欄與標題整理重點，詳情可點擊連結觀看）。"
        if not vid_changed or summary_excerpt
        else "影片最新上架，已依據標題與說明欄提供初步重點，完整逐字稿可點擊上方連結查看。"
    )
    watch_points = existing_brief.get("watch_points") if (not vid_changed and existing_brief.get("watch_points")) else "可點擊上方影片連結前往 YouTube 查看最新盤後與籌碼解析。"

    return {
        "video_id": latest_vid["video_id"],
        "title": title,
        "published_md": latest_vid.get("published_md", ""),
        "url": latest_vid["url"],
        "market_group": market_group,
        "news_chips": news_chips,
        "watch_points": watch_points
    }

def generate_channel_brief(existing_brief):
    existing_brief = existing_brief if isinstance(existing_brief, dict) and existing_brief.get("market_group") else DEFAULT_CHANNEL_BRIEF

    if not IS_MORNING_BRIEF:
        return existing_brief

    is_fallback_content = (
        "將於每日 07:00 更新任務自動擷取" in str(existing_brief.get("news_chips", ""))
        or "尚未取得最新影片摘要" in str(existing_brief.get("market_group", ""))
        or "影片尚無字幕或說明文字" in str(existing_brief.get("market_group", ""))
    )

    latest_vid = _fetch_latest_channel_video()
    if not latest_vid:
        return existing_brief

    vid_changed = existing_brief.get("video_id") != latest_vid["video_id"]
    if not vid_changed and not is_fallback_content:
        return existing_brief

    transcript = _fetch_video_transcript_text(latest_vid["video_id"])
    desc_text = (latest_vid.get("description") or "").strip()
    cleaned_desc = re.sub(r"https?://\S+", "", desc_text).strip()

    if len(transcript) > 100:
        source_text = transcript
    else:
        parts = [f"影片標題：{latest_vid['title']}"]
        if cleaned_desc:
            parts.append(f"影片說明與章節：\n{cleaned_desc[:2500]}")
        source_text = "\n\n".join(parts)

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or not source_text:
        return _build_metadata_fallback_fields(latest_vid, existing_brief, vid_changed)

    prompt = f"""
    你是專業的財經摘要助手。請根據以下「小綾談世界財經」盤後解盤影片標題與內容素材（若無逐字稿，請以影片標題與說明欄章節為準，勿捏造未提及的數字），整理成繁體中文 3 點重點摘錄：
    影片標題：{latest_vid['title']}
    內容素材：
    {source_text}

    請嚴格回傳純 JSON 格式（不要包含 markdown 標記），包含 3 個欄位（每欄 1～2 句、精簡客觀、完整句子不截斷）：
1. "market_group": 盤面與族群重點（大盤/櫃買走勢、強弱族群或受壓供應鏈）
2. "news_chips": 消息與籌碼重點（關鍵消息面解讀、法人/融資動向或市場預期心理）
3. "watch_points": 後續觀察點（接下來交易日或本週重要時程與觀察指標）
    """

    client = genai.Client(api_key=api_key)
    for m_name in ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"]:
        for attempt in range(2):
            try:
                resp = client.models.generate_content(model=m_name, contents=prompt)
                raw_txt = resp.text.strip().removeprefix("```json").removesuffix("```").strip()
                parsed = json.loads(raw_txt)
                if parsed.get("market_group") and parsed.get("news_chips") and parsed.get("watch_points"):
                    return {
                        "video_id": latest_vid["video_id"],
                        "title": latest_vid["title"],
                        "published_md": latest_vid.get("published_md", ""),
                        "url": latest_vid["url"],
                        "market_group": str(parsed["market_group"]).strip(),
                        "news_chips": str(parsed["news_chips"]).strip(),
                        "watch_points": str(parsed["watch_points"]).strip()
                    }
            except Exception as e:
                print(f"Channel brief model {m_name} (try {attempt + 1}) failed: {e}")

    return _build_metadata_fallback_fields(latest_vid, existing_brief, vid_changed)

def _get_us_quad_witching_dates(start_date, end_date):
    us_holidays = {
        datetime.date(2026, 6, 19),
        datetime.date(2027, 6, 18),
        datetime.date(2028, 6, 19),
    }
    quad_dates = set()
    years = set(range(start_date.year - 1, end_date.year + 2))
    for y in years:
        for m in (3, 6, 9, 12):
            third_fri = _get_third_friday(y, m)
            d_eff = third_fri
            while d_eff in us_holidays or d_eff.weekday() >= 5:
                d_eff -= datetime.timedelta(days=1)
            if start_date <= d_eff <= end_date:
                quad_dates.add(d_eff)
    return quad_dates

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

def build_dynamic_calendar_and_48h(existing_weeks=None, existing_48h=None):
    if not IS_MORNING_BRIEF and existing_weeks:
        return existing_weeks, (existing_48h or [])

    today = NOW.date()
    wd = today.weekday()
    diff_to_mon = 1 if wd == 6 else -wd
    w1_mon = today + datetime.timedelta(days=diff_to_mon)
    w2_mon = w1_mon + datetime.timedelta(days=7)
    w2_fri = w2_mon + datetime.timedelta(days=4)

    corp_earnings_map = fetch_upcoming_corporate_earnings(w1_mon, w2_fri)
    quad_witching_dates = _get_us_quad_witching_dates(w1_mon, w2_fri)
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

        if d in quad_witching_dates:
            evs.append({
                "time": "尾盤",
                "type": "MACRO",
                "title": "🔥 美股四巫日結算（注意美股尾盤震盪）",
                "hot": True
            })

        if d.month in (2, 5, 8, 11) and d == _get_last_trading_day(d.year, d.month):
            adj_type = "半年度調整" if d.month in (5, 11) else "季度調整"
            evs.append({
                "time": "13:30",
                "type": "MACRO",
                "title": f"🔥 MSCI 台灣指數{adj_type}盤後生效（尾盤 13:25 爆量撮合）",
                "hot": True
            })

        if d.month in (3, 6, 9, 12):
            ftse_announce = _get_first_friday(d.year, d.month)
            ftse_eff = _get_third_friday(d.year, d.month)
            ftse_desc = "0050/006208、0051、0052、0056" if d.month in (6, 12) else "0050/006208、0051、0052"
            if d == ftse_announce:
                evs.append({
                    "time": "17:00",
                    "type": "MACRO",
                    "title": f"🔄 富時指數定期審核公告日（{ftse_desc} 進出名單公布）",
                    "hot": False
                })
            if d == ftse_eff:
                evs.append({
                    "time": "13:30",
                    "type": "MACRO",
                    "title": f"🔥 富時指數定期審核盤後生效（{ftse_desc} 換股生效）",
                    "hot": True
                })

        if d.day == 10:
            evs.append({
                "time": "17:00",
                "type": "EARNINGS",
                "title": "🇹🇼 台股上月合併營收公布截止日（追蹤台積電/鴻海/聯發科/台達電/台光電）",
                "hot": False
            })
        elif d.day in (7, 8, 9) and d.weekday() == 0:
            evs.append({
                "time": "14:00",
                "type": "EARNINGS",
                "title": "🇹🇼 台股月營收密集公布期（留意台積電/鴻海/聯發科/台達電/台光電）",
                "hot": False
            })

        if d.month in (2, 5, 8, 11) and 10 <= d.day <= 12 and d.weekday() < 5:
            evs.append({
                "time": "14:30",
                "type": "EARNINGS",
                "title": "🔥 台積電 (2330) 季度董事會預警（留意季度配息與資本支出 CapEx 決議）",
                "hot": True
            })

        if d.month == 4 and 20 <= d.day <= 24 and d.weekday() < 5:
            evs.append({
                "time": "10:00",
                "type": "MACRO",
                "title": "台積電技術論壇檔期預警（留意官方確切日程與先進製程／封裝藍圖）",
                "hot": False
            })
        if d.month == 5 and 25 <= d.day <= 29 and d.weekday() < 5:
            evs.append({
                "time": "10:00",
                "type": "MACRO",
                "title": "COMPUTEX 台北國際電腦展前夕預警（留意 AI 伺服器、PC 與供應鏈發表會）",
                "hot": False
            })
        if d.month == 10 and 5 <= d.day <= 9 and d.weekday() < 5:
            evs.append({
                "time": "10:00",
                "type": "MACRO",
                "title": "鴻海科技日 HHTD 檔期預警（留意官方確切日程與 AI／電動車／機器人合作案）",
                "hot": False
            })

        if d.weekday() == 2 and (15 <= d.day <= 21):
            evs.append({
                "time": "13:30",
                "type": "MACRO",
                "title": "🔥 台指期與月選擇權結算日（留意尾盤波動）",
                "hot": True
            })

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

def _strip_html(raw_html):
    if not raw_html:
        return ""
    txt = BeautifulSoup(raw_html, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", txt).strip()[:280]

def _extract_readable_body_and_tables(html, max_chars=3500):
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "header", "footer", "nav", "aside"]):
        tag.decompose()

    article = soup.find("article") or soup.find("main") or soup
    chunks = []
    for el in article.find_all(["h1", "h2", "h3", "p", "li", "tr"]):
        if el.name == "tr":
            cells = [re.sub(r"\s+", " ", c.get_text(" ", strip=True)).strip() for c in el.find_all(["th", "td"])]
            cells = [c for c in cells if c]
            if len(cells) >= 2:
                chunks.append(" | ".join(cells))
        else:
            txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True)).strip()
            if len(txt) >= 8:
                chunks.append(txt)

    deduped = []
    seen = set()
    for ch in chunks:
        if ch not in seen:
            seen.add(ch)
            deduped.append(ch)
    return "\n".join(deduped)[:max_chars]

def _fetch_tip_official_news_items(max_items=4):
    """直接抓取臺灣指數公司官方最新消息頁中的定期審核公告與內文表格"""
    base_url = "https://www.taiwanindex.com.tw"
    list_url = f"{base_url}/news"
    items = []
    try:
        res = requests.get(list_url, headers=HEADERS, timeout=12)
        if res.status_code != 200 or not res.text:
            print(f"[ETF Debug] TIP news status={res.status_code}")
            return items

        soup = BeautifulSoup(res.text, "html.parser")
        candidates = []
        seen_href = set()
        for a in soup.find_all("a", href=True):
            title = re.sub(r"\s+", " ", a.get_text(" ", strip=True)).strip()
            href = a["href"].strip()
            if not title or len(title) < 6:
                continue
            if any(kw in title for kw in ["定期審核", "臺灣50", "臺灣中型", "資訊科技", "臺灣高股息", "富時", "成分股"]):
                full_url = urllib.parse.urljoin(base_url, href)
                if full_url not in seen_href:
                    seen_href.add(full_url)
                    candidates.append((title, full_url))

        for title, full_url in candidates[:max_items]:
            body = ""
            try:
                r_detail = requests.get(full_url, headers=HEADERS, timeout=12)
                if r_detail.status_code == 200 and r_detail.text:
                    body = _extract_readable_body_and_tables(r_detail.text, max_chars=4500)
            except Exception as de:
                print(f"[ETF Debug] TIP detail error ({full_url[:50]}): {de}")
            items.append({
                "title": f"[臺灣指數公司] {title}",
                "pub": "官方公告",
                "link": full_url,
                "desc": title,
                "body": body
            })
    except Exception as e:
        print(f"[ETF Debug] TIP official news error: {e}")

    print(f"[ETF Debug] TIP official items={len(items)}, body_lens={[len(x['body']) for x in items]}")
    return items

def _fetch_article_text_from_url(url, timeout=8, max_chars=3000):
    if not url:
        return ""
    try:
        target_url = url
        if "news.google.com" in url and new_decoderv1 is not None:
            try:
                decoded = new_decoderv1(url, interval=0.5)
                if isinstance(decoded, dict) and decoded.get("status") and decoded.get("decoded_url"):
                    target_url = decoded["decoded_url"]
            except Exception as dec_e:
                print(f"[ETF Debug] gnews decode failed: {dec_e}")

        sess = requests.Session()
        res = sess.get(target_url, headers=HEADERS, timeout=timeout, allow_redirects=True)
        if res.status_code != 200 or not res.text:
            return ""

        final_url = res.url or target_url
        html = res.text

        if "news.google.com" in final_url:
            soup_g = BeautifulSoup(html, "html.parser")
            target_href = ""
            for meta in soup_g.find_all("meta"):
                if str(meta.get("http-equiv", "")).lower() == "refresh":
                    m_u = re.search(r"url=(.+)", str(meta.get("content", "")), re.IGNORECASE)
                    if m_u:
                        target_href = m_u.group(1).strip().strip("'\"")
                        break
            if not target_href:
                return ""
            res2 = sess.get(target_href, headers=HEADERS, timeout=timeout, allow_redirects=True)
            if res2.status_code != 200 or not res2.text:
                return ""
            html = res2.text

        return _extract_readable_body_and_tables(html, max_chars=max_chars)
    except Exception as e:
        print(f"[ETF Debug] article fetch skipped ({url[:45]}): {e}")
        return ""

def _score_rss_item_for_article_fetch(item, target_info):
    title = item.get("title", "")
    score = 0
    if "[臺灣指數公司]" in title:
        score += 10
    if target_info["id"] in title:
        score += 5
    for kw in ["納入", "刪除", "剔除", "換股", "成分股", "調整", "公告", "生效"]:
        if kw in title:
            score += 2
    if any(m in title for m in ["TVBS", "經濟日報", "工商時報", "鉅亨", "中央社", "自由", "聯合", "Yahoo", "ETtoday", "MoneyDJ"]):
        score += 1
    return score

def _fetch_google_news_rss(query, max_items=15, debug_label=""):
    encoded_q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded_q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    items = []
    raw_count = 0
    try:
        res = requests.get(url, headers=HEADERS, timeout=12)
        if res.status_code == 200 and res.text.strip():
            root = ET.fromstring(res.text)
            all_nodes = root.findall(".//item")[:max_items]
            raw_count = len(all_nodes)
            for item in all_nodes:
                title = (item.findtext("title") or "").strip()
                pub = (item.findtext("pubDate") or "").strip()
                link = (item.findtext("link") or "").strip()
                desc = _strip_html(item.findtext("description") or "")
                if any(bad in title for bad in SPECULATIVE_KEYWORDS):
                    continue
                if title:
                    items.append({
                        "title": title,
                        "pub": pub[:16],
                        "link": link,
                        "desc": desc,
                        "body": ""
                    })
        else:
            print(f"[ETF Debug] RSS status={res.status_code} ({debug_label or query})")
    except Exception as e:
        print(f"Google News RSS error ({query}): {e}")
    print(f"[ETF Debug] RSS {debug_label or query[:20]}: raw={raw_count}, kept={len(items)}")
    return items

def _dedupe_rss_items(item_lists, limit=15):
    seen = set()
    out = []
    for lst in item_lists:
        for it in lst:
            key = it["title"].strip()
            if key not in seen:
                seen.add(key)
                out.append(it)
            if len(out) >= limit:
                return out
    return out

def _enrich_top_articles_with_body(rss_items, target_info, top_n=2):
    ranked = sorted(
        range(len(rss_items)),
        key=lambda i: _score_rss_item_for_article_fetch(rss_items[i], target_info),
        reverse=True
    )
    fetched_lens = []
    for i in ranked[:top_n]:
        if rss_items[i].get("body"):
            fetched_lens.append(len(rss_items[i]["body"]))
            continue
        body_txt = _fetch_article_text_from_url(rss_items[i].get("link", ""), timeout=8, max_chars=3000)
        if body_txt:
            rss_items[i]["body"] = body_txt
        fetched_lens.append(len(body_txt))
    print(f"[ETF Debug] {target_info['id']} article body_lens={fetched_lens}")

def _extract_confirmed_etf_changes_with_ai(target_info, year, month, rss_items):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or not rss_items:
        print(f"[ETF Debug] {target_info['id']}: skip AI (api_key={bool(api_key)}, items={len(rss_items)})")
        return None

    client = genai.Client(api_key=api_key)
    numbered_lines = []
    for idx, it in enumerate(rss_items):
        parts = [f"[{idx}] 標題：{it['title']} ({it['pub']})"]
        if it.get("desc") and it["desc"] != it["title"]:
            parts.append(f"摘要：{it['desc']}")
        if it.get("body"):
            parts.append(f"內文與表格摘錄：\n{it['body']}")
        numbered_lines.append("｜".join(parts[:2]) + (f"\n{parts[2]}" if len(parts) > 2 else ""))
    news_text = "\n\n".join(numbered_lines)

    prompt = f"""
    你是一位極度嚴謹的台股資料驗證助理。
    請判斷以下資料（含官方公告與新聞）是否**明確且官方已正式公告**了「{year}年{month}月 {target_info['code']}（{target_info['index_name']}）」的成分股**正式納入／正式刪除**名單。

    【嚴格規則 — 寧缺勿濫】
    1. 必須是**明確對應「{target_info['code']}」或「{target_info['index_name']}」**的區段或公告才能採用；絕不可把別檔指數（如 0050）的調整名單錯套到 {target_info['code']}。
    2. 即使文章同時提到「候補名單／備取股」，只要是在報導**已經正式公布的換股結果**，就請**直接忽略候補股**，只擷取確定正式「納入」與確定正式「刪除／剔除」的股票。
    3. 若文章只是事前「預測、預估、點名、有望、潛在、猜測」尚未正式公布的結果，或只談權值股權重升降而沒有確定增刪名單，必須回傳 "confirmed": false。
    4. 絕不可憑記憶編造或猜測未明確寫在資料中的股票名稱。
    5. 若 confirmed 為 true，請盡量寫出完整「股票名稱(代號)」，並回傳參考來源的編號 "source_index"。

    資料列表：
    {news_text}

    請嚴格回傳純 JSON（不要包含 markdown 標記）：
    {{
      "confirmed": true 或 false,
      "source_index": 0,
      "added": ["股票名稱(代號)", ...],
      "removed": ["股票名稱(代號)", ...]
    }}
    """
    for m_name in ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"]:
        try:
            resp = client.models.generate_content(model=m_name, contents=prompt)
            raw_txt = resp.text.strip().removeprefix("```json").removesuffix("```").strip()
            parsed = json.loads(raw_txt)
            if isinstance(parsed, dict) and parsed.get("confirmed") is True:
                added = [str(x).strip() for x in parsed.get("added", []) if str(x).strip()]
                removed = [str(x).strip() for x in parsed.get("removed", []) if str(x).strip()]
                src_idx = parsed.get("source_index", -1)
                if not isinstance(src_idx, int) or src_idx < 0 or src_idx >= len(rss_items):
                    src_idx = -1
                if (added or removed) and src_idx >= 0:
                    src_item = rss_items[src_idx]
                    return {
                        "added": added,
                        "removed": removed,
                        "source_title": src_item["title"],
                        "source_url": src_item["link"]
                    }
            print(f"[ETF Debug] {target_info['id']} ({m_name}): confirmed=False")
            return None
        except Exception as e:
            print(f"ETF AI extract ({target_info['id']} / {m_name}) error: {e}")
    return None

def _stock_match_key(stock_str):
    s = str(stock_str or "").strip()
    m_code = re.search(r"\d{4}", s)
    if m_code:
        return m_code.group(0)
    return re.sub(r"[\s（）()]", "", s).replace("電子", "").replace("工業", "").replace("投控", "")

def _annotate_cross_index_transfers(items):
    """比對同一期的 0050 與 0051 進出名單，自動標註轉入／升格"""
    by_id = {it.get("id"): it for it in items if isinstance(it, dict)}
    it_50 = by_id.get("0050")
    it_51 = by_id.get("0051")
    if not (it_50 and it_51 and it_50.get("confirmed") and it_51.get("confirmed")):
        return

    keys_50_add = {_stock_match_key(x) for x in it_50.get("added", [])}
    keys_50_rem = {_stock_match_key(x) for x in it_50.get("removed", [])}
    keys_51_add = {_stock_match_key(x) for x in it_51.get("added", [])}
    keys_51_rem = {_stock_match_key(x) for x in it_51.get("removed", [])}

    def tag_list(lst, match_keys, suffix):
        out = []
        for s in lst:
            if suffix not in s and _stock_match_key(s) in match_keys:
                out.append(f"{s}（{suffix}）")
            else:
                out.append(s)
        return out

    it_50["removed"] = tag_list(it_50.get("removed", []), keys_51_add, "轉入 0051")
    it_51["added"] = tag_list(it_51.get("added", []), keys_50_rem, "自 0050 轉入")
    it_51["removed"] = tag_list(it_51.get("removed", []), keys_50_add, "升格 0050")
    it_50["added"] = tag_list(it_50.get("added", []), keys_51_rem, "自 0051 升格")

def _get_target_schedule_and_status(target_info, year, month, today):
    tid = target_info["id"]
    if tid == "MSCI":
        eff_dt = _get_last_trading_day(year, month)
        ann_dt = eff_dt - datetime.timedelta(days=16)
        schedule_str = f"預計月中公告 → 生效 {eff_dt.strftime('%m/%d')} 13:30"
        if today > eff_dt:
            status_code, status_label = "effective", "✅ 已生效"
        elif today == eff_dt:
            status_code, status_label = "transition", "🔥 今日尾盤生效"
        elif today >= ann_dt:
            status_code, status_label = "announced", "📢 公告後觀察中"
        else:
            status_code, status_label = "pending", "⏳ 待官方公告"
        return schedule_str, status_code, status_label

    if target_info["category"] == "FTSE":
        ann_dt = _get_first_friday(year, month)
        eff_dt = _get_third_friday(year, month)
        if tid == "0056":
            trans_start, trans_end = _get_next_n_trading_days_range(eff_dt, n=5)
            schedule_str = f"公告 {ann_dt.strftime('%m/%d')} → 生效 {eff_dt.strftime('%m/%d')} 13:30 → 過渡期 {trans_start.strftime('%m/%d')}~{trans_end.strftime('%m/%d')}"
            if today > trans_end:
                status_code, status_label = "effective", "✅ 已生效"
            elif eff_dt <= today <= trans_end:
                status_code, status_label = "transition", "🔥 過渡期調整中"
            elif today >= ann_dt:
                status_code, status_label = "announced", "📢 已公告待生效"
            else:
                status_code, status_label = "pending", "⏳ 待官方公告"
            return schedule_str, status_code, status_label

        schedule_str = f"公告 {ann_dt.strftime('%m/%d')} → 生效 {eff_dt.strftime('%m/%d')} 13:30"
        if today > eff_dt:
            status_code, status_label = "effective", "✅ 已生效"
        elif today == eff_dt:
            status_code, status_label = "transition", "🔥 今日尾盤生效"
        elif today >= ann_dt:
            status_code, status_label = "announced", "📢 已公告待生效"
        else:
            status_code, status_label = "pending", "⏳ 待官方公告"
        return schedule_str, status_code, status_label

    schedule_str = f"預計 {month} 月中下旬公告 → 生效日依投信公告"
    if (year, month) < (today.year, today.month):
        status_code, status_label = "effective", "✅ 已生效"
    elif (year, month) == (today.year, today.month) and today.day >= 15:
        status_code, status_label = "transition", "🔥 換股確認期"
    else:
        status_code, status_label = "pending", "⏳ 待官方公告"
    return schedule_str, status_code, status_label

def _find_next_rebalance_hint(after_year, after_month):
    y, m = after_year, after_month
    for _ in range(1, 13):
        m += 1
        if m > 12:
            m = 1
            y += 1
        matched = [t["code"] for t in ETF_TRACKED_TARGETS if m in t["months"]]
        if matched:
            return {
                "ym_label": f"{y} 年 {m} 月",
                "targets_str": "、".join(matched)
            }
    return {"ym_label": "下一季", "targets_str": "依官方公告"}

def build_etf_rebalance_data(existing_etf=None):
    existing_etf = existing_etf if isinstance(existing_etf, dict) else {}
    cache_ver_ok = existing_etf.get("cache_version") == ETF_CACHE_VERSION

    if not IS_MORNING_BRIEF and cache_ver_ok and existing_etf.get("m1") and existing_etf.get("m2"):
        return existing_etf

    today = NOW.date()
    m1_y, m1_m = today.year, today.month
    m2_y, m2_m = (m1_y + 1, 1) if m1_m == 12 else (m1_y, m1_m + 1)

    confirmed_cache = existing_etf.get("confirmed_cache", {}) if cache_ver_ok else {}
    if not isinstance(confirmed_cache, dict):
        confirmed_cache = {}

    tip_official_items = []
    ftse_batch_items = []
    if (IS_MORNING_BRIEF or not cache_ver_ok) and m1_m in (3, 6, 9, 12):
        tip_official_items = _fetch_tip_official_news_items(max_items=4)
        ftse_batch_items = _fetch_google_news_rss(f"{m1_m}月 {FTSE_BATCH_QUERY}", max_items=15, debug_label="FTSE_BATCH")

    def build_month_block(year, month):
        ym_key = f"{year:04d}-{month:02d}"
        month_targets = [t for t in ETF_TRACKED_TARGETS if month in t["months"]]
        items = []
        for t in month_targets:
            cache_key = f"{ym_key}_{t['id']}"
            schedule_str, status_code, status_label = _get_target_schedule_and_status(t, year, month, today)

            cached_entry = confirmed_cache.get(cache_key)
            if isinstance(cached_entry, dict) and cached_entry.get("confirmed") is True:
                added = list(cached_entry.get("added", []))
                removed = list(cached_entry.get("removed", []))
                source_title = cached_entry.get("source_title", "")
                source_url = cached_entry.get("source_url", "")
                confirmed = True
                print(f"[ETF Debug] {t['id']}: hit cache")
            else:
                added, removed, source_title, source_url, confirmed = [], [], "", "", False
                if (year, month) == (m1_y, m1_m) and (IS_MORNING_BRIEF or not cache_ver_ok):
                    single_items = _fetch_google_news_rss(f"{month}月 {t['query']}", max_items=12, debug_label=t["id"])
                    merged_items = _dedupe_rss_items(
                        [
                            tip_official_items if t["category"] == "FTSE" else [],
                            single_items,
                            ftse_batch_items if t["category"] == "FTSE" else []
                        ],
                        limit=16
                    )
                    _enrich_top_articles_with_body(merged_items, t, top_n=2)
                    extracted = _extract_confirmed_etf_changes_with_ai(t, year, month, merged_items)
                    if extracted:
                        added = extracted["added"]
                        removed = extracted["removed"]
                        source_title = extracted.get("source_title", "")
                        source_url = extracted.get("source_url", "")
                        confirmed = True
                        confirmed_cache[cache_key] = {
                            "confirmed": True,
                            "added": added,
                            "removed": removed,
                            "source_title": source_title,
                            "source_url": source_url,
                            "locked_at": NOW.strftime("%Y/%m/%d")
                        }
                        print(f"[ETF Confirmed] {t['id']} -> +{added} / -{removed} ({source_title[:30]})")

            items.append({
                "id": t["id"],
                "code": t["code"],
                "index_name": t["index_name"],
                "category": t["category"],
                "schedule": schedule_str,
                "status_code": status_code,
                "status_label": status_label,
                "confirmed": confirmed,
                "added": added,
                "removed": removed,
                "source_title": source_title,
                "source_url": source_url,
                "official_url": t["official_url"],
                "official_label": t["official_label"],
                "note": t["note"]
            })

        _annotate_cross_index_transfers(items)

        return {
            "ym": f"{year:04d}/{month:02d}",
            "title": f"{year} 年 {month} 月",
            "is_current": (year, month) == (m1_y, m1_m),
            "items": items,
            "next_hint": _find_next_rebalance_hint(year, month) if not items else None
        }

    return {
        "cache_version": ETF_CACHE_VERSION,
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "m1": build_month_block(m1_y, m1_m),
        "m2": build_month_block(m2_y, m2_m),
        "confirmed_cache": confirmed_cache
    }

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

def generate_ai_brief(market_data, tw_chips, upcoming_48h, existing_brief=None):
    if not IS_MORNING_BRIEF and isinstance(existing_brief, dict) and existing_brief.get("one_liner") and existing_brief.get("points"):
        return existing_brief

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
        "gemini-3.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite"
    ]
    for m_name in candidate_models:
        try:
            response = client.models.generate_content(model=m_name, contents=prompt)
            text = response.text.strip().removeprefix("```json").removesuffix("```").strip()
            parsed = json.loads(text)
            if parsed.get("one_liner") and isinstance(parsed.get("points"), list) and len(parsed["points"]) >= 3:
                return parsed
        except Exception as e:
            print(f"模型 {m_name} 呼叫失敗: {e}")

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
    calendar_weeks, upcoming_48h = build_dynamic_calendar_and_48h(
        existing_weeks=existing_data.get("calendar_weeks"),
        existing_48h=existing_data.get("upcoming_48h")
    )
    etf_rebalance = build_etf_rebalance_data(existing_data.get("etf_rebalance", {}))
    ai_brief = generate_ai_brief(us_market, tw_chips, upcoming_48h, existing_brief=existing_data.get("ai_brief"))
    channel_brief = generate_channel_brief(existing_data.get("channel_brief", {}))

    output = sanitize_json_obj({
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "version_label": "盤前早報版" if IS_MORNING_BRIEF else "盤後籌碼更新版",
        "us_market": us_market,
        "tw_chips": tw_chips,
        "market_valuation": market_valuation,
        "ai_brief": ai_brief,
        "channel_brief": channel_brief,
        "upcoming_48h": upcoming_48h,
        "calendar_weeks": calendar_weeks,
        "etf_rebalance": etf_rebalance
    })

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, allow_nan=False)
    print("data.json 更新成功！")

if __name__ == "__main__":
    main()
