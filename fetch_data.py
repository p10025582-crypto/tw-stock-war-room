import os
import re
import time
import csv
import io
import math
import json
import hashlib
import logging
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
    from pypdf import PdfReader
except ImportError:
    PdfReader = None

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger(__name__)

TW_TZ = datetime.timezone(datetime.timedelta(hours=8))
NOW = datetime.datetime.now(TW_TZ)
IS_MORNING_BRIEF = NOW.hour < 12

CHANNEL_ID = "UC0SDKT4nH1JRYfPsAJV02yQ"
CHANNEL_URL = f"https://www.youtube.com/channel/{CHANNEL_ID}"
CHANNEL_RSS_URL = f"https://www.youtube.com/feeds/videos.xml?channel_id={CHANNEL_ID}"

AFTER_HOURS_EXACT_KEYWORDS = ["盤後"]
CORE_STOCK_KEYWORDS = [
    "台股", "加權", "大盤", "外資", "法人", "收盤",
    "反彈", "止穩", "長下影線", "夜盤", "台指期", "權值", "記憶體", "ASIC",
    "月線", "台積電", "三大法人", "融資", "台幣", "成交量", "上櫃", "淨空單"
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/html, application/xml, */*",
    "Accept-Language": "zh-TW,zh;q=0.9"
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


try:
    from opencc import OpenCC
    _S2TWP = OpenCC("s2twp")
except Exception:
    _S2TWP = None

def _to_traditional(obj):
    """AI 生成文字簡轉繁（台灣用語），避免簡體字混入。"""
    if _S2TWP is None:
        return obj
    if isinstance(obj, str):
        return _S2TWP.convert(obj)
    if isinstance(obj, list):
        return [_to_traditional(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _to_traditional(v) for k, v in obj.items()}
    return obj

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
    "2027-06-10": [{"time": "02:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議 & 點陣圖（02:30 記者會）", "hot": True}],
    "2027-06-11": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策會議結果", "hot": True}],
    "2027-06-17": [{"time": "16:30", "type": "MACRO", "title": "🇹🇼 台灣央行第二季理監事會利率決議 & 記者會", "hot": True}],
    "2027-07-22": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策 & 經濟展望報告", "hot": True}],
    "2027-07-29": [{"time": "02:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議（02:30 記者會）", "hot": True}],
    "2027-09-16": [{"time": "02:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議 & 點陣圖（02:30 記者會）", "hot": True}],
    "2027-09-22": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策會議結果", "hot": True}],
    "2027-09-23": [{"time": "16:30", "type": "MACRO", "title": "🇹🇼 台灣央行第三季理監事會利率決議 & 記者會", "hot": True}],
    "2027-10-29": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策 & 經濟展望報告", "hot": True}],
    "2027-11-18": [{"time": "03:00", "type": "MACRO", "title": "🔥 美國聯準會 FOMC 利率決議 & 點陣圖（03:30 記者會）", "hot": True}],
    "2027-12-16": [{"time": "16:30", "type": "MACRO", "title": "🇹🇼 台灣央行第四季理監事會利率決議 & 記者會", "hot": True}],
    "2027-12-17": [{"time": "11:00", "type": "MACRO", "title": "🇯🇵 日本央行 (BOJ) 利率決策會議結果", "hot": True}]
}


# 國際科技展會（CES 官方日期，2026-12-28 查證；時間為台灣時間）
INDUSTRY_EVENTS = {
    "2027-01-04": [{"time": "全日", "type": "INDUSTRY", "title": "🎪 CES 2027 媒體日（1/4-1/5，新品發表開始）", "hot": False}],
    "2027-01-06": [{"time": "全日", "type": "INDUSTRY", "title": "🎪 CES 2027 開展（1/6-1/9，拉斯維加斯）", "hot": False}],
    "2028-01-11": [{"time": "全日", "type": "INDUSTRY", "title": "🎪 CES 2028 開展（1/11-1/14，拉斯維加斯）", "hot": False}],
}

# 台股/美股休市（證交所、NYSE 行事曆；2026-12-20 查證）
MARKET_HOLIDAY_EVENTS = {
    "2026-12-24": [{"time": "02:00", "type": "HOLIDAY", "title": "🇺🇸 美股聖誕夜提前休市（美東 13:00 收盤）", "hot": False}],
    "2026-12-25": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股行憲紀念日休市・🇺🇸 美股聖誕節休市", "hot": False}],
    "2027-01-01": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股元旦休市・🇺🇸 美股元旦休市", "hot": False}],
    "2027-01-18": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股馬丁路德金恩紀念日休市", "hot": False}],
    "2027-02-02": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股春節休市開始（僅交割，2/11 開紅盤）", "hot": False}],
    "2027-02-15": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股總統日休市", "hot": False}],
    "2027-03-01": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股和平紀念日補假休市", "hot": False}],
    "2027-03-26": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股耶穌受難日休市", "hot": False}],
    "2027-04-05": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股清明節休市", "hot": False}],
    "2027-04-06": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股兒童節補假休市", "hot": False}],
    "2027-04-30": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股勞動節補假休市", "hot": False}],
    "2027-05-31": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股陣亡將士紀念日休市", "hot": False}],
    "2027-06-09": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股端午節休市", "hot": False}],
    "2027-06-18": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股六月節補假休市", "hot": False}],
    "2027-07-05": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股獨立日補假休市", "hot": False}],
    "2027-09-06": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股勞動節休市", "hot": False}],
    "2027-09-15": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股中秋節休市", "hot": False}],
    "2027-09-28": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股教師節休市", "hot": False}],
    "2027-10-11": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股國慶日補假休市", "hot": False}],
    "2027-10-25": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股光復節休市", "hot": False}],
    "2027-11-25": [{"time": "全日", "type": "HOLIDAY", "title": "🇺🇸 美股感恩節休市", "hot": False}],
    "2027-11-26": [{"time": "02:00", "type": "HOLIDAY", "title": "🇺🇸 美股感恩節翌日提前休市（美東 13:00 收盤）", "hot": False}],
    "2027-12-24": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股行憲紀念日補假休市・🇺🇸 美股聖誕節補假休市", "hot": False}],
    "2027-12-31": [{"time": "全日", "type": "HOLIDAY", "title": "🇹🇼 台股元旦補假休市", "hot": False}],
}

# 美國核心物價指標發布日（BLS CPI/PPI、BEA PCE 官方排程，2026-12-20 查證；時間為台灣時間）
US_NONFARM_EVENTS = {
    "2027-01-08": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 12 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-02-05": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 1 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-03-05": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 2 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-04-02": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 3 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-05-07": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 4 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-06-04": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 5 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-07-02": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 6 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-08-06": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 7 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-09-03": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 8 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-10-08": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 9 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-11-05": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 10 月非農就業人數與失業率（BLS）", "hot": True}],
    "2027-12-03": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月非農就業人數與失業率（BLS）", "hot": True}],
}
US_INFLATION_EVENTS = {
    "2026-12-23": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月 PCE / 核心 PCE 物價指數（BEA，Fed 2% 通膨目標主指標）", "hot": True}],
    "2027-01-13": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 12 月 CPI / 核心 CPI（BLS，市場反應最快）", "hot": True}],
    "2027-01-14": [{"time": "21:30", "type": "MACRO", "title": "美國 12 月 PPI / 核心 PPI（BLS，上游成本領先指標）", "hot": False}],
    "2027-01-28": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 12 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-02-11": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 1 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-02-12": [{"time": "21:30", "type": "MACRO", "title": "美國 1 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-02-25": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 1 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-03-10": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 2 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-03-12": [{"time": "20:30", "type": "MACRO", "title": "美國 2 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-03-31": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 2 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-04-13": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 3 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-04-14": [{"time": "20:30", "type": "MACRO", "title": "美國 3 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-04-29": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 3 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-05-12": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 4 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-05-13": [{"time": "20:30", "type": "MACRO", "title": "美國 4 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-05-27": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 4 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-06-10": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 5 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-06-11": [{"time": "20:30", "type": "MACRO", "title": "美國 5 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-06-25": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 5 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-07-14": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 6 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-07-15": [{"time": "20:30", "type": "MACRO", "title": "美國 6 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-07-29": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 6 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-08-11": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 7 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-08-10": [{"time": "20:30", "type": "MACRO", "title": "美國 7 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-08-25": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 7 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-09-14": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 8 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-09-10": [{"time": "20:30", "type": "MACRO", "title": "美國 8 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-09-30": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 8 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-10-14": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 9 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-10-15": [{"time": "20:30", "type": "MACRO", "title": "美國 9 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-10-28": [{"time": "20:30", "type": "MACRO", "title": "🔥 美國 9 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-11-10": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 10 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-11-12": [{"time": "21:30", "type": "MACRO", "title": "美國 10 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-11-24": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 10 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
    "2027-12-10": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月 CPI / 核心 CPI（BLS）", "hot": True}],
    "2027-12-15": [{"time": "21:30", "type": "MACRO", "title": "美國 11 月 PPI / 核心 PPI（BLS）", "hot": False}],
    "2027-12-22": [{"time": "21:30", "type": "MACRO", "title": "🔥 美國 11 月 PCE / 核心 PCE 物價指數（BEA）", "hot": True}],
}

# 追蹤 ETF 已知換股日程（官方公告前先行標示，公告後以 etf_rebalance 實際日期為準）
ETF_KNOWN_SCHEDULE = {}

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


ETF_CACHE_VERSION = "v10_00878_5_11_00919_eff_date"
FTSE_BATCH_QUERY = "臺灣指數公司 富時 臺灣50 臺灣中型100 納入 刪除"
SPECULATIVE_KEYWORDS = ["預測", "預估", "點名", "有望", "潛在", "搶先看", "猜測", "搶卡位", "有望納入"]
CODE_RE = re.compile(r"\b(\d{4,6}[A-Z]?)\b")
_DATE = r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日"
_CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
_TIP_TITLE_KEYWORDS = [
    "富時", "臺灣指數系列", "臺灣50", "臺灣中型100", "臺灣資訊科技",
    "臺灣高股息", "精選高息", "科技優息", "定期審核日程表",
    "上市上櫃精選高息", "上市上櫃科技優息",
]
_INDEX_ALIASES = {
    "00919": "精選高息",
    "00929": "科技優息",
    "00878": "ESG永續高股息精選30",
}
_TIP_TARGET_IDS = {"0050", "0051", "0052", "0056", "00919", "00929"}
_TIP_CACHE = {"at": None, "items": None}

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
        "months": [6, 12],
        "query": "00929 復華台灣科技優息 換股 納入 刪除",
        "official_url": "https://www.fhtrust.com.tw/ETF/etf_detail/ETF21",
        "official_label": "復華投信官網",
        "note": "一年集中換股一次，衝擊電子股"
    }
]

def is_valid_num(val):
    try:
        f = float(val)
        return not (math.isnan(f) or math.isinf(f))
    except Exception:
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
    except Exception:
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

def _parse_histock_night(expected_dt):
    # 備援：期交所三來源全失敗時抓 HiStock 台指期頁，更新日期須為夜盤結束當日清晨才採用
    res = requests.get("https://histock.tw/index-tw/FITX", headers=HEADERS, timeout=15)
    if res.status_code != 200:
        return None
    text = re.sub(r"<[^>]+>", " ", res.text)
    text = re.sub(r"\s+", " ", text)
    m = re.search(r"本地時間\s*\d{1,2}:\d{2}\s*([\d,]+\.\d)\s*([▲▼])\s*([\d,]+\.\d)\s*[▲▼]\s*([\d.]+)%", text)
    u = re.search(r"更新\s*(\d{2})/(\d{2})\s*(\d{1,2}):(\d{2})", text)
    if not m or not u:
        return None
    upd_md = f"{u.group(1)}/{u.group(2)}"
    ok_mds = {(expected_dt + datetime.timedelta(days=d)).strftime("%m/%d") for d in (0, 1)}
    if upd_md not in ok_mds or int(u.group(3)) >= 8:
        return None
    close_p = clean_num(m.group(1))
    diff_val = clean_num(m.group(3)) * (1 if m.group(2) == "▲" else -1)
    pct = clean_num(m.group(4)) * (1 if m.group(2) == "▲" else -1)
    if not (15000 < close_p < 50000 and abs(diff_val) < 3000 and abs(pct) <= 15.0):
        return None
    md_label = expected_dt.strftime("%m/%d")
    return {
        "symbol": f"TXN · {md_label}夜盤",
        "name": "台指期夜盤",
        "trade_date": md_label,
        "is_stale": False,
        "price": round(close_p, 0),
        "change_pct": round(pct, 2),
        "diff_pts": round(diff_val, 0)
    }

def get_tx_night_session():
    expected_dt = _get_expected_night_trade_date()
    expected_md = expected_dt.strftime("%m/%d")
    query_date = expected_dt.strftime("%Y/%m/%d")

    for attempt in range(3):
        try:
            data = _parse_taifex_mis_night(expected_dt)
            source_used = "MIS"
            if not data:
                data = _parse_taifex_html_night(query_date, expected_md)
                source_used = "HTML"
            if not data:
                data = _parse_taifex_csv_night(query_date, expected_md)
                source_used = "CSV"
            if not data:
                data = _parse_histock_night(expected_dt)
                source_used = "HiStock"
            if data and 15000 < data.get("price", 0) < 50000:
                print(f"[Night Debug] source={source_used}, date={query_date}, price={data['price']}, diff={data['diff_pts']}, pct={data['change_pct']}")
                return data
        except Exception as e:
            print(f"TAIFEX night session ({query_date}) attempt {attempt+1} error: {e}")
        if attempt < 2:
            time.sleep(5 * (attempt + 1))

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

    result = {}
    latest_us_date_str = ""
    is_us_closed = False

    for category, items in tickers.items():
        result[category] = []
        old_map = {x.get("symbol"): x for x in existing_us_market.get(category, []) if isinstance(x, dict)}
        for symbol, name in items.items():
            fetched = False
            try:
                # 優先用即時報價欄位（昨收正確）；Yahoo 日線偶爾缺一天，
                # 拿兩天前的收盤算漲跌會變成兩日漲跌（2026-12-24 實測缺 12/22）
                info = yf.Ticker(symbol).info
                close = info.get("regularMarketPrice")
                prev = info.get("regularMarketPreviousClose")
                if is_valid_num(close) and is_valid_num(prev) and float(prev) > 0:
                    close, prev = float(close), float(prev)
                    pct = ((close - prev) / prev) * 100
                    result[category].append({
                        "symbol": symbol,
                        "name": name,
                        "price": round(close, 3 if symbol == "TWD=X" else 2),
                        "change_pct": round(pct, 2)
                    })
                    fetched = True
                    if symbol == "^GSPC":
                        ts = info.get("regularMarketTime")
                        if ts:
                            last_dt = datetime.datetime.fromtimestamp(ts, datetime.timezone(datetime.timedelta(hours=-5))).date()
                            latest_us_date_str = last_dt.strftime("%m/%d")
                            expected_us_date = (NOW - datetime.timedelta(days=1)).date()
                            if NOW.weekday() == 0:
                                expected_us_date = (NOW - datetime.timedelta(days=3)).date()
                            elif NOW.weekday() == 6:
                                expected_us_date = (NOW - datetime.timedelta(days=2)).date()
                            if last_dt < expected_us_date:
                                is_us_closed = True
            except Exception as e:
                print(f"Error fetching quote {symbol}: {e}")
            if not fetched:
                try:
                    hist = yf.Ticker(symbol).history(period="7d")
                    valid = hist.dropna(subset=["Close"])
                    valid = valid[valid["Close"] > 0]
                    if len(valid) >= 2:
                        # 備援也要檢查日期間隔，隔太久代表中間缺交易日，不可當單日漲跌
                        gap_days = (valid.index[-1].date() - valid.index[-2].date()).days
                        if gap_days <= 4:
                            close = float(valid["Close"].iloc[-1])
                            prev = float(valid["Close"].iloc[-2])
                            pct = ((close - prev) / prev) * 100
                            if is_valid_num(close) and is_valid_num(pct):
                                result[category].append({
                                    "symbol": symbol,
                                    "name": name,
                                    "price": round(close, 3 if symbol == "TWD=X" else 2),
                                    "change_pct": round(pct, 2)
                                })
                                fetched = True
                except Exception as e:
                    print(f"Error fetching history {symbol}: {e}")

            if not fetched and symbol in old_map:
                old_item = dict(old_map[symbol])
                if category == "macro" and symbol == "BZ=F":
                    old_item["name"] = "布蘭特原油"
                if is_valid_num(old_item.get("price")) and is_valid_num(old_item.get("change_pct")):
                    result[category].append(old_item)

    tx_night = get_tx_night_session()
    # 抓不到就明說待更新，不拿舊夜盤充數（2026-12-31 修復）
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
            # 上櫃融資：櫃買官方優先，HiStock 備援且日期須吻合（避免舊值標新日期）
            post_bal, post_diff = get_tpex_margin_post(dt)
            if post_bal > 0:
                margin["tpex_balance"] = post_bal
                margin["tpex_diff"] = post_diff
            else:
                hs_date, hs_bal, hs_diff = get_tpex_margin_from_histock()
                if hs_bal > 0 and hs_date == dt.strftime("%m/%d"):
                    margin["tpex_balance"] = hs_bal
                    margin["tpex_diff"] = hs_diff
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

    # 口徑一致：只用上市（證交所），與新聞及盤後圖卡一致，不加上櫃
    total_foreign = round(twse_foreign, 1)
    total_trust = round(twse_trust, 1)
    total_dealer = round(twse_dealer, 1)
    chips["institutional"] = {
        "foreign": total_foreign,
        "trust": total_trust,
        "dealer": total_dealer,
        "total": round(total_foreign + total_trust + total_dealer, 1)
    }
    return chips

# 產業資金流向：證交所產業別代碼 -> 16 組（電子拆細、傳產小類合併）
INDUSTRY_FLOW_GROUP_MAP = {
    "24": "半導體",
    "25": "電腦及週邊",
    "28": "電子零組件",
    "26": "光電",
    "27": "通信網路",
    "29": "其他電子", "30": "其他電子", "31": "其他電子", "36": "其他電子",
    "17": "金融保險",
    "15": "航運",
    "12": "汽車",
    "22": "生技醫療",
    "05": "機電", "06": "機電",
    "14": "建材營造",
    "01": "原物料", "03": "原物料", "08": "原物料", "09": "原物料",
    "10": "原物料", "11": "原物料", "21": "原物料",
    "02": "消費民生", "04": "消費民生", "16": "消費民生", "18": "消費民生",
    "32": "消費民生", "37": "消費民生", "38": "消費民生",
    "23": "能源環保", "35": "能源環保",
    "19": "其他", "20": "其他", "33": "其他", "34": "其他",
}
INDUSTRY_FLOW_GROUP_NAMES = [
    "半導體", "電腦及週邊", "電子零組件", "光電", "通信網路", "其他電子",
    "金融保險", "航運", "汽車", "生技醫療", "機電", "建材營造",
    "原物料", "消費民生", "能源環保", "其他",
]

def _industry_flow_fallback(existing):
    if isinstance(existing, dict) and existing.get("groups"):
        return existing
    return {"date": "", "trading_days": 0, "groups": []}

def _round1(val):
    r = round(float(val), 1)
    return 0.0 if r == 0 else r  # 避免 -0.0

def get_industry_flow(existing=None):
    """產業資金流向泡泡圖資料（上市口徑）。

    每檔每日淨額（億）= 三大法人買賣超股數 × 最新收盤價 / 1e8（估算）。
    x = 近5日淨額合計；y = 近5日平均每日淨額 - 近20日平均每日淨額。
    任何失敗都回傳舊資料或空 groups，不影響 main() 其他區塊。
    """
    try:
        # 1) 產業對照：公司代號 -> 16 組（ETF、權證不在清單內，自然排除）
        res = requests.get(
            "https://openapi.twse.com.tw/v1/opendata/t187ap03_L",
            headers=HEADERS, timeout=12,
        )
        res.raise_for_status()
        company_rows = json.loads(res.content.decode("utf-8"))
        code_to_group = {}
        for row in company_rows if isinstance(company_rows, list) else []:
            if not isinstance(row, dict):
                continue
            code = str(row.get("公司代號") or row.get("Code") or "").strip()
            ind_code = str(row.get("產業別") or "").strip()
            if ind_code.isdigit():
                ind_code = ind_code.zfill(2)
            if code:
                code_to_group[code] = INDUSTRY_FLOW_GROUP_MAP.get(ind_code, "其他")
        if not code_to_group:
            raise ValueError("產業對照表為空")

        # 2) 最新收盤價（欄位英文/中文防禦性支援）
        res = requests.get(
            "https://openapi.twse.com.tw/v1/opendata/exchangeReport/STOCK_DAY_ALL",
            headers=HEADERS, timeout=12,
        )
        res.raise_for_status()
        price_rows = json.loads(res.content.decode("utf-8"))
        code_to_price = {}
        for row in price_rows if isinstance(price_rows, list) else []:
            if not isinstance(row, dict):
                continue
            code = str(row.get("Code") or row.get("證券代號") or row.get("公司代號") or "").strip()
            price = clean_num(row.get("ClosingPrice", row.get("收盤價", 0)))
            if code and price > 0:
                code_to_price[code] = price
        if not code_to_price:
            raise ValueError("收盤價資料為空")

        # 3) 往回收集 20 個交易日的三大法人逐檔買賣超（T86）
        #    今天未滿 17:00 不查今天（個股日報約 16:30 後公布，避免未完整資料）
        days = []  # 由新到舊：{date, group_totals, stock_amounts(僅前5日保留)}
        for offset in range(0, 40):
            if len(days) >= 20:
                break
            dt = NOW.date() - datetime.timedelta(days=offset)
            if dt.weekday() >= 5:
                continue
            if offset == 0 and NOW.hour < 17:
                continue
            try:
                res = requests.get(
                    "https://www.twse.com.tw/rwd/zh/fund/T86",
                    params={
                        "response": "json",
                        "date": dt.strftime("%Y%m%d"),
                        "selectType": "ALLBUT0999",
                    },
                    headers=HEADERS, timeout=12,
                )
                # 編碼陷阱：手動 decode 再 loads，不要直接 resp.json()
                payload = json.loads(res.content.decode("utf-8"))
            except Exception as e:
                print(f"產業資金流向 T86 {dt} 抓取失敗（跳過）: {e}")
                time.sleep(0.2)
                continue
            time.sleep(0.2)
            rows = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(payload, dict) or payload.get("stat") != "OK" or not rows:
                continue  # 非交易日或尚未公布

            fields = payload.get("fields") or []
            net_idx = 18
            for i, f in enumerate(fields):
                if str(f).strip() == "三大法人買賣超股數":
                    net_idx = i
                    break
            else:
                for i, f in enumerate(fields):
                    if "三大法人買賣超股數" in str(f):
                        net_idx = i
                        break

            group_totals = {name: 0.0 for name in INDUSTRY_FLOW_GROUP_NAMES}
            stock_amounts = {}
            keep_stocks = len(days) < 5  # 個股明細只需近5日
            for row in rows:
                if not isinstance(row, (list, tuple)) or len(row) <= net_idx:
                    continue
                code = str(row[0]).strip()
                group = code_to_group.get(code)
                price = code_to_price.get(code)
                if not group or not price:
                    continue
                amount = clean_num(row[net_idx]) * price / 1e8  # 億
                group_totals[group] += amount
                if keep_stocks:
                    stock_amounts[code] = {
                        "name": str(row[1]).strip() if len(row) > 1 else code,
                        "group": group,
                        "amount": amount,
                    }
            days.append({
                "date": dt,
                "group_totals": group_totals,
                "stock_amounts": stock_amounts,
            })

        if len(days) < 5:
            raise ValueError(f"交易日資料不足（僅 {len(days)} 天）")

        # 4) 每組彙總：today / net5 / net20 / x / y / 象限 / 個股前後3名
        n_days = len(days)
        stock_5d = {}  # code -> {name, group, amount}
        for day in days[:5]:
            for code, info in day["stock_amounts"].items():
                entry = stock_5d.setdefault(
                    code, {"name": info["name"], "group": info["group"], "amount": 0.0}
                )
                entry["amount"] += info["amount"]

        groups = []
        for name in INDUSTRY_FLOW_GROUP_NAMES:
            today = days[0]["group_totals"][name]
            net5 = sum(d["group_totals"][name] for d in days[:5])
            net20 = sum(d["group_totals"][name] for d in days)
            x = net5
            y = net5 / 5 - net20 / n_days
            if x >= 0 and y >= 0:
                quadrant = "漲潮"
            elif x >= 0:
                quadrant = "輪動"
            elif y < 0:
                quadrant = "退潮"
            else:
                quadrant = "觀望"

            members = [
                {"code": code, "name": info["name"], "amount": _round1(info["amount"])}
                for code, info in stock_5d.items() if info["group"] == name
            ]
            members.sort(key=lambda m: m["amount"], reverse=True)
            top_buy = [m for m in members if m["amount"] > 0][:3]
            top_sell = [m for m in reversed(members) if m["amount"] < 0][:3]

            groups.append({
                "name": name,
                "today": _round1(today),
                "net5": _round1(net5),
                "net20": _round1(net20),
                "x": _round1(x),
                "y": _round1(y),
                "quadrant": quadrant,
                "top_buy": top_buy,
                "top_sell": top_sell,
                "_abs_net5": abs(net5),
            })

        groups.sort(key=lambda g: g["_abs_net5"], reverse=True)
        for g in groups:
            del g["_abs_net5"]

        return {
            "date": days[0]["date"].strftime("%Y/%m/%d"),
            "trading_days": n_days,
            "groups": groups,
        }
    except Exception as e:
        print(f"產業資金流向抓取失敗（沿用舊資料）: {e}")
        return _industry_flow_fallback(existing)

DEFAULT_TOP100_SYMBOLS = [
    "2330", "2454", "2317", "2308", "2881", "2882", "2382", "3711", "2891", "2886",
    "1216", "2002", "2412", "3008", "2884", "2885", "3231", "2303", "1301", "1303",
    "2603", "2892", "2379", "2880", "3034", "2345", "2383", "3661", "3017", "6669",
    "2207", "1101", "5880", "2883", "2887", "2609", "2615", "2357", "4938", "2408",
    "3037", "6505", "1590", "2912", "5871", "9910", "1326", "2890", "2327", "3443"
]

PE_BASIS_VERSION = "top100_v4_capweighted"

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
        res_qf = safe_get_json("https://openapi.twse.com.tw/v1/opendata/t187ap03_L", timeout=15)
        cap_ranked = []
        if isinstance(res_qf, list) and len(res_qf) > 100:
            for item in res_qf:
                c = str(_extract_by_key_keywords(item, ["公司代號", "Code"])).strip()
                cp = price_map.get(c, 0.0)
                issued = clean_num(_extract_by_key_keywords(item, ["已發行普通股數", "IssuanceShares"]))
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
        res_qf = safe_get_json("https://openapi.twse.com.tw/v1/opendata/t187ap03_L", timeout=15)
        if isinstance(res_qf, list):
            for item in res_qf:
                if not trade_date_iso:
                    raw_d = _extract_by_key_keywords(item, ["Date", "日期"])
                    d_iso, d_md = _parse_roc_or_iso_date(raw_d)
                    if d_iso:
                        trade_date_iso, trade_date_md = d_iso, d_md
                c = str(_extract_by_key_keywords(item, ["公司代號", "Code"])).strip()
                if c not in top100_set:
                    continue
                cp = price_map.get(c, 0.0)
                issued = clean_num(_extract_by_key_keywords(item, ["已發行普通股數", "IssuanceShares"]))
                if c and cp > 0 and issued > 0:
                    mkt_cap_map[c] = issued * cp
    except Exception as e:
        print(f"TWSE t187ap03_L cap error: {e}")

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
                    # 獲利分母固定：只補缺漏，不每日重算（避免成分/分母變動造成本益比跳動）
                    if cap > 0 and clean_num(earnings_map.get(c, 0.0)) <= 0:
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

    # 不用簡單平均備援（成分進出會跳動）；算不出就沿用上一版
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
        saved_earnings_map=(existing_val.get("top100_earnings_ntd") if existing_val.get("top100_earnings_month") == NOW.strftime("%Y-%m") else {}),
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

    if need_60d_rebase and twse_ref_pe > 0 and t_iso:
        # 原始序列只到 12/04，之後日期以加權指數比例回推本益比，避免整段同值
        try:
            closes = {}
            for row in _dash_fmtqik():
                parts = str(row.get("date", "")).split("/")
                if len(parts) == 3:
                    closes[f"{int(parts[0]) + 1911:04d}-{int(parts[1]):02d}-{int(parts[2]):02d}"] = row.get("close", 0)
            ref_close = closes.get(t_iso, 0)
            if ref_close > 0:
                for d_key, entry in by_date.items():
                    if d_key > "2026-12-04" and d_key != t_iso and closes.get(d_key, 0) > 0:
                        entry["pe"] = round(twse_ref_pe * closes[d_key] / ref_close, 2)
        except Exception as e:
            print(f"PE history index-scale error: {e}")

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
        "top100_earnings_month": NOW.strftime("%Y-%m"),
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
    # 評分只看標題本體，hashtag（如 #盤後分析）不算，避免短片靠 hashtag 搶贏主影片
    title = re.sub(r"#\S+", "", title).strip()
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

    # 日期新舊優先於關鍵字：假日/週末目標日無影片時，不能讓舊的「盤後」標題贏過最新一集
    return (date_match, pub_date, has_after_hours, kw_hits, pub_raw)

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
                    pub_md = f"{pub_raw[5:7]}/{pub_raw[8:10]}" if len(pub_raw) >= 10 else ""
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
                scored = [(_score_channel_entry(item, target_date_str=target_date_str), item) for item in parsed_entries]
                matched = [pair for pair in scored if (pair[0][2] > 0) or (pair[0][3] > 0)]
                if matched:
                    matched.sort(key=lambda pair: pair[0], reverse=True)
                    return matched[0][1]
                return parsed_entries[0]
    except Exception as e:
        print(f"RSS fetch error: {e}")

    # RSS 失敗時的備援：爬頻道頁容易抓到無關文字當標題（如 2026-12-28「鍵盤快速鍵」事件），
    # 每個候選影片都用 oEmbed 驗證真實標題，且標題須含盤後/財經關鍵字才採用；
    # 日期無法確認就不寫日期（前端會隱藏），絕不硬寫今天。驗證不過就回 None 沿用舊摘要。
    try:
        res_html = requests.get(f"{CHANNEL_URL}/videos", headers=HEADERS, timeout=12)
        if res_html.status_code == 200:
            matches = re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', res_html.text)
            seen = set()
            for vid in matches:
                if vid in seen:
                    continue
                seen.add(vid)
                if len(seen) > 8:
                    break
                try:
                    oe = requests.get(
                        "https://www.youtube.com/oembed",
                        params={"url": f"https://www.youtube.com/watch?v={vid}", "format": "json"},
                        headers=HEADERS, timeout=10,
                    )
                    if oe.status_code != 200:
                        continue
                    real_title = (oe.json().get("title") or "").strip()
                except Exception:
                    continue
                if not real_title:
                    continue
                score = _score_channel_entry({"title": real_title, "published_raw": ""})
                if score[2] == 0 and score[3] == 0:
                    continue
                return {
                    "video_id": vid,
                    "title": real_title,
                    "published_raw": "",
                    "published_md": "",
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
        parts = [str(getattr(s, "text", None) if not isinstance(s, dict) else s.get("text") or "").strip() for s in snippets]
        return " ".join([p for p in parts if p])[:9000]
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
    is_fallback_content = (
        "將於每日 07:00 更新任務自動擷取" in str(existing_brief.get("news_chips", ""))
        or "尚未取得最新影片摘要" in str(existing_brief.get("market_group", ""))
        or "影片尚無字幕或說明文字" in str(existing_brief.get("market_group", ""))
        or str(existing_brief.get("news_chips", "")).startswith("今日影片標題為")
    )

    if not IS_MORNING_BRIEF and not is_fallback_content:
        # 下午版平常沿用早上摘要；但現有摘要已舊 3 天以上（選片出錯卡住）時允許自我修復
        try:
            em, ed = (int(x) for x in str(existing_brief.get("published_md", "")).split("/"))
            existing_date = datetime.date(NOW.year - (1 if em > NOW.month else 0), em, ed)
            if (NOW.date() - existing_date).days < 3:
                return existing_brief
        except Exception:
            return existing_brief

    latest_vid = _fetch_latest_channel_video()
    if not latest_vid:
        return existing_brief

    vid_changed = existing_brief.get("video_id") != latest_vid["video_id"]
    if not vid_changed and not is_fallback_content:
        return existing_brief
    # 防倒退：選到的影片比現有摘要還舊就不換（跨年 12 月→1 月視為較新）；
    # 但現有是怪摘要（日期可能是假的）時不擋，允許換回較舊的正確集
    try:
        if is_fallback_content:
            raise ValueError('fallback repair')
        em, ed = (int(x) for x in str(existing_brief.get("published_md", "")).split("/"))
        lm, ld = (int(x) for x in str(latest_vid.get("published_md", "")).split("/"))
        if (lm, ld) < (em, ed) and not (em == 12 and lm == 1):
            return existing_brief
    except Exception:
        pass

    transcript = _fetch_video_transcript_text(latest_vid["video_id"])
    desc_text = (latest_vid.get("description") or "").strip()
    cleaned_desc = re.sub(r"https?://\S+", "", desc_text).strip()
    source_text = transcript if len(transcript) > 100 else (f"影片標題：{latest_vid['title']}\n\n影片說明與章節：\n{cleaned_desc[:2500]}" if cleaned_desc else f"影片標題：{latest_vid['title']}")

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key or not source_text:
        return _build_metadata_fallback_fields(latest_vid, existing_brief, vid_changed)

    prompt = f"""
    你是專業的財經摘要助手。請根據以下「小綾談世界財經」盤後解盤影片標題與內容素材，整理成繁體中文 3 點重點摘錄：
    影片標題：{latest_vid['title']}
    內容素材：
    {source_text}
    請嚴格回傳純 JSON 格式（不要包含 markdown 標記）：
    {{"market_group": "...", "news_chips": "...", "watch_points": "..."}}
    """
    client = genai.Client(api_key=api_key)
    for m_name in ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"]:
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
            print(f"Channel brief model {m_name} failed: {e}")

    return _build_metadata_fallback_fields(latest_vid, existing_brief, vid_changed)

def _get_us_quad_witching_dates(start_date, end_date):
    us_holidays = {
        datetime.date(2026, 6, 19),
        datetime.date(2027, 6, 18),
        datetime.date(2028, 6, 19),
    }
    quad_dates = set()
    for y in range(start_date.year - 1, end_date.year + 2):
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
        sym, cname, mkt, is_hot = comp["symbol"], comp["name"], comp["market"], comp["hot"]
        try:
            cal = yf.Ticker(sym).calendar
            target_dt = None
            if isinstance(cal, dict):
                ed_list = cal.get("Earnings Date")
                if isinstance(ed_list, list) and ed_list:
                    first_ed = ed_list[0]
                    target_dt = first_ed.date() if isinstance(first_ed, datetime.datetime) else (first_ed if isinstance(first_ed, datetime.date) else None)
            if target_dt:
                tw_event_date = target_dt + datetime.timedelta(days=1) if mkt == "US" else target_dt
                if start_date <= tw_event_date <= end_date:
                    iso_str = tw_event_date.strftime("%Y-%m-%d")
                    events_by_iso.setdefault(iso_str, []).append({
                        "time": "05:00" if mkt == "US" else "14:00",
                        "type": "EARNINGS",
                        "title": f"{'🔥 ' if is_hot else ''}{cname} 財報 / 法說重點",
                        "hot": is_hot
                    })
        except Exception as e:
            print(f"Earnings date check skipped for {sym}: {e}")
    return events_by_iso

def build_dynamic_calendar_and_48h(existing_weeks=None, existing_48h=None, etf_rebalance=None):
    if not IS_MORNING_BRIEF and existing_weeks:
        return existing_weeks, (existing_48h or [])

    today = NOW.date()
    wd = today.weekday()
    diff_to_mon = 1 if wd == 6 else -wd
    w1_mon = today + datetime.timedelta(days=diff_to_mon)
    w2_mon = w1_mon + datetime.timedelta(days=7)
    w2_fri = w2_mon + datetime.timedelta(days=4)

    corp_earnings_map = fetch_upcoming_corporate_earnings(w1_mon, w2_fri)
    etf_calendar_events = {}
    if isinstance(etf_rebalance, dict):
        for block_key in ("m1", "m2"):
            for item in (etf_rebalance.get(block_key) or {}).get("items", []):
                code = item.get("code") or item.get("id") or ""
                known = ETF_KNOWN_SCHEDULE.get(code, {})
                eff = item.get("effective_date") or known.get("effective_date", "")
                if eff:
                    etf_calendar_events.setdefault(eff, []).append(
                        {"time": "13:30", "type": "ETF", "title": f"📊 {code} 換股生效（尾盤調整）", "hot": False})
    quad_witching_dates = _get_us_quad_witching_dates(w1_mon, w2_fri)
    weekday_names = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]

    def get_events_for_date(d):
        iso_key = d.strftime("%Y-%m-%d")
        evs = []
        if iso_key in CENTRAL_BANK_EVENTS:
            evs.extend(dict(x) for x in CENTRAL_BANK_EVENTS[iso_key])
        if iso_key in MARKET_HOLIDAY_EVENTS:
            evs.extend(dict(x) for x in MARKET_HOLIDAY_EVENTS[iso_key])
        if iso_key in US_INFLATION_EVENTS:
            evs.extend(dict(x) for x in US_INFLATION_EVENTS[iso_key])
        if iso_key in US_NONFARM_EVENTS:
            evs.extend(dict(x) for x in US_NONFARM_EVENTS[iso_key])
        if iso_key in INDUSTRY_EVENTS:
            evs.extend(dict(x) for x in INDUSTRY_EVENTS[iso_key])
        for ev in etf_calendar_events.get(iso_key, []):
            evs.append(dict(ev))
        if iso_key in corp_earnings_map:
            evs.extend(dict(x) for x in corp_earnings_map[iso_key])
        if d in quad_witching_dates:
            evs.append({"time": "尾盤", "type": "MACRO", "title": "🔥 美股四巫日結算", "hot": True})
        if d.day == 10:
            evs.append({"time": "17:00", "type": "EARNINGS", "title": "🇹🇼 台股上月合併營收公布截止日", "hot": False})
        # 台股財報公告截止日（證交法第36條，遇假日順延次一營業日）
        tw_report_deadlines = {
            (3, 15): "🇹🇼 台股年報公告截止日（資本額100億以上及金融保險業）",
            (3, 31): "🇹🇼 台股年報公告截止日（一般上市櫃）",
            (5, 15): "🇹🇼 台股 Q1 季報公告截止日",
            (8, 14): "🇹🇼 台股 Q2 季報公告截止日",
            (11, 14): "🇹🇼 台股 Q3 季報公告截止日",
        }
        for (mth, dy), title in tw_report_deadlines.items():
            deadline = datetime.date(d.year, mth, dy)
            while deadline.weekday() >= 5:
                deadline += datetime.timedelta(days=1)
            if d == deadline:
                evs.append({"time": "17:00", "type": "EARNINGS", "title": title, "hot": False})
        if d.weekday() == 2 and (15 <= d.day <= 21):
            evs.append({"time": "13:30", "type": "MACRO", "title": "🔥 台指期與月選擇權結算日", "hot": True})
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
        return {"week_label": f"{label_prefix} ({mon_date.strftime('%m/%d')} - {fri_date.strftime('%m/%d')})", "days": days_list}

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
            upcoming_48h.append({
                "time": f"{day_label} {ev['time']}",
                "tag": {"HOLIDAY": "休市", "ETF": "ETF換股", "EARNINGS": "財報", "INDUSTRY": "展會"}.get(ev.get("type"), "央行/決戰" if ev.get("hot") else "總經"),
                "title": ev["title"],
                "hot": bool(ev.get("hot", False))
            })
            if len(upcoming_48h) >= 3:
                break
        if len(upcoming_48h) >= 3:
            break

    return calendar_weeks, upcoming_48h

# ==================== ETF 換股資訊抓取（v10_00878_5_11_00919_eff_date） ====================

def _safe_get(url, timeout=12, **kwargs):
    try:
        res = requests.get(url, headers=HEADERS, timeout=timeout, **kwargs)
    except requests.RequestException as e:
        log.warning("GET 失敗 %s: %s", url, e)
        return None
    if res.status_code != 200 or not res.content:
        log.warning("GET 非 200 %s: status=%s", url, res.status_code)
        return None
    return res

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
    deduped, seen = [], set()
    for ch in chunks:
        if ch not in seen:
            seen.add(ch)
            deduped.append(ch)
    return "\n".join(deduped)[:max_chars]

def _pdf_text(content, max_chars=8000):
    if PdfReader is None or not content:
        return ""
    try:
        reader = PdfReader(io.BytesIO(content))
        try:
            text = "\n".join((page.extract_text(extraction_mode="layout") or "") for page in reader.pages)
        except Exception:
            text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as e:
        log.warning("PDF 解析失敗: %s", e)
        return ""
    return re.sub(r"[ \t]+", " ", text).strip()[:max_chars]

def _fetch_tip_official_news_items(max_items=20, max_pages=6):
    base_url = "https://www.taiwanindex.com.tw"
    items, seen_href = [], set()
    max_items = max(max_items, 20)

    now = datetime.datetime.now()
    if (_TIP_CACHE["items"] is not None and _TIP_CACHE["at"] is not None
            and (now - _TIP_CACHE["at"]).total_seconds() < 1800):
        log.info("官方公告用本次執行快取 %d 筆，不重掃下載區", len(_TIP_CACHE["items"]))
        return list(_TIP_CACHE["items"])

    for page in range(1, max_pages + 1):
        res = _safe_get(f"{base_url}/downloads/technical_notice?page={page}")
        if res is None:
            continue
        soup = BeautifulSoup(res.text, "html.parser")
        rows = []
        for tr in soup.find_all("tr"):
            cells = [c.get_text(" ", strip=True) for c in tr.find_all(["td", "th"])]
            links = [a["href"].strip() for a in tr.find_all("a", href=True) if "downloadFile" in a["href"]]
            if len(cells) >= 3 and links and re.match(r"\d{4}/\d{2}/\d{2}", cells[0]):
                rows.append((cells[0].replace("/", "-"), cells[1], links[0]))
        if not rows:
            log.info("官方下載區第 %d 頁無表格列，停止翻頁", page)
            break
        for pub, title, href in rows:
            full_url = urllib.parse.urljoin(base_url, href)
            if full_url in seen_href:
                continue
            if not any(kw in title for kw in _TIP_TITLE_KEYWORDS):
                continue
            seen_href.add(full_url)
            detail = _safe_get(full_url)
            if detail is None:
                continue
            ctype = (detail.headers.get("Content-Type") or "").lower()
            if "pdf" in ctype or detail.content[:4] == b"%PDF":
                body = _pdf_text(detail.content, max_chars=12000)
            else:
                body = _extract_readable_body_and_tables(detail.text, max_chars=4500)
            if not body:
                log.info("官方公告無內文，略過 %s %s", pub, title)
                continue
            items.append({
                "title": f"[臺灣指數公司] {title}",
                "pub": pub,
                "link": full_url,
                "desc": title,
                "body": body,
                "source_hash": hashlib.sha256(detail.content).hexdigest()[:16],
            })
            log.info("官方公告命中 %s %s", pub, title)
            if len(items) >= max_items:
                log.info("官方公告抓到 %d 筆（掃到第 %d 頁）", len(items), page)
                _TIP_CACHE.update(at=datetime.datetime.now(), items=list(items))
                return items
    log.info("官方公告抓到 %d 筆（掃了 %d 頁）", len(items), max_pages)
    if items:
        _TIP_CACHE.update(at=datetime.datetime.now(), items=list(items))
    return items

def _norm_index_name(name):
    return re.sub(r"\s+", "", (name or "").replace("富時", ""))

def _parse_official_notice(text, index_name=None):
    if not text:
        return None
    flat = re.sub(r"\s+", " ", text)
    flat = re.sub(r"(?<=[\u4e00-\u9fff]) (?=[\u4e00-\u9fff])", "", flat)

    def _clean_name(name):
        return re.sub(r"\s+", "", name).strip(" 、,，:：()（）")

    def _names(segment):
        seg = re.sub(r"公眾流通量為[\d.]+%", " ", segment)
        if "、" in seg:
            pairs = re.findall(r"(\d{4,6}[A-Z]?)\s*([^\d、,，:：()（）]{1,12})", seg)
            return [f"{code} {_clean_name(name)}".strip() for code, name in pairs if _clean_name(name)]
        pairs = re.findall(r"([\u4e00-\u9fffA-Za-z*\-]{1,12})\s+(\d{4,6}[A-Z]?)\b", seg)
        return [f"{code} {_clean_name(name)}".strip() for name, code in pairs if _clean_name(name) and _clean_name(name) != "無"]

    scope = flat
    if index_name:
        key = _norm_index_name(index_name)
        m = re.search(r"[一二三四五六七八九十]、\s*" + re.escape(key), flat)
        if m:
            rest = flat[m.end():]
            nxt = re.search(r"[一二三四五六七八九十]、\s*[^\s]{2,20}指數", rest)
            scope = rest[:nxt.start()] if nxt else rest
        elif key not in flat:
            return None

    added, removed = [], []
    m_add = re.search(r"成分股納入(?:（(\d+)）)?\s*[:：](.*?)(?=成分股刪除|成分股候補|候補|註|$)", scope)
    if m_add:
        added = _names(m_add.group(2))
    m_rem = re.search(r"成分股刪除(?:（(\d+)）)?\s*[:：](.*?)(?=成分股候補|候補|註|\*註|$)", scope)
    if m_rem:
        removed = _names(m_rem.group(2))
    explicit_no_change = bool(m_add and m_rem and m_add.group(1) == "0" and m_rem.group(1) == "0")
    if not added and not removed and not explicit_no_change:
        return None

    def _d(m_obj):
        return f"{m_obj.group(1)}-{int(m_obj.group(2)):02d}-{int(m_obj.group(3)):02d}" if m_obj else None

    announce = _d(re.search(_DATE + r"\s*臺灣指數公司公布", flat)) or _d(re.search(_DATE, flat))

    # 優先抓「亦即自 YYYY年M月D日起生效」或「自 YYYY年M月D日起生效」（如 00919 公告），
    # 再退回「自 YYYY年M月D日交易結束後生效」
    m_eff_also = re.search(r"亦即自\s*" + _DATE + r"\s*(?:\([^)]*\))?\s*起生效", flat)
    m_eff_start = re.search(r"自\s*" + _DATE + r"\s*(?:\([^)]*\))?\s*起生效", flat)
    m_eff_end = re.search(r"自\s*" + _DATE + r"[^。]{0,20}交易結束後生效", flat)

    effective = _d(m_eff_also) or _d(m_eff_start) or _d(m_eff_end)
    effective_time = None if (m_eff_also or m_eff_start) else ("13:30" if effective else None)

    transition_days, transition_start, transition_end = None, None, None
    subj = re.search(r"([\u4e00-\u9fff0-9]{2,20}指數)自指數審核生效日起之連續", flat)
    if subj and index_name and _norm_index_name(subj.group(1)) not in _norm_index_name(index_name) \
            and _norm_index_name(index_name) not in _norm_index_name(subj.group(1)):
        return {
            "added": added, "removed": removed, "announce_date": announce,
            "effective_date": effective, "effective_time": effective_time,
            "transition_days": None, "transition_start": None, "transition_end": None,
            "no_change": explicit_no_change,
        }
    m = re.search(r"連續([一二三四五六七八九十\d]+)個交易日[^。]{0,30}過渡期", flat)
    if m:
        transition_days = _CN_NUM.get(m.group(1)) or (int(m.group(1)) if m.group(1).isdigit() else None)
    else:
        m = re.search(r"(\d+)\s*個交易日[^。]{0,10}過渡期", flat)
        transition_days = int(m.group(1)) if m else None
    m = re.search(r"過渡期間生效日為\s*" + _DATE + r"((?:、\d{1,2}日)*)(?:和(\d{1,2})日)?", flat)
    if m:
        transition_start = _d(m)
        last_day = m.group(5) or (re.findall(r"(\d{1,2})日", m.group(4)) or [None])[-1]
        if last_day:
            transition_end = f"{m.group(1)}-{int(m.group(2)):02d}-{int(last_day):02d}"
    return {
        "added": added,
        "removed": removed,
        "announce_date": announce,
        "effective_date": effective,
        "effective_time": effective_time,
        "transition_days": transition_days,
        "transition_start": transition_start,
        "transition_end": transition_end,
        "no_change": explicit_no_change,
    }

def _fetch_article_text_from_url(url, timeout=8, max_chars=3000):
    if not url or "news.google.com" in url:
        return ""
    res = _safe_get(url, timeout=timeout, allow_redirects=True)
    if res is None:
        return ""
    ctype = (res.headers.get("Content-Type") or "").lower()
    if "pdf" in ctype or res.content[:4] == b"%PDF":
        return _pdf_text(res.content, max_chars=max_chars)
    return _extract_readable_body_and_tables(res.text, max_chars=max_chars)

def _fetch_google_news_rss(query, max_items=15, debug_label=""):
    encoded_q = urllib.parse.quote(query)
    url = f"https://news.google.com/rss/search?q={encoded_q}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
    items = []
    res = _safe_get(url)
    if res is None:
        return items
    try:
        root = ET.fromstring(res.text)
    except ET.ParseError as e:
        log.warning("RSS 解析失敗 %s: %s", debug_label, e)
        return items
    for item in root.findall(".//item")[:max_items]:
        title = (item.findtext("title") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        link = (item.findtext("link") or "").strip()
        desc = re.sub(r"\s+", " ", BeautifulSoup(item.findtext("description") or "", "html.parser").get_text(" ", strip=True)).strip()[:280]
        if not title or any(bad in title for bad in SPECULATIVE_KEYWORDS):
            continue
        if any(bad in desc for bad in SPECULATIVE_KEYWORDS):
            continue
        try:
            pub = datetime.datetime.strptime(pub_raw, "%a, %d %b %Y %H:%M:%S %Z").strftime("%Y-%m-%d")
        except ValueError:
            pub = pub_raw[:16]
        items.append({"title": title, "pub": pub, "link": link, "desc": desc, "body": ""})
    log.info("RSS %s 抓到 %d 筆", debug_label or query, len(items))
    return items

def _dedupe_rss_items(item_lists, limit=15):
    seen, out = set(), []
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
        key=lambda i: (
            (10 if "[臺灣指數公司]" in rss_items[i]["title"] else 0)
            + (5 if target_info["id"] in rss_items[i]["title"] else 0)
            + sum(2 for kw in ["納入", "刪除", "剔除", "換股", "成分股", "調整", "公告", "生效"] if kw in rss_items[i]["title"])
        ),
        reverse=True
    )
    for i in ranked[:top_n]:
        if not rss_items[i].get("body"):
            body_txt = _fetch_article_text_from_url(rss_items[i].get("link", ""), timeout=8, max_chars=3000)
            if body_txt:
                rss_items[i]["body"] = body_txt
    log.info("body 非空 %d/%d 筆", sum(1 for it in rss_items if it.get("body")), len(rss_items))

def _official_items_for_target(target_info, tip_items):
    if target_info["id"] in _TIP_TARGET_IDS:
        return tip_items
    log.info("[%s] 非 TIP 編製，跳過臺灣指數公司公告，改走備援來源", target_info["id"])
    return []

def _cache_key(target_info, source_hash=""):
    return f"{ETF_CACHE_VERSION}:{target_info['id']}:{source_hash or 'pending'}"

def _expected_schedule(target_info, tip_items, year, month):
    alias = _INDEX_ALIASES.get(target_info["id"])
    key = alias or _norm_index_name(target_info["index_name"])
    for it in tip_items:
        if "日程表" not in it.get("title", "") or not it.get("body"):
            continue
        flat = re.sub(r"\s+", " ", it["body"])
        for m in re.finditer(re.escape(key) + r"[^0-9]{0,12}(\d{4})/(\d{1,2})/(\d{1,2})"
                             r"\s+(\d{4})/(\d{1,2})/(\d{1,2})", flat):
            announce = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
            if announce[:7] == f"{year:04d}-{month:02d}":
                effective = f"{m.group(4)}-{int(m.group(5)):02d}-{int(m.group(6)):02d}"
                return {"announce_date": announce, "effective_date": effective}
    return None

def _extract_confirmed_etf_changes_with_ai(target_info, year, month, rss_items):
    official = [it for it in rss_items if "[臺灣指數公司]" in it["title"]]
    official = _official_items_for_target(target_info, official)
    log.info("[%s] 官方公告 %d 筆、其他來源 %d 筆", target_info["id"], len(official), len(rss_items) - len(official))

    expected = _expected_schedule(target_info, official, year, month)
    if expected:
        log.info("[%s] 官方日程表：本期預計 %s 公告、%s 生效",
                 target_info["id"], expected["announce_date"], expected["effective_date"])

    for it in official:
        if "日程表" in it["title"]:
            continue
        if "[臺灣指數公司]" in it["title"] and it.get("body"):
            pub = it.get("pub") or ""
            if re.match(r"\d{4}-\d{2}-\d{2}", pub) and pub[:7] != f"{year:04d}-{month:02d}":
                log.info("[%s] 跳過非本期官方公告 %s：%s", target_info["id"], pub, it["title"])
                continue
            alias = _INDEX_ALIASES.get(target_info["id"])
            key = alias or _norm_index_name(target_info["index_name"])
            if key not in re.sub(r"\s+", "", it["body"]):
                log.info("[%s] 官方公告未命中指數名 %s：%s", target_info["id"], key, it["title"])
                continue
            parsed = _parse_official_notice(it["body"], index_name=alias or target_info["index_name"])
            if parsed:
                return {
                    "added": parsed["added"],
                    "removed": parsed["removed"],
                    "announce_date": it.get("pub") if re.match(r"\d{4}-\d{2}-\d{2}", it.get("pub") or "") else parsed["announce_date"],
                    "effective_date": parsed["effective_date"],
                    "effective_time": parsed["effective_time"],
                    "transition_days": parsed["transition_days"],
                    "transition_start": parsed.get("transition_start"),
                    "transition_end": parsed.get("transition_end"),
                    "confirmed": True,
                    "no_change": bool(parsed.get("no_change")),
                    "source_title": it["title"],
                    "source_url": it["link"],
                    "source_hash": it.get("source_hash", ""),
                }

    api_key = os.environ.get("GEMINI_API_KEY")
    usable = []
    for it in rss_items:
        if not (it.get("body") or it.get("desc")):
            continue
        if "[臺灣指數公司]" in it.get("title", ""):
            if target_info["id"] not in _TIP_TARGET_IDS or "日程表" in it["title"]:
                continue
            pub = it.get("pub") or ""
            if re.match(r"\d{4}-\d{2}-\d{2}", pub) and pub[:7] != f"{year:04d}-{month:02d}":
                continue
            alias = _INDEX_ALIASES.get(target_info["id"])
            key = alias or _norm_index_name(target_info["index_name"])
            if key not in re.sub(r"\s+", "", it.get("body") or ""):
                continue
        usable.append(it)

    if not api_key or not usable:
        log.info("AI 備援跳過：api_key=%s usable=%d", bool(api_key), len(usable))
        return None
    try:
        client = genai.Client(api_key=api_key)
    except Exception as e:
        log.warning("Gemini client 建立失敗: %s", e)
        return None

    news_text = "\n\n".join(
        f"[{i}] 標題：{it['title']} ({it['pub']})"
        + (f"\n內文與表格摘錄：\n{it['body']}" if it.get("body") else f"\n摘要：{it.get('desc', '')}")
        for i, it in enumerate(usable)
    )
    prompt = f"""
    判斷以下資料是否明確且官方已正式公告「{year}年{month}月 {target_info['code']}（{target_info['index_name']}）」的正式納入／刪除名單。
    規則：不可跨指數誤套、忽略候補名單、排除預測／預估、不編造。日期抓不到就填 null，不要推算。
    只回傳 JSON，不要其他文字:
    {{"confirmed": true/false, "source_index": 0, "added": ["股號 股名"], "removed": ["股號 股名"], "announce_date": "YYYY-MM-DD 或 null", "effective_date": "YYYY-MM-DD 或 null", "transition_days": 數字或 null}}
    資料：
    {news_text}
    """
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
    try:
        resp = client.models.generate_content(model=model, contents=prompt)
        raw = (resp.text or "").strip()
    except Exception as e:
        log.warning("Gemini 呼叫失敗 model=%s: %s", model, e)
        return None

    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        log.warning("Gemini 回傳非 JSON: %s", raw[:200])
        return None
    try:
        parsed = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        log.warning("Gemini JSON 解析失敗: %s", e)
        return None

    if not (isinstance(parsed, dict) and parsed.get("confirmed") is True):
        return None
    idx = parsed.get("source_index", -1)
    if not (isinstance(idx, int) and 0 <= idx < len(usable)):
        return None

    source_text = usable[idx]["title"] + usable[idx].get("desc", "") + usable[idx].get("body", "")

    def _verified(names):
        out = []
        for x in names or []:
            x = str(x).strip()
            code = CODE_RE.search(x)
            if x and code and code.group(1) in source_text:
                out.append(x)
            elif x:
                log.info("AI 名單驗證不過，丟棄 %s", x)
        return out

    added, removed = _verified(parsed.get("added")), _verified(parsed.get("removed"))
    if not added and not removed:
        return None
    return {
        "added": added,
        "removed": removed,
        "announce_date": parsed.get("announce_date"),
        "effective_date": parsed.get("effective_date"),
        "effective_time": "13:30" if parsed.get("effective_date") else None,
        "transition_days": parsed.get("transition_days"),
        "transition_start": None,
        "transition_end": None,
        "confirmed": True,
        "no_change": False,
        "source_title": usable[idx]["title"],
        "source_url": usable[idx]["link"],
        "source_hash": usable[idx].get("source_hash", ""),
    }

def _annotate_cross_index_transfers(items):
    by_id = {it.get("id"): it for it in items if isinstance(it, dict)}
    it_50, it_51 = by_id.get("0050"), by_id.get("0051")
    if not (it_50 and it_51 and it_50.get("confirmed") and it_51.get("confirmed")):
        return

    def key(s):
        m = CODE_RE.search(str(s))
        return m.group(1) if m else str(s).strip()

    rem_50 = {key(x) for x in it_50.get("removed", [])}
    add_51 = {key(x) for x in it_51.get("added", [])}
    it_50["removed"] = [f"{x}（轉入 0051）" if key(x) in add_51 and "轉入 0051" not in x else x for x in it_50.get("removed", [])]
    it_51["added"] = [f"{x}（自 0050 轉入）" if key(x) in rem_50 and "自 0050 轉入" not in x else x for x in it_51.get("added", [])]

def _format_iso_md(iso_str):
    if not iso_str or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(iso_str)):
        return ""
    return f"{iso_str[5:7]}/{iso_str[8:10]}"

def _apply_official_dates_to_schedule(schedule_str, status_code, status_label, info, today):
    ann_iso = info.get("announce_date") or ""
    eff_iso = info.get("effective_date") or ""
    t_days = info.get("transition_days")
    t_start_iso = info.get("transition_start") or ""
    t_end_iso = info.get("transition_end") or ""

    ann_md = _format_iso_md(ann_iso)
    eff_md = _format_iso_md(eff_iso)
    t_start_md = _format_iso_md(t_start_iso)
    t_end_md = _format_iso_md(t_end_iso)

    if ann_md or eff_md:
        parts = []
        if ann_md:
            parts.append(f"公告 {ann_md}")
        if eff_md:
            parts.append(f"生效 {eff_md}")
        if t_start_md and t_end_md:
            parts.append(f"過渡期 {t_start_md}~{t_end_md}")
        elif t_days:
            parts.append(f"過渡期 {t_days} 交易日")
        schedule_str = " → ".join(parts)

    eff_dt = None
    if eff_iso:
        try:
            eff_dt = datetime.date.fromisoformat(eff_iso)
        except ValueError:
            eff_dt = None

    if eff_dt:
        if t_days and isinstance(t_days, int) and t_days > 0:
            _, calc_end = _get_next_n_trading_days_range(eff_dt, n=t_days)
            if today <= calc_end:
                status_code, status_label = "transition", "🔥 過渡期調整中"
            else:
                status_code, status_label = "effective", "✅ 已生效"
        elif today > eff_dt:
            status_code, status_label = "effective", "✅ 已生效"
        elif today == eff_dt:
            status_code, status_label = "transition", "🔥 今日生效"
        else:
            status_code, status_label = "announced", "📢 已公告待生效"
    elif ann_iso:
        status_code, status_label = "announced", "📢 已公告"

    return schedule_str, status_code, status_label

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

    known = ETF_KNOWN_SCHEDULE.get(tid, {})
    ann_iso, eff_iso = known.get("announce_date", ""), known.get("effective_date", "")
    if ann_iso.startswith(f"{year}-{month:02d}") and eff_iso:
        ann_dt = datetime.date.fromisoformat(ann_iso)
        eff_dt = datetime.date.fromisoformat(eff_iso)
        schedule_str = f"預計公告 {ann_dt.strftime('%m/%d')} → 生效 {eff_dt.strftime('%m/%d')}"
    else:
        schedule_str = f"預計 {month} 月中下旬公告 → 生效日依投信公告"
    status_code, status_label = ("effective", "✅ 已生效") if (year, month) < (today.year, today.month) else ("pending", "⏳ 待官方公告")
    return schedule_str, status_code, status_label

def _find_next_rebalance_hint(after_year, after_month):
    y, m = after_year, after_month
    for _ in range(1, 13):
        m += 1
        if m > 12:
            m, y = 1, y + 1
        matched = [t["code"] for t in ETF_TRACKED_TARGETS if m in t["months"]]
        if matched:
            return {"ym_label": f"{y} 年 {m} 月", "targets_str": "、".join(matched)}
    return {"ym_label": "下一季", "targets_str": "依官方公告"}

def build_etf_rebalance_data(existing_etf=None, force=False):
    existing_etf = existing_etf if isinstance(existing_etf, dict) else {}
    cache_ver_ok = existing_etf.get("cache_version") == ETF_CACHE_VERSION

    if not IS_MORNING_BRIEF and not force and cache_ver_ok and existing_etf.get("m1") and existing_etf.get("m2"):
        return existing_etf

    today = NOW.date()
    m1_y, m1_m = today.year, today.month
    m2_y, m2_m = (m1_y + 1, 1) if m1_m == 12 else (m1_y, m1_m + 1)

    confirmed_cache = existing_etf.get("confirmed_cache", {}) if cache_ver_ok else {}
    if not isinstance(confirmed_cache, dict):
        confirmed_cache = {}

    tip_official_items, ftse_batch_items = [], []
    if (IS_MORNING_BRIEF or force or not cache_ver_ok) and m1_m in (3, 6, 9, 12):
        tip_official_items = _fetch_tip_official_news_items(max_items=20, max_pages=6)
        ftse_batch_items = _fetch_google_news_rss(f"{m1_m}月 {FTSE_BATCH_QUERY}", max_items=15, debug_label="FTSE_BATCH")

    latest_tip_hashes = {it.get("source_hash", "") for it in tip_official_items if it.get("source_hash")}

    def build_month_block(year, month):
        ym_key = f"{year:04d}-{month:02d}"
        month_targets = [t for t in ETF_TRACKED_TARGETS if month in t["months"]]
        items = []
        for t in month_targets:
            cache_key = f"{ym_key}_{t['id']}"
            schedule_str, status_code, status_label = _get_target_schedule_and_status(t, year, month, today)

            announce_date = ""
            effective_date = ""
            transition_days = None
            transition_start = ""
            transition_end = ""
            no_change = False

            cached_entry = confirmed_cache.get(cache_key)
            cached_hash = cached_entry.get("source_hash", "") if isinstance(cached_entry, dict) else ""
            cache_still_valid = (
                isinstance(cached_entry, dict)
                and cached_entry.get("confirmed") is True
                and (not latest_tip_hashes or not cached_hash or cached_hash in latest_tip_hashes)
            )
            if cache_still_valid:
                added = list(cached_entry.get("added", []))
                removed = list(cached_entry.get("removed", []))
                source_title = cached_entry.get("source_title", "")
                source_url = cached_entry.get("source_url", "")
                announce_date = cached_entry.get("announce_date", "")
                effective_date = cached_entry.get("effective_date", "")
                transition_days = cached_entry.get("transition_days")
                transition_start = cached_entry.get("transition_start", "")
                transition_end = cached_entry.get("transition_end", "")
                no_change = bool(cached_entry.get("no_change"))
                confirmed = True
                schedule_str, status_code, status_label = _apply_official_dates_to_schedule(
                    schedule_str, status_code, status_label, cached_entry, today
                )
            else:
                added, removed, source_title, source_url, confirmed = [], [], "", "", False
                if (year, month) == (m1_y, m1_m) and (IS_MORNING_BRIEF or force or not cache_ver_ok):
                    single_items = _fetch_google_news_rss(f"{month}月 {t['query']}", max_items=12, debug_label=t["id"])
                    target_tip_items = _official_items_for_target(t, tip_official_items)
                    merged_items = _dedupe_rss_items(
                        [
                            target_tip_items,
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
                        source_hash = extracted.get("source_hash", "")
                        announce_date = extracted.get("announce_date") or ""
                        effective_date = extracted.get("effective_date") or ""
                        transition_days = extracted.get("transition_days")
                        transition_start = extracted.get("transition_start") or ""
                        transition_end = extracted.get("transition_end") or ""
                        no_change = bool(extracted.get("no_change"))
                        confirmed = True
                        schedule_str, status_code, status_label = _apply_official_dates_to_schedule(
                            schedule_str, status_code, status_label, extracted, today
                        )
                        confirmed_cache[cache_key] = {
                            "confirmed": True,
                            "no_change": no_change,
                            "added": added,
                            "removed": removed,
                            "announce_date": announce_date,
                            "effective_date": effective_date,
                            "transition_days": transition_days,
                            "transition_start": transition_start,
                            "transition_end": transition_end,
                            "source_title": source_title,
                            "source_url": source_url,
                            "source_hash": source_hash,
                            "cache_key": _cache_key(t, source_hash),
                            "locked_at": NOW.strftime("%Y/%m/%d")
                        }

            items.append({
                "id": t["id"],
                "code": t["code"],
                "index_name": t["index_name"],
                "category": t["category"],
                "schedule": schedule_str,
                "announce_date": announce_date,
                "effective_date": effective_date,
                "transition_days": transition_days,
                "transition_start": transition_start,
                "transition_end": transition_end,
                "status_code": status_code,
                "status_label": status_label,
                "confirmed": confirmed,
                "no_change": no_change,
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
        one_liner = f"{lead_str}強勢表態，電子權值與題材族群迎跳空攻勢" if is_bull else f"{lead_str}明顯回檔，開盤留意電子權值與跳空缺口防守"
        mover_sym = top_mover.get("symbol", "NVDA") if top_mover else "NVDA"
        mover_name = top_mover.get("name", "指標股") if top_mover else "指標股"
        mover_pct = float(top_mover.get("change_pct", 0.0)) if top_mover else 0.0
        tw_group = STOCK_TO_TW_GROUP.get(mover_sym, "台股電子權值與 AI 供應鏈")
        points = [
            {"title": f"{mover_name}領軍族群風向", "desc": f"{mover_name} ({mover_sym}) 單日波動 {mover_pct:+.2f}%，直接牽動{tw_group}表現。"},
            {"title": "夜盤抗跌與開盤力道", "desc": f"{tx_date}夜盤收 {tx_price:,} 點（{tx_diff:+d} 點 / {tx_pct:+.2f}%），觀察開盤後缺口支撐強弱。" if tx_is_valid else f"費半 {sox_pct:+.2f}%、那指 {ixic_pct:+.2f}%，留意開盤電子權值跳空壓力。"},
            {"title": "外資現貨順勢追價觀察", "desc": f"前日外資 {foreign_val:+.1f} 億、投信 {trust_val:+.1f} 億，觀察外資今日現貨是否順勢擴大買賣超。"}
        ]
        return {"one_liner": one_liner, "points": points}

    next_ev = upcoming_48h[0] if upcoming_48h else {"time": "近期", "title": "重要總經數據公布"}
    one_liner = f"美股區間震盪（那指{ixic_pct:+.2f}%），盤面聚焦內資籌碼與事件節奏"
    points = [
        {"title": "內資籌碼與融資風向", "desc": f"前日投信 {trust_val:+.1f} 億、外資 {foreign_val:+.1f} 億，上市融資 {twse_diff:+.1f} 億、上櫃 {tpex_diff:+.1f} 億，留意中小型股輪動。"},
        {"title": "重大事件前夕避險節奏", "desc": f"緊盯「{next_ev['time']} {next_ev['title'][:18]}」，事件揭曉前資金傾向控管部位、區間操作。"},
        {"title": "匯率與波動率防禦指標", "desc": f"台幣匯率 {twd_price}、VIX 變動 {vix_pct:+.2f}%，{tx_date}夜盤 {tx_diff:+d} 點，留意大型權值股穩盤力道。" if (twd_price and tx_is_valid) else f"台幣匯率 {twd_price}、VIX 變動 {vix_pct:+.2f}%，建議高出低進不盲目追高。"}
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

    clean_indices = [
        {"name": "台指期夜盤", "status": "最新夜盤數據尚未結算或維護中，請勿引用舊夜盤漲跌"}
        if ("台指期" in idx_item.get("name", "") and idx_item.get("is_stale")) else idx_item
        for idx_item in market_data.get("indices", [])
    ]

    if mode == "STYLE_1":
        style_instruction = f"""
        【當前啟用模式：風格 1 — 盤勢與族群連動派】（觸發條件：{', '.join(triggers)}）
- one_liner（22字內）：明確點出領漲或領跌指數／ADR 與台指期夜盤氣勢。
- points（3個重點，每個標題 4-7 字、內文 35 字內）：點名 {top_mover.get('name') if top_mover else '半導體龍頭'}、夜盤支撐壓力與外資追價。
        """
    else:
        style_instruction = f"""
        【當前啟用模式：風格 2 — 籌碼與事件避險派】
- one_liner（22字內）：點出美股震盪格局與內資／事件觀望重心。
- points（3個重點，每個標題 4-7 字、內文 35 字內）：分析內外資與融資、未來 48 小時事件（{json.dumps(upcoming_48h[:2], ensure_ascii=False)}）與匯率／VIX 防禦。
        """

    prompt = f"""
    你是一位專業的台股與美股戰情分析師。請根據以下最新數據產出繁體中文盤前摘要：
    {style_instruction}
    - 美股是否休市：{"是" if is_us_closed else "否"}
    - 指數：{json.dumps(clean_indices, ensure_ascii=False)}
    - 籌碼：{json.dumps(tw_chips, ensure_ascii=False)}
    - 【金額標示鐵則】外資金額只能用 institutional.foreign、投信用 institutional.trust、自營用 institutional.dealer、合計 institutional.total 必須寫「三大法人合計」，嚴禁把合計金額寫成外資（或任一單一法人）的金額。
    請嚴格回傳純 JSON（不要 markdown 標記）：
    {{"one_liner": "22字內", "points": [{{"title": "...", "desc": "..."}}, {{"title": "...", "desc": "..."}}, {{"title": "...", "desc": "..."}}]}}
    """

    for m_name in ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.5-flash-lite"]:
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
    if isinstance(obj, str):
        # 過濾抓取時編碼損壞產生的亂碼字元（U+FFFD）與控制字元，避免顯示 ��
        return re.sub(r"[\ufffd\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", obj)
    if isinstance(obj, float):
        return 0.0 if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {k: sanitize_json_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_json_obj(v) for v in obj]
    return obj

# ── 大盤多空儀表（2026-12-27 定案，獨立區塊，不影響其他分頁）──
def _dash_fmtqik():
    rows = []
    base = NOW.replace(day=1)
    for i in range(5, -1, -1):
        y = base.year + (base.month - 1 - i) // 12
        m = (base.month - 1 - i) % 12 + 1
        try:
            r = requests.get(
                f"https://www.twse.com.tw/rwd/zh/afterTrading/FMTQIK?response=json&date={y}{m:02d}01",
                headers=HEADERS, timeout=12).json()
            for row in r.get("data", []):
                rows.append(row)
        except Exception as e:
            print(f"dashboard FMTQIK {y}{m:02d} error: {e}")
    out = []
    for r in rows:
        try:
            out.append({"date": r[0], "amount": float(str(r[2]).replace(",", "")) / 1e8,
                        "close": float(str(r[4]).replace(",", ""))})
        except Exception:
            pass
    return out

def _dash_payload():
    try:
        r = requests.get("https://raw.githubusercontent.com/p10025582-crypto/taiwan-stock-linebot/main/charts/payload_cache.json",
                         headers=HEADERS, timeout=12).json()
        return r.get("text", "")
    except Exception as e:
        print(f"dashboard payload error: {e}")
        return ""

def _dash_nums(pattern, text):
    return [float(x.replace(",", "")) for x in re.findall(pattern, text)]

def get_market_dashboard(existing, us_market, tw_chips, mode):
    """mode: '盤前'（07:00）或 '盤後'（17:35觸發、標示17:40）。失敗沿用舊版。"""
    try:
        series = _dash_fmtqik()
        if len(series) < 65:
            raise ValueError(f"FMTQIK 資料不足 {len(series)}")
        closes = [s["close"] for s in series]
        amounts = [s["amount"] for s in series]
        last = closes[-1]; prev = closes[-2]
        chg_pct = (last / prev - 1) * 100
        def ma(n, end=None):
            end = end or len(closes)
            return sum(closes[end - n:end]) / n
        ma5, ma10, ma20, ma60 = ma(5), ma(10), ma(20), ma(60)
        slope20 = ma20 - ma(20, len(closes) - 5)
        slope60 = ma60 - ma(60, len(closes) - 5)
        bias5 = (last - ma5) / ma5 * 100
        high20, low20 = max(closes[-20:]), min(closes[-20:])
        deduct = closes[-20:-15]
        vol5 = sum(amounts[-5:]) / 5
        vol20 = sum(amounts[-20:]) / 20

        text = _dash_payload()
        inst5 = _dash_nums(r"法人:([+-]?[\d,]+\.?\d*)億", text)
        fx_rows = re.findall(r"匯率:([\d.]+) \((升|貶)([\d.]+)\)", text)
        short5 = _dash_nums(r"空單:([\d,]+)口", text)
        inst_total = (tw_chips.get("institutional") or {}).get("total")
        margin = tw_chips.get("margin") or {}

        idx = {i.get("symbol"): i for i in (us_market.get("indices") or [])}
        macro = {i.get("symbol"): i for i in (us_market.get("macro") or [])}
        dow = (idx.get("^DJI") or {}).get("change_pct")
        nas = (idx.get("^IXIC") or {}).get("change_pct")
        sox = (idx.get("^SOX") or {}).get("change_pct")
        night = next((i for i in (us_market.get("indices") or []) if "夜盤" in str(i.get("symbol", ""))), None)
        dxy = macro.get("DX-Y.NYB") or {}
        dxy_5d = None
        try:
            hist = yf.Ticker("DX-Y.NYB").history(period="10d")["Close"].dropna()
            if len(hist) >= 6:
                dxy_5d = float(hist.iloc[-1] / hist.iloc[-6] - 1) * 100
        except Exception as e:
            print(f"dashboard DXY error: {e}")

        lights = {}
        # 趨勢（4分）
        if last < ma20:
            lights["trend"] = ("green", -4, "月線之下")
        elif slope20 > 0 and ma5 > ma20:
            lights["trend"] = ("red", 4, "站上月線且上彎")
        else:
            lights["trend"] = ("yellow", 0, "站上月線未確認")
        # 國際（3分）；盤後版先中性
        if mode == "盤後":
            lights["intl"] = ("yellow", 0, "等今晚美股")
        elif sox is not None and sox > 0 and ((dow or 0) > 0 or (nas or 0) > 0):
            lights["intl"] = ("red", 3, "美股收紅")
        elif sox is not None and (sox < -1 or ((dow or 0) < 0 and (nas or 0) < 0 and sox < 0)):
            lights["intl"] = ("green", -3, "美股收黑")
        else:
            lights["intl"] = ("yellow", 0, "費半逆勢" if (sox or 0) < 0 else "漲跌互見")
        # 籌碼（1分）
        short_now = short5[0] if short5 else None
        short_prev = short5[1] if len(short5) > 1 else None
        if inst_total is not None and short_now is not None and short_prev is not None:
            if inst_total > 0 and short_now < short_prev:
                lights["chips"] = ("red", 1, "買超空單退")
            elif inst_total < 0 and short_now > short_prev:
                lights["chips"] = ("green", -1, "賣超空單增")
            else:
                lights["chips"] = ("yellow", 0, "買現貨空期貨" if inst_total > 0 else "方向不一致")
        else:
            lights["chips"] = ("yellow", 0, "資料待更新")
        # 匯率（1分）：台幣5日方向
        fx_now = float(fx_rows[0][0]) if fx_rows else None
        fx_5d_chg = None
        if len(fx_rows) >= 5:
            fx_5d_chg = float(fx_rows[4][0]) - fx_now  # 正=台幣升值
        if fx_5d_chg is not None and fx_5d_chg > 0.02:
            lights["fx"] = ("red", 1, "台幣5日升值")
        elif fx_5d_chg is not None and fx_5d_chg < -0.02 and (dxy_5d or 0) > 0:
            lights["fx"] = ("green", -1, "台幣貶美元強")
        else:
            lights["fx"] = ("yellow", 0, "匯率中性")
        # 量能（1分）
        if chg_pct > 0 and amounts[-1] > vol5:
            lights["volume"] = ("red", 1, "量價齊揚")
        elif chg_pct < 0 and amounts[-1] > vol5:
            lights["volume"] = ("green", -1, "量增下殺")
        else:
            lights["volume"] = ("yellow", 0, "量縮" + ("反彈" if chg_pct > 0 else "整理"))
        # 乖離（輔助，不給分）
        if bias5 > 3:
            lights["bias"] = ("green", 0, f"{bias5:+.2f}% 過熱")
        elif bias5 < -3:
            lights["bias"] = ("red", 0, f"{bias5:+.2f}% 跌深")
        else:
            lights["bias"] = ("yellow", 0, f"{bias5:+.2f}% 中性")

        score = sum(v[1] for v in lights.values())
        if score > 4:
            verdict, vcolor = "偏多", "red"
        elif score < -4:
            verdict, vcolor = "偏空", "green"
        else:
            verdict = "中性（偏多）" if score > 0 else ("中性（偏空）" if score < 0 else "中性")
            vcolor = "yellow"

        tw_date = series[-1]["date"]
        # 民國日期轉 MM/DD
        try:
            _, mm, dd = tw_date.split("/")
            tw_md = f"{int(mm)}/{int(dd)}"
        except Exception:
            tw_md = tw_date
        label = f"{NOW.strftime('%m/%d').lstrip('0')} {'07:00 盤前版' if mode == '盤前' else '17:40 盤後版'}・台股資料 {tw_md} 收盤"

        def n0(x):
            return f"{x:,.0f}"
        cards = []
        cards.append({"title": "📈 趨勢全貌", "lines": [
            f"加權 {n0(last)}（{chg_pct:+.2f}%）",
            f"MA5 {n0(ma5)}（差 {last-ma5:+,.0f}）・MA10 {n0(ma10)}（{'站上' if last>=ma10 else '跌破'}）・MA20 {n0(ma20)}（差 {last-ma20:+,.0f}）・MA60 {n0(ma60)}（差 {last-ma60:+,.0f}）",
            f"斜率：MA20 近5日 {slope20:+,.0f} {'上彎' if slope20>0 else '下彎'}・MA60 近5日 {slope60:+,.0f} {'上彎' if slope60>0 else '下彎'}",
            f"結構：近20日高 {n0(high20)}／低 {n0(low20)}；扣抵未來5日 {n0(min(deduct))}～{n0(max(deduct))}",
        ], "note": "站上 MA20 且 MA20 上彎、排列不空頭才轉紅燈；月線下為綠燈。"})
        if mode == "盤前":
            intl_lines = [f"道瓊 {dow:+.2f}%、那指 {nas:+.2f}%、費半 {sox:+.2f}%" if None not in (dow, nas, sox) else "美股資料待更新"]
            if night:
                intl_lines.append(f"台指期夜盤 {n0(night.get('price', 0))}（{night.get('diff_pts', 0):+,.0f} 點）")
            intl_note = "費半權重最高：費半漲且道瓊、那指至少一漲為紅燈；費半跌逾 1% 或三者全跌為綠燈。"
        else:
            intl_lines = ["今晚美股尚未開盤，台指期夜盤 15:00 開盤"]
            intl_note = "國際燈先中性，隔夜結果在明早 07:00 盤前版呈現。"
        cards.append({"title": "🌍 國際", "lines": intl_lines, "note": intl_note})
        chip_lines = []
        if inst_total is not None:
            avg = f"（近5日平均 {sum(inst5)/len(inst5):+.1f} 億）" if inst5 else ""
            chip_lines.append(f"三大法人 {inst_total:+.1f} 億{avg}")
        if short_now is not None:
            avg = f"（近5日平均 {sum(short5)/len(short5):,.0f} 口）" if short5 else ""
            chip_lines.append(f"外資台指期淨空單 {short_now:,.0f} 口{avg}")
        if inst5:
            chip_lines.append(f"法人近5日累計 {sum(inst5):+.1f} 億")
        cards.append({"title": "🏛️ 法人籌碼", "lines": chip_lines or ["資料待更新"],
                      "note": "法人買超＋空單減少為紅燈；賣超＋空單增加為綠燈；方向不一致為黃燈。"})
        fx_lines = []
        if fx_now is not None:
            fx_lines.append(f"台幣 {fx_now:.3f}" + (f"（5日累計{'升' if fx_5d_chg>0 else '貶'} {abs(fx_5d_chg):.3f}）" if fx_5d_chg is not None else ""))
        if dxy.get("price"):
            fx_lines.append(f"美元指數 {dxy['price']:.2f}" + (f"（近5日 {dxy_5d:+.2f}%）" if dxy_5d is not None else ""))
        cards.append({"title": "💱 匯率與美元指數", "lines": fx_lines or ["資料待更新"],
                      "note": "台幣升值伴隨外資匯入買股；台幣連續貶值＋美元指數轉強，匯率燈轉綠。"})
        cards.append({"title": "💰 量能與融資", "lines": [
            f"成交量 {n0(amounts[-1])} 億（含鉅額，近5日平均 {n0(vol5)} 億、近20日平均 {n0(vol20)} 億）",
            f"融資上市 {n0(margin.get('twse_balance', 0))} 億（{margin.get('twse_diff', 0):+.1f} 億，{margin.get('date', '')} 定版）",
        ], "note": "漲量增紅燈、跌量增綠燈、量縮黃燈。融資今晚 21:30 更新，明早盤前版換新定版。" if mode == "盤後" else "漲量增紅燈、跌量增綠燈、量縮黃燈。"})
        cards.append({"title": "📐 5MA 乖離（極短線輔助，不給分）", "lines": [f"{bias5:+.2f}%"],
                      "note": "中性區。>+3% 過熱、短線偏空；<-3% 跌深、短線偏多。", "aux": True})

        order = [("trend", "趨勢"), ("intl", "國際"), ("chips", "籌碼"),
                 ("fx", "匯率"), ("volume", "量能"), ("bias", "乖離")]
        light_list = [{"key": k, "name": name, "color": lights[k][0],
                       "score": lights[k][1], "note": lights[k][2],
                       "aux": k == "bias"} for k, name in order]

        history = list((existing or {}).get("history") or [])
        today_key = NOW.strftime("%Y-%m-%d")
        entry = {"date": today_key, "mode": mode, "score": score,
                 "close": round(last, 2),
                 "scores": {k: lights[k][1] for k, _ in order}}
        history = [h for h in history if not (h.get("date") == today_key and h.get("mode") == mode)]
        history.append(entry)
        history = history[-250:]

        return {"label": label, "mode": mode, "score": score,
                "verdict": verdict, "verdict_color": vcolor,
                "lights": light_list, "cards": cards, "history": history,
                "updated_at": NOW.strftime("%Y/%m/%d %H:%M")}
    except Exception as e:
        print(f"dashboard error（沿用舊版）: {e}")
        return existing or {}


def main():
    existing_data = {}
    if os.path.exists("data.json"):
        try:
            with open("data.json", "r", encoding="utf-8") as f:
                raw = f.read().replace(": NaN", ": 0").replace(":NaN", ":0")
                existing_data = json.loads(raw)
        except Exception as e:
            print(f"讀取舊 data.json 異常（將重建）: {e}")

    # 17:20 後的觸發（17:35 盤後同步）只更新產業資金流向泡泡圖，
    # 其餘區塊（含更新時間與一句話定調）原封不動。
    if NOW.hour * 60 + NOW.minute >= 17 * 60 + 20 and existing_data.get("us_market"):
        output = dict(existing_data)
        output["industry_flow"] = get_industry_flow(existing_data.get("industry_flow", {}))
        output["dashboard"] = get_market_dashboard(existing_data.get("dashboard", {}),
                                                   existing_data.get("us_market", {}),
                                                   existing_data.get("tw_chips", {}), "盤後")
        # ETF 公告多在盤後 17:00 出：17:35 班順手重查待公告標的，當晚就抓得到
        try:
            _etf = existing_data.get("etf_rebalance", {})
            _pending = any(i.get("status_code") == "pending"
                           for b in (_etf.get("m1", {}), _etf.get("m2", {}))
                           for i in b.get("items", []))
            if _pending and NOW.month in (3, 6, 9, 12):
                output["etf_rebalance"] = build_etf_rebalance_data(_etf, force=True)
        except Exception as e:
            print(f"17:35 ETF 重查失敗（沿用舊版）: {e}")
        # 小綾摘要怪內容自我修復（正常摘要下午不重抓）
        try:
            output["channel_brief"] = _to_traditional(
                generate_channel_brief(existing_data.get("channel_brief", {})))
        except Exception as e:
            print(f"17:35 小綾摘要修復失敗（沿用舊版）: {e}")
        output = sanitize_json_obj(output)
        with open("data.json", "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2, allow_nan=False)
        print("data.json 泡泡圖更新成功（其餘區塊未更動）！")
        return

    us_market = get_us_market(existing_data.get("us_market", {}))
    tw_chips = get_tw_chips(existing_data.get("tw_chips", {}))
    industry_flow = get_industry_flow(existing_data.get("industry_flow", {}))
    market_valuation = get_twse_market_valuation(existing_data.get("market_valuation", {}))
    etf_rebalance = build_etf_rebalance_data(existing_data.get("etf_rebalance", {}))
    calendar_weeks, upcoming_48h = build_dynamic_calendar_and_48h(
        existing_weeks=existing_data.get("calendar_weeks"),
        existing_48h=existing_data.get("upcoming_48h"),
        etf_rebalance=etf_rebalance
    )
    if IS_MORNING_BRIEF:
        dashboard = get_market_dashboard(existing_data.get("dashboard", {}), us_market, tw_chips, "盤前")
    else:
        dashboard = existing_data.get("dashboard", {})
    ai_brief = _to_traditional(generate_ai_brief(us_market, tw_chips, upcoming_48h, existing_brief=existing_data.get("ai_brief")))
    channel_brief = _to_traditional(generate_channel_brief(existing_data.get("channel_brief", {})))

    output = sanitize_json_obj({
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "version_label": "盤前早報版" if IS_MORNING_BRIEF else "盤後籌碼更新版",
        "us_market": us_market,
        "tw_chips": tw_chips,
        "industry_flow": industry_flow,
        "market_valuation": market_valuation,
        "ai_brief": ai_brief,
        "channel_brief": channel_brief,
        "upcoming_48h": upcoming_48h,
        "calendar_weeks": calendar_weeks,
        "etf_rebalance": etf_rebalance,
        "dashboard": dashboard
    })

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, allow_nan=False)
    print("data.json 更新成功！")

if __name__ == "__main__":
    main()
