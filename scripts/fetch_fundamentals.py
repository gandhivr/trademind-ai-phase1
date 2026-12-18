"""Fetch company fundamentals + analyst consensus for popular NSE stocks and write them to JSON.

Runs on GitHub Actions (Yahoo Finance rejects the Render server's IP address). Every value is
copied as received: missing stays null, nothing is estimated. Output format matches
backend/app/services/fundamentals_service.py (parse_summary).
"""
import json
import sys
import time
from datetime import datetime, timezone

import yfinance as yf

SYMBOLS = [
    "COCHINSHIP", "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "BHARTIARTL", "SBIN",
    "ITC", "LT", "HINDUNILVR", "KOTAKBANK", "AXISBANK", "MARUTI", "SUNPHARMA", "TITAN",
    "BAJFINANCE", "ASIANPAINT", "WIPRO", "ONGC", "NTPC", "POWERGRID", "TATASTEEL", "HAL",
    "BEL", "MAZDOCK", "TATAMOTORS", "ADANIENT", "ZOMATO", "HCLTECH",
]


def num(v):
    return float(v) if isinstance(v, (int, float)) and v == v and abs(v) != float("inf") else None


def fetch(sym):
    t = yf.Ticker(f"{sym}.NS")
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


def main():
    out, failed = {}, []
    for sym in SYMBOLS:
        try:
            data = fetch(sym)
        except Exception as exc:  # keep going
            print(f"{sym}: error {type(exc).__name__}: {exc}")
            data = None
        if data:
            out[sym] = data
            print(f"{sym}: ok (PE {data['pe_trailing']}, ROE {data['return_on_equity']})")
        else:
            failed.append(sym)
            print(f"{sym}: no data")
        time.sleep(1.5)
    payload = {"generated_at": datetime.now(timezone.utc).isoformat(), "source": "Yahoo Finance via yfinance", "stocks": out}
    with open("fundamentals.json", "w") as fh:
        json.dump(payload, fh, indent=1)
    print(f"done: {len(out)} ok, {len(failed)} failed")
    if len(out) == 0:
        sys.exit(1)  # nothing fetched: do not overwrite good data


if __name__ == "__main__":
    main()
