import sqlite3
import json
from datetime import datetime

def audit_database():
    conn = sqlite3.connect("trademind.db")
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 1. Stocks count in master
    cursor.execute("SELECT exchange, count(*) FROM stocks GROUP BY exchange")
    stocks_by_exchange = {row[0]: row[1] for row in cursor.fetchall()}
    cursor.execute("SELECT count(*) FROM stocks")
    total_stocks = cursor.fetchone()[0]

    # 2. Market candles overall
    cursor.execute("SELECT count(*) FROM market_candles")
    total_candles = cursor.fetchone()[0]

    cursor.execute("SELECT distinct provider, data_status, is_adjusted FROM market_candles")
    candle_meta = [dict(row) for row in cursor.fetchall()]

    # Earliest and latest dates across all candles
    cursor.execute("SELECT MIN(candle_timestamp), MAX(candle_timestamp) FROM market_candles")
    earliest_date, latest_date = cursor.fetchone()

    # 3. Candles per stock
    cursor.execute("""
        SELECT 
            s.id,
            s.symbol,
            s.exchange,
            s.bse_scrip_code,
            s.isin,
            s.company_name,
            COUNT(c.id) as candle_count,
            MIN(c.candle_timestamp) as min_timestamp,
            MAX(c.candle_timestamp) as max_timestamp,
            c.provider,
            c.data_status,
            c.is_adjusted
        FROM stocks s
        LEFT JOIN market_candles c ON s.symbol = c.symbol AND s.exchange = c.exchange AND c.interval = '1d'
        GROUP BY s.id, s.symbol, s.exchange
        ORDER BY candle_count DESC, s.exchange, s.symbol
    """)
    stocks_coverage = []
    full_history = []
    partial_history = []
    insufficient_data = []

    for row in cursor.fetchall():
        cnt = row["candle_count"]
        cat = "FULL_HISTORY" if cnt >= 200 else ("PARTIAL_HISTORY" if cnt > 0 else "INSUFFICIENT_DATA")
        item = {
            "symbol": row["symbol"],
            "exchange": row["exchange"],
            "bse_scrip_code": row["bse_scrip_code"],
            "isin": row["isin"],
            "company_name": row["company_name"],
            "candle_count": cnt,
            "min_timestamp": row["min_timestamp"],
            "max_timestamp": row["max_timestamp"],
            "provider": row["provider"] or "N/A",
            "data_status": row["data_status"] or "UNAVAILABLE",
            "is_adjusted": bool(row["is_adjusted"]) if row["is_adjusted"] is not None else False,
            "category": cat
        }
        stocks_coverage.append(item)
        if cat == "FULL_HISTORY":
            full_history.append(item)
        elif cat == "PARTIAL_HISTORY":
            partial_history.append(item)
        else:
            insufficient_data.append(item)

    # 4. Check for duplicates in market_candles
    cursor.execute("""
        SELECT exchange, symbol, interval, candle_timestamp, count(*) as dup_count
        FROM market_candles
        GROUP BY exchange, symbol, interval, candle_timestamp
        HAVING dup_count > 1
    """)
    duplicates = [dict(row) for row in cursor.fetchall()]

    # 5. Check gaps and anomalies
    cursor.execute("SELECT count(*) FROM market_data_gaps")
    gap_count = cursor.fetchone()[0]

    cursor.execute("SELECT resolution_status, count(*) FROM market_data_gaps GROUP BY resolution_status")
    gaps_by_status = {row[0]: row[1] for row in cursor.fetchall()}

    cursor.execute("SELECT stock_id, provider, interval, missing_from, missing_to, resolution_notes FROM market_data_gaps LIMIT 10")
    sample_gaps = [dict(row) for row in cursor.fetchall()]

    # Threshold checks for symbols with at least 35, 60, 120, 200 daily candles
    count_gte_35 = sum(1 for s in stocks_coverage if s["candle_count"] >= 35)
    count_gte_60 = sum(1 for s in stocks_coverage if s["candle_count"] >= 60)
    count_gte_120 = sum(1 for s in stocks_coverage if s["candle_count"] >= 120)
    count_gte_200 = sum(1 for s in stocks_coverage if s["candle_count"] >= 200)

    report = {
        "audit_timestamp": datetime.now().isoformat(),
        "total_stocks_in_master": total_stocks,
        "stocks_by_exchange": stocks_by_exchange,
        "total_candles_stored": total_candles,
        "earliest_candle_date": earliest_date,
        "latest_candle_date": latest_date,
        "candle_meta": candle_meta,
        "threshold_summary": {
            "gte_35_candles": count_gte_35,
            "gte_60_candles": count_gte_60,
            "gte_120_candles": count_gte_120,
            "gte_200_candles": count_gte_200,
        },
        "coverage_classification": {
            "FULL_HISTORY_count": len(full_history),
            "PARTIAL_HISTORY_count": len(partial_history),
            "INSUFFICIENT_DATA_count": len(insufficient_data),
        },
        "duplicate_candles_count": len(duplicates),
        "logged_gaps_count": gap_count,
        "gaps_by_status": gaps_by_status,
        "sample_gaps": sample_gaps,
        "covered_instruments": [
            {
                "symbol": x["symbol"],
                "exchange": x["exchange"],
                "bse_scrip_code": x["bse_scrip_code"],
                "company_name": x["company_name"],
                "candle_count": x["candle_count"],
                "min_timestamp": x["min_timestamp"],
                "max_timestamp": x["max_timestamp"],
                "provider": x["provider"],
                "data_status": x["data_status"],
                "is_adjusted": x["is_adjusted"],
                "category": x["category"]
            }
            for x in (full_history + partial_history)
        ],
        "sample_insufficient_instruments": [
            {"symbol": x["symbol"], "exchange": x["exchange"], "bse_scrip_code": x["bse_scrip_code"], "name": x["company_name"]}
            for x in insufficient_data[:15]
        ]
    }

    with open("data_coverage_audit.json", "w") as f:
        json.dump(report, f, indent=2)

    print(f"Total Stocks in Master: {total_stocks}")
    print(f"  NSE: {stocks_by_exchange.get('NSE', 0)}")
    print(f"  BSE: {stocks_by_exchange.get('BSE', 0)}")
    print(f"Total Daily Candles Stored: {total_candles}")
    print(f"Date Range: {earliest_date} to {latest_date}")
    print(f"Candle Thresholds:")
    print(f"  >= 35 candles: {count_gte_35}")
    print(f"  >= 60 candles: {count_gte_60}")
    print(f"  >= 120 candles: {count_gte_120}")
    print(f"  >= 200 candles: {count_gte_200}")
    print(f"Classification:")
    print(f"  FULL_HISTORY (>=200 bars): {len(full_history)}")
    print(f"  PARTIAL_HISTORY (1-199 bars): {len(partial_history)}")
    print(f"  INSUFFICIENT_DATA (0 bars): {len(insufficient_data)}")
    print(f"Duplicate Candles: {len(duplicates)}")
    print(f"Market Data Gaps Logged: {gap_count} ({gaps_by_status})")
    print("\nCovered Instruments Detailed:")
    for inst in report["covered_instruments"]:
        print(f"  [{inst['category']}] {inst['exchange']}:{inst['symbol']:<12} (Scrip: {str(inst['bse_scrip_code']):<7}) | {inst['candle_count']:>4} bars | {inst['min_timestamp'][:10]} to {inst['max_timestamp'][:10]} | Prov: {inst['provider']} [{inst['data_status']}] Adj: {inst['is_adjusted']}")

if __name__ == "__main__":
    audit_database()


def check_bse_mapping():
    conn = sqlite3.connect("trademind.db")
    cursor = conn.cursor()
    cursor.execute("""
        SELECT symbol, bse_scrip_code, company_name, isin 
        FROM stocks 
        WHERE exchange = 'BSE' 
          AND (symbol IN ('500253', '500325', '532540', '500209', '500180', 'TCS', 'INFY', 'RELIANCE') 
               OR bse_scrip_code IN ('500253', '500325', '532540', '500209', '500180'))
    """)
    print("\n--- BSE MAPPINGS IN STOCKS TABLE ---")
    for row in cursor.fetchall():
        print(f"  Symbol: {row[0]:<12} | Scrip: {str(row[1]):<8} | ISIN: {str(row[3]):<14} | Name: {row[2]}")

if __name__ == "__main__":
    check_bse_mapping()
