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

    # 計算美股應有的最新交易日（台灣時間週一/週日對應上週五，週六對應週五，其餘對應前一日）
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

                # 若日 K 延遲（早於應有交易日）或抓取失敗，改用 fast_info 補抓最新收盤價
                if (not fetched) or (category != "macro" and hist_last_dt and hist_last_dt < expected_us_date):
                    try:
                        fi = tk.fast_info
                        fi_last = float(getattr(fi, "last_price", 0) or 0)
                        fi_prev = float(getattr(fi, "previous_close", 0) or 0)
                        if is_valid_num(fi_last) and is_valid_num(fi_prev) and fi_last > 0 and fi_prev > 0:
                            # 只有當 fast_info 數值與舊日 K 不同，或原本沒抓到時才覆寫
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
