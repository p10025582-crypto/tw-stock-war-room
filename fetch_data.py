import os
import re
import math
import json
import calendar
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

WEEKDAY_NAMES = ["週一", "週二", "週三", "週四", "週五", "週六", "週日"]

def is_valid_num(val):
    try:
        f = float(val)
        return not (math.isnan(f) or math.isinf(f))
    except:
        return False

def clean_num(val_str):
    try:
        f = float(str(val_str).replace(",", "").strip())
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

def get_tx_night_session():
    """抓取台灣期交所 (TAIFEX) 早上 05:00 收盤的台指期夜盤 (盤後交易時段) 收盤點數與漲跌幅"""
    for offset in range(0, 6):
        dt = NOW - datetime.timedelta(days=offset)
        if dt.weekday() in (6, 0):
            continue
        if offset == 0 and (NOW.hour < 5 or (NOW.hour == 5 and NOW.minute < 15)):
            continue

        query_date = dt.strftime("%Y/%m/%d")
        try:
            url = "https://www.taifex.com.tw/cht/3/futDailyMarketReport"
            payload = {
                "queryType": "2",
                "marketCode": "1",
                "commodity_id": "TX",
                "queryDate": query_date
            }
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
                                "symbol": "TXN · 05:00收盤",
                                "name": "台指期夜盤",
                                "price": round(close_p, 0),
                                "change_pct": round(pct, 2),
                                "diff_pts": round(diff_val, 0)
                            }
        except Exception as e:
            print(f"TAIFEX night session ({query_date}) error: {e}")

    return {
        "symbol": "TXN · 05:00收盤",
        "name": "台指期夜盤",
        "price": 0,
        "change_pct": 0.0
    }

def get_us_market(existing_us_market=None):
    """抓取美股四大指數、台指期夜盤、科技股、ADR 與宏觀指標（自動過濾 NaN）"""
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
        old_tx = next((x for x in old_indices if "台指期" in x.get("name", "") and is_valid_num(x.get("price"))), None)
        if old_tx:
            tx_night = old_tx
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

def is_third_wednesday(d):
    """判斷是否為每月第三個星期三（台指期/選擇權月結算日）"""
    return d.weekday() == 2 and (15 <= d.day <= 21)

def get_monthly_revenue_deadline(year, month):
    """計算當月上市櫃營收公布截止日（每月 10 號，遇假日順延至下一個上班日）"""
    d = datetime.date(year, month, 10)
    while d.weekday() >= 5:
        d += datetime.timedelta(days=1)
    return d

def build_dynamic_calendar_and_48h():
    """根據真實台灣系統日期，自動生成本週 (W1) 與下週 (W2) 財經行事曆 + 未來 48 小時倒數"""
    today_date = NOW.date()
    # 若為週日(6)，W1 從明天週一起算；否則 W1 為本週週一至週五
    if today_date.weekday() == 6:
        w1_monday = today_date + datetime.timedelta(days=1)
    else:
        w1_monday = today_date - datetime.timedelta(days=today_date.weekday())
    w2_monday = w1_monday + datetime.timedelta(days=7)

    # 預先計算相關月份的營收截止日
    rev_deadlines = {
        get_monthly_revenue_deadline(w1_monday.year, w1_monday.month),
        get_monthly_revenue_deadline(w2_monday.year, w2_monday.month)
    }

    def build_week(monday_dt, prefix_label):
        friday_dt = monday_dt + datetime.timedelta(days=4)
        week_label = f"{prefix_label} ({monday_dt.strftime('%m/%d')} - {friday_dt.strftime('%m/%d')})"
        days_list = []

        for i in range(5):
            d = monday_dt + datetime.timedelta(days=i)
            wd_name = WEEKDAY_NAMES[d.weekday()]
            md_str = d.strftime("%m/%d")
            events = []

            # 1. 週一：觀察週開盤與月營收起跑
            if d.weekday() == 0:
                if 1 <= d.day <= 8:
                    events.append({"time": "14:00", "type": "EARNINGS", "title": f"上市櫃 {d.month - 1 if d.month > 1 else 12} 月營收陸續公告", "hot": False})
                else:
                    events.append({"time": "09:00", "type": "MACRO", "title": "本週國際股市與台股開盤資金動向觀察", "hot": False})

            # 2. 週二：科技與產業法說觀察
            if d.weekday() == 1:
                events.append({"time": "14:30", "type": "EARNINGS", "title": "台股上市櫃法說會與法人籌碼調整", "hot": False})

            # 3. 週三：台股選擇權/期貨結算
            if d.weekday() == 2:
                if is_third_wednesday(d):
                    events.append({"time": "13:30", "type": "MACRO", "title": "🔥 台指期與選擇權月結算（留意尾盤波動）", "hot": True})
                else:
                    events.append({"time": "13:30", "type": "MACRO", "title": "台股週選擇權結算", "hot": False})

            # 4. 週四：美國初領失業金人數
            if d.weekday() == 3:
                events.append({"time": "21:30", "type": "MACRO", "title": "美國當週初領失業金人數", "hot": False})

            # 5. 週五：第一個週五通常為美國非農就業報告；或月底/季底指數調整
            if d.weekday() == 4:
                if d.day <= 7:
                    events.append({"time": "21:30", "type": "MACRO", "title": "🔥 美國非農就業報告 & 失業率（牽動降息預期）", "hot": True})
                else:
                    last_day = calendar.monthrange(d.year, d.month)[1]
                    if d.day >= last_day - 2 and d.month in (2, 5, 8, 11):
                        events.append({"time": "13:30", "type": "MACRO", "title": "🔥 MSCI 季度調整盤後生效（留意尾盤爆量）", "hot": True})
                    elif d.month in (3, 6, 9, 12) and 15 <= d.day <= 21:
                        events.append({"time": "21:30", "type": "MACRO", "title": "🔥 美股四巫日結算（美股期貨選擇權同步到期）", "hot": True})
                    else:
                        events.append({"time": "22:00", "type": "MACRO", "title": "美國密西根大學消費者信心指數 / 總經數據", "hot": False})

            # 6. 每月 10 號（或順延上班日）營收截止日
            if d in rev_deadlines:
                prev_m = d.month - 1 if d.month > 1 else 12
                events.append({"time": "17:00", "type": "EARNINGS", "title": f"🔥 上市櫃 {prev_m} 月營收公布最後截止日", "hot": True})

            days_list.append({
                "date": f"{wd_name} {md_str}",
                "md": md_str,
                "is_today": (d == today_date),
                "is_past": (d < today_date),
                "events": events
            })

        return {"week_label": week_label, "days": days_list}

    w1 = build_week(w1_monday, "本週重點時程 (W1)")
    w2 = build_week(w2_monday, "下週提前預警 (W2)")
    weeks = [w1, w2]

    # 自動從「今天」與「下一個交易日」抽出未來 48 小時重要事件倒數
    upcoming = []
    all_days = w1["days"] + w2["days"]
    future_days = [day for day in all_days if not day["is_past"]]
    for idx, day in enumerate(future_days[:2]):
        prefix = "今日" if day["is_today"] else ("明日" if idx == 1 and today_date.weekday() < 4 else day["date"])
        for ev in day["events"]:
            tag_name = "美台財報" if ev["type"] == "EARNINGS" else ("🔥 重點決戰" if ev["hot"] else "總經/結算")
            upcoming.append({
                "time": f"{prefix} {ev['time']}",
                "tag": tag_name,
                "title": ev["title"].replace("🔥 ", ""),
                "hot": ev["hot"]
            })

    # 若剛好週末或事件不足 3 筆，自動補齊下週前幾筆事件讓版面維持 3 格對齊
    if len(upcoming) < 3:
        for day in future_days[2:]:
            for ev in day["events"]:
                if len(upcoming) >= 3:
                    break
                upcoming.append({
                    "time": f"{day['date']} {ev['time']}",
                    "tag": "美台財報" if ev["type"] == "EARNINGS" else "總經/結算",
                    "title": ev["title"].replace("🔥 ", ""),
                    "hot": ev["hot"]
                })
            if len(upcoming) >= 3:
                break

    return weeks, upcoming[:3]

def build_rule_based_brief(market_data, tw_chips):
    """真實數據規則備援引擎"""
    indices = {x.get("symbol", ""): x for x in market_data.get("indices", [])}
    sox = indices.get("^SOX", {})
    ixic = indices.get("^IXIC", {})
    tx = next((x for x in market_data.get("indices", []) if "台指期" in x.get("name", "")), {})
    inst = tw_chips.get("institutional", {})
    margin = tw_chips.get("margin", {})

    sox_pct = sox.get("change_pct", 0.0)
    ixic_pct = ixic.get("change_pct", 0.0)
    tx_price = int(tx.get("price", 0))
    tx_diff = int(tx.get("diff_pts", 0))
    tx_pct = tx.get("change_pct", 0.0)
    foreign_val = inst.get("foreign", 0.0)
    trust_val = inst.get("trust", 0.0)
    tpex_diff = margin.get("tpex_diff", 0.0)

    if tx_diff > 50 and sox_pct > 0:
        one_liner = f"費半漲 {sox_pct:+.2f}%、夜盤漲 {tx_diff} 點，留意電子權值開盤攻勢"
    elif tx_diff < -50 and sox_pct < 0:
        one_liner = f"費半跌 {sox_pct:+.2f}%、夜盤跌 {abs(tx_diff)} 點，開盤留意回測支撐力道"
    elif tx_price > 0:
        one_liner = f"台指期夜盤收 {tx_price:,}（{tx_diff:+d}點），觀察外資現貨買賣動向"
    else:
        one_liner = f"費半 {sox_pct:+.2f}%、那指 {ixic_pct:+.2f}%，聚焦台股權值與法人籌碼"

    points = [
        {
            "title": "美股科技與費半表現",
            "desc": f"費城半導體收 {sox_pct:+.2f}%、那斯達克 {ixic_pct:+.2f}%，直接牽動今日台股半導體與電子權值表現。"
        },
        {
            "title": "台指期夜盤籌碼風向",
            "desc": f"台指期夜盤 05:00 收在 {tx_price:,} 點（{tx_diff:+d} 點 / {tx_pct:+.2f}%），反映隔夜資金對開盤預期。" if tx_price > 0 else "留意早盤期現貨價差變化與權值股開盤跳空幅度。"
        },
        {
            "title": "法人動向與櫃買融資",
            "desc": f"前日外資 {foreign_val:+.1f} 億、投信 {trust_val:+.1f} 億，上櫃融資增減 {tpex_diff:+.1f} 億，觀察中小型股延續性。"
        }
    ]
    return {"one_liner": one_liner, "points": points}

def generate_ai_brief(market_data, tw_chips):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return build_rule_based_brief(market_data, tw_chips)

    is_us_closed = market_data.get("market_status", {}).get("is_closed", False)
    client = genai.Client(api_key=api_key)
    prompt = f"""
    你是一位專業的台股與美股戰情分析師。請根據以下最新數據產出繁體中文盤前摘要（今日日期：{NOW.strftime('%Y/%m/%d')}）：
    - 美股是否休市：{"是（昨晚美股休市，今日聚焦台股自身資金與內資動向）" if is_us_closed else "否（正常交易）"}
    - 美股四大指數與台指期夜盤：{json.dumps(market_data.get('indices', []), ensure_ascii=False)}
    - 台灣 ADR：{json.dumps(market_data.get('adr', []), ensure_ascii=False)}
    - 台股最新籌碼：{json.dumps(tw_chips, ensure_ascii=False)}

    請嚴格回傳純 JSON 格式（不要包含 markdown 標記），包含兩個欄位：
    1. "one_liner": 不超過 22 字的今日一句話核心定調（可納入台指期夜盤表現）。
    2. "points": 包含 3 個物件的陣列，每個物件有 "title"（4-7字標題）與 "desc"（35字內對台股開盤、籌碼或族群的具體觀察）。
    """

    candidate_models = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-flash-latest",
        "gemini-2.5-pro"
    ]
    for m_name in candidate_models:
        try:
            response = client.models.generate_content(model=m_name, contents=prompt)
            text = response.text.strip().removeprefix("```json").removesuffix("```").strip()
            parsed = json.loads(text)
            if parsed.get("one_liner") and isinstance(parsed.get("points"), list) and len(parsed["points"]) > 0:
                print(f"AI 摘要生成成功（使用模型：{m_name}）")
                return parsed
        except Exception as e:
            print(f"模型 {m_name} 呼叫失敗: {e}")

    return build_rule_based_brief(market_data, tw_chips)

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
    ai_brief = generate_ai_brief(us_market, tw_chips)
    calendar_weeks, upcoming_48h = build_dynamic_calendar_and_48h()

    output = sanitize_json_obj({
        "updated_at": NOW.strftime("%Y/%m/%d %H:%M"),
        "version_label": "盤後籌碼更新版" if NOW.hour >= 15 else "盤前早報版",
        "us_market": us_market,
        "tw_chips": tw_chips,
        "ai_brief": ai_brief,
        "upcoming_48h": upcoming_48h,
        "calendar_weeks": calendar_weeks,
        "earnings_chain": existing_data.get("earnings_chain", [])
    })

    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2, allow_nan=False)
    print("data.json 更新成功！")

if __name__ == "__main__":
    main()
