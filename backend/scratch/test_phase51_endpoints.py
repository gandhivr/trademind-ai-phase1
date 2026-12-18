import httpx
import json

BASE_URL = "http://127.0.0.1:8000/api/v1"

def test_endpoints():
    with httpx.Client(base_url=BASE_URL, timeout=30.0) as client:
        # 1. Login to get token
        login_res = client.post("/auth/login", json={"email": "admin@trademind.ai", "password": "TradeMindAdmin2026!"})
        if login_res.status_code != 200:
            print("Login failed:", login_res.text)
            return
        token = login_res.json()["data"]["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("Login successful! Got token.")

        # 2. Check /ai/status
        res = client.get("/ai/status", headers=headers)
        print("\n=== 1. AI STATUS ===")
        print("Status Code:", res.status_code)
        print("Data:", json.dumps(res.json(), indent=2))

        # 3. Check /ai/data/coverage
        res = client.get("/ai/data/coverage", headers=headers)
        print("\n=== 2. DATA COVERAGE ===")
        print("Status Code:", res.status_code)
        cov = res.json()
        print(f"Total Candles: {cov.get('total_candles')}")
        print(f"Symbols Count: {cov.get('symbols_count')}")
        print(f"Total Gaps: {cov.get('total_gaps_logged')}")
        if cov.get('coverage'):
            print("Sample symbols in coverage:", [f"{c['exchange']}:{c['symbol']} ({c['candle_count']})" for c in cov['coverage'][:5]])

        # 4. Check /ai/transaction-costs/calculate
        res = client.post("/ai/transaction-costs/calculate", json={
            "entry_price": 1000.0,
            "exit_price": 1050.0,
            "quantity": 100,
            "trading_type": "DELIVERY",
            "exchange": "NSE"
        }, headers=headers)
        print("\n=== 3. TRANSACTION COSTS (DELIVERY) ===")
        print("Status Code:", res.status_code)
        print("Data:", json.dumps(res.json(), indent=2))

        # 5. Check /ai/prediction/NSE/RELIANCE
        res = client.get("/ai/prediction/NSE/RELIANCE?horizon=5d", headers=headers)
        print("\n=== 4. PREDICTION NSE/RELIANCE (5d) ===")
        print("Status Code:", res.status_code)
        pred = res.json()
        print(f"Symbol: {pred.get('symbol')}, Status: {pred.get('status')}")
        print(f"Direction: {pred.get('prediction', {}).get('direction')}")
        print(f"Confidence: {pred.get('prediction', {}).get('confidence')}")
        print(f"Reliability Status: {pred.get('prediction', {}).get('reliability_status')}")
        print(f"Disagreement: {pred.get('prediction', {}).get('model_disagreement')}")
        print(f"Meta Weights: {pred.get('prediction', {}).get('meta_weights')}")
        print(f"OOF Brier: {pred.get('prediction', {}).get('oof_brier_score')}, ECE: {pred.get('prediction', {}).get('oof_ece')}")
        print(f"Target Range: {pred.get('prediction', {}).get('target_range')}")

        # 6. Check /ai/models/comparison/NSE/RELIANCE
        res = client.get("/ai/models/comparison/NSE/RELIANCE?horizon=5d", headers=headers)
        print("\n=== 5. MODEL COMPARISON NSE/RELIANCE (5d) ===")
        print("Status Code:", res.status_code)
        comp = res.json()
        print(f"Horizon: {comp.get('horizon')}, Train Samples: {comp.get('train_samples')}, Test Samples: {comp.get('test_samples')}")
        print(f"Train Range: {comp.get('train_date_range')}, Test Range: {comp.get('test_date_range')}")
        print("Models evaluated:")
        for m in comp.get("models", []):
            print(f"  {m['model_name']}: Acc={m.get('accuracy')}, BalAcc={m.get('balanced_accuracy')}, F1={m.get('f1_weighted')}, Brier={m.get('brier_score')}, ECE={m.get('expected_calibration_error')}, DirAcc={m.get('directional_accuracy')}")

        # 7. Check /ai/backtests/run
        res = client.post("/ai/backtests/run", json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "strategy": "TREND_FOLLOWING",
            "trading_type": "DELIVERY",
            "initial_capital": 100000.0,
            "lookback_days": 365,
        }, headers=headers)
        print("\n=== 6. BACKTEST RUN (DELIVERY) ===")
        print("Status Code:", res.status_code)
        bt = res.json()
        print(f"Strategy: {bt.get('strategy_name')}")
        print(f"Trades Count: {bt.get('metrics', {}).get('total_trades')}")
        print(f"Total Return %: {bt.get('metrics', {}).get('total_return_percent')}")
        print(f"Buy & Hold Return %: {bt.get('metrics', {}).get('buy_and_hold_return_percent')}")
        print(f"Exposure %: {bt.get('metrics', {}).get('exposure_percent')}")
        print(f"Sharpe: {bt.get('metrics', {}).get('sharpe_ratio')}, Max DD: {bt.get('metrics', {}).get('max_drawdown_percent')}")
        print("Fee Breakdown:", json.dumps(bt.get("metrics", {}).get("fee_breakdown"), indent=2))

if __name__ == "__main__":
    test_endpoints()
