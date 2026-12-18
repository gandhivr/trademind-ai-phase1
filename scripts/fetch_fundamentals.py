"""Fetch company fundamentals + analyst consensus for every NSE and BSE stock and write them to JSON.

Runs on GitHub Actions (Yahoo Finance rejects the Render server's IP address). Every value is
copied as received: missing stays null, nothing is estimated. Output format matches
backend/app/services/fundamentals_service.py (parse_summary).
"""
import json
import sys
import time
from datetime import datetime, timezone

try:
    import yfinance as yf
except ImportError:
    yf = None


def num(v):
    return float(v) if isinstance(v, (int, float)) and v == v and abs(v) != float("inf") else None


def fetch(ticker):
    t = yf.Ticker(ticker)
    info = t.info or {}
    if not info or num(info.get("currentPrice") or info.get("regularMarketPrice")) is None and not info.get("trailingPE"):
        return None
    current = num(info.get("currentPrice")) or num(info.get("regularMarketPrice"))
    target = num(info.get("targetMeanPrice"))
    next_earn = None
    try:
        cal = t.calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if dates:
            next_earn = str(dates[0])[:10]
    except Exception:
        pass
    return {
        "status": "AVAILABLE",
        "market_cap": num(info.get("marketCap")),
        "pe_trailing": num(info.get("trailingPE")),
        "pe_forward": num(info.get("forwardPE")),
        "price_to_book": num(info.get("priceToBook")),
        "peg_ratio": num(info.get("pegRatio")) or num(info.get("trailingPegRatio")),
        "dividend_yield": (num(info.get("dividendYield")) or 0) / 100 if num(info.get("dividendYield")) is not None else None,
        "beta": num(info.get("beta")),
        "profit_margin": num(info.get("profitMargins")),
        "operating_margin": num(info.get("operatingMargins")),
        "return_on_equity": num(info.get("returnOnEquity")),
        "revenue_growth": num(info.get("revenueGrowth")),
        "earnings_growth": num(info.get("earningsGrowth")),
        "debt_to_equity": num(info.get("debtToEquity")),
        "current_ratio": num(info.get("currentRatio")),
        "analyst_rating_mean": num(info.get("recommendationMean")),
        "analyst_rating_key": info.get("recommendationKey"),
        "analyst_count": num(info.get("numberOfAnalystOpinions")),
        "analyst_target_mean": target,
        "analyst_target_upside_pct": round((target / current - 1) * 100, 1) if target and current else None,
        "week52_high": num(info.get("fiftyTwoWeekHigh")),
        "week52_low": num(info.get("fiftyTwoWeekLow")),
        "next_earnings_date": next_earn,
    }


import csv
import os

NSE_CSV = "backend/data/nse_equity_master.csv"
BSE_CSV = "backend/data/bse_security_master.csv"


def build_targets():
    """Unique Yahoo tickers to fetch + the map from (exchange, symbol) -> ticker.

    A company listed on both exchanges (same ISIN) is fetched once, via NSE.
    """
    nse, nse_isin = {}, set()
    with open(NSE_CSV, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row = {k.strip(): (v or "").strip() for k, v in row.items()}
            sym = row.get("SYMBOL")
            if sym:
                nse[sym] = f"{sym}.NS"
                nse_isin.add(row.get("ISIN NUMBER"))
    isin_to_nse = {}
    with open(NSE_CSV, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            row = {k.strip(): (v or "").strip() for k, v in row.items()}
            isin_to_nse[row.get("ISIN NUMBER")] = row.get("SYMBOL")
    bse = {}
    with open(BSE_CSV, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            if (row.get("Status") or "").strip().lower() != "active":
                continue
            if (row.get("Instrument") or "Equity").strip().lower() != "equity":
                continue
            sid, code, isin = row["Security Id"].strip(), row["Security Code"].strip(), (row.get("ISIN No") or "").strip()
            if isin in isin_to_nse:
                bse[sid] = f"{isin_to_nse[isin]}.NS"  # same company: reuse NSE data
            else:
                bse[sid] = f"{code}.BO"
    return nse, bse


def cmd_shard(i, n):
    nse, bse = build_targets()
    tickers = sorted(set(nse.values()) | set(bse.values()))
    mine = tickers[i::n]
    out, failed = {}, 0
    for k, t in enumerate(mine):
        data = None
        for attempt in (0, 1):
            try:
                data = fetch(t)
                break
            except Exception as exc:
                if attempt == 0:
                    time.sleep(3)
                else:
                    print(f"{t}: error {type(exc).__name__}")
        if data:
            out[t] = data
        else:
            failed += 1
        if k % 50 == 0:
            print(f"shard {i}: {k}/{len(mine)} ok={len(out)} failed={failed}", flush=True)
        time.sleep(0.4)
    os.makedirs("parts", exist_ok=True)
    with open(f"parts/part_{i}.json", "w") as fh:
        json.dump(out, fh)
    print(f"shard {i} done: {len(out)} ok, {failed} failed of {len(mine)}")


def cmd_merge(parts_dir):
    nse, bse = build_targets()
    by_ticker = {}
    for name in sorted(os.listdir(parts_dir)):
        if name.endswith(".json"):
            with open(os.path.join(parts_dir, name)) as fh:
                by_ticker.update(json.load(fh))
    stocks = {}
    for sym, t in nse.items():
        if t in by_ticker:
            stocks[f"NSE:{sym}"] = by_ticker[t]
    for sid, t in bse.items():
        if t in by_ticker:
            stocks[f"BSE:{sid}"] = by_ticker[t]
    print(f"tickers fetched: {len(by_ticker)}; stock entries: {len(stocks)} (NSE {sum(k.startswith('NSE:') for k in stocks)}, BSE {sum(k.startswith('BSE:') for k in stocks)})")
    if len(stocks) < 500:
        sys.exit("too little data; refusing to overwrite the published file")
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "source": "Yahoo Finance via yfinance", "stocks": stocks}
    with open("fundamentals.json", "w") as fh:
        json.dump(payload, fh, separators=(",", ":"))


if __name__ == "__main__":
    if sys.argv[1] == "shard":
        cmd_shard(int(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == "merge":
        cmd_merge(sys.argv[2])
    elif sys.argv[1] == "count":
        a, b = build_targets()
        print(len(set(a.values()) | set(b.values())), len(a), len(b))
