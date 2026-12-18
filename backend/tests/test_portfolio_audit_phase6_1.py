import uuid
from decimal import Decimal
import pytest
from httpx import AsyncClient

from app.models.stock import Stock
from app.services.portfolio_service import PortfolioService
from app.schemas.portfolio import TransactionCreate


@pytest.mark.asyncio
async def test_10_independent_transaction_scenarios_and_ledger_truth(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    # Initialize Portfolio with initial capital ₹1,000,000.00
    create_res = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={
            "name": "Audit 10-Scenario Accounting Portfolio",
            "initial_virtual_balance": 1000000.00,
            "base_currency": "INR",
        },
    )
    assert create_res.status_code == 201
    p_id = create_res.json()["data"]["id"]

    # SCENARIO 1: Initial Purchase
    # Buy 10 shares of RELIANCE at ₹1,000.00 (Turnover = 10,000)
    tx1_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 10,
            "price": 1000.00,
            "brokerage": 0.0,
            "stt": 10.0,
            "stamp_duty": 1.5,
            "exchange_charges": 0.35,
            "sebi_charges": 0.01,
            "gst": 0.06,
        },
    )
    assert tx1_res.status_code == 201
    tx1 = tx1_res.json()["data"]
    # Net amount = -(10000 + 11.92) = -10011.92
    assert float(tx1["net_amount"]) == -10011.92

    # Check holding: 10 shares @ ₹1,000.00
    p1 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p1["holdings"][0]["quantity"] == 10
    assert float(p1["holdings"][0]["average_buy_price"]) == 1000.00
    assert float(p1["cash_balance"]) == 1000000.00 - 10011.92

    # SCENARIO 2: Multiple Purchases (WAC Recalculation)
    # Buy another 10 shares of RELIANCE at ₹2,000.00 (Turnover = 20,000)
    # Expected WAC = (10*1000 + 10*2000) / 20 = 30000 / 20 = ₹1,500.00
    tx2_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 10,
            "price": 2000.00,
            "brokerage": 0.0,
            "stt": 20.0,
            "stamp_duty": 3.0,
            "exchange_charges": 0.70,
            "sebi_charges": 0.02,
            "gst": 0.13,
        },
    )
    assert tx2_res.status_code == 201
    p2 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p2["holdings"][0]["quantity"] == 20
    assert float(p2["holdings"][0]["average_buy_price"]) == 1500.00

    # SCENARIO 3: Partial Exit at Profit
    # Sell 5 shares @ ₹2,500.00 (Turnover = 12,500)
    # Gross P&L = 5 * (2500 - 1500) = 5,000.00
    # Charges = 15.00 -> Net Realized P&L = 4,985.00
    tx3_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "SELL",
            "quantity": 5,
            "price": 2500.00,
            "brokerage": 0.0,
            "stt": 12.5,
            "stamp_duty": 0.0,
            "exchange_charges": 0.43,
            "sebi_charges": 0.01,
            "gst": 0.08,
        },
    )
    assert tx3_res.status_code == 201
    p3 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p3["holdings"][0]["quantity"] == 15
    # Remaining WAC MUST remain unchanged at ₹1,500.00
    assert float(p3["holdings"][0]["average_buy_price"]) == 1500.00
    assert float(p3["total_realized_pnl"]) > 4980.00

    # SCENARIO 4: Partial Exit at Loss
    # Sell 5 shares @ ₹1,000.00 (Turnover = 5,000)
    # Gross P&L = 5 * (1000 - 1500) = -2,500.00
    tx4_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "SELL",
            "quantity": 5,
            "price": 1000.00,
            "brokerage": 0.0,
            "stt": 5.0,
            "stamp_duty": 0.0,
            "exchange_charges": 0.17,
            "sebi_charges": 0.01,
            "gst": 0.03,
        },
    )
    assert tx4_res.status_code == 201
    p4 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p4["holdings"][0]["quantity"] == 10
    assert float(p4["holdings"][0]["average_buy_price"]) == 1500.00

    # SCENARIO 5: Complete Liquidation (Position Closure)
    # Sell remaining 10 shares @ ₹1,800.00
    tx5_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "SELL",
            "quantity": 10,
            "price": 1800.00,
        },
    )
    assert tx5_res.status_code == 201
    p5 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    # Holding must be liquidated and removed from active list
    assert len(p5["holdings"]) == 0

    # SCENARIO 6: Re-entry at Higher Price
    # Buy 20 shares @ ₹3,000.00
    tx6_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BUY",
            "quantity": 20,
            "price": 3000.00,
        },
    )
    assert tx6_res.status_code == 201
    p6 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p6["holdings"][0]["quantity"] == 20
    assert float(p6["holdings"][0]["average_buy_price"]) == 3000.00

    # SCENARIO 7: Dividend Credit
    # ₹15 per share on 20 shares = ₹300.00
    prev_cash = float(p6["cash_balance"])
    tx7_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "DIVIDEND",
            "quantity": 20,
            "price": 15.00,
        },
    )
    assert tx7_res.status_code == 201
    p7 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    # Cash balance credited by 300
    assert float(p7["cash_balance"]) == round(prev_cash + 300.00, 2)
    # Holding quantity and average price unchanged
    assert p7["holdings"][0]["quantity"] == 20
    assert float(p7["holdings"][0]["average_buy_price"]) == 3000.00

    # SCENARIO 8: Stock Split (1:2 ratio)
    # 20 shares @ ₹3,000.00 split 1:2 -> 40 shares @ ₹1,500.00
    tx8_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "SPLIT",
            "quantity": 20,
            "price": 2.0,  # 2:1 split multiplier
        },
    )
    assert tx8_res.status_code == 201
    p8 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p8["holdings"][0]["quantity"] == 40
    assert float(p8["holdings"][0]["average_buy_price"]) == 1500.00

    # SCENARIO 9: Bonus Issue (1:1 Bonus Shares)
    # Issuance of 40 bonus shares at zero cost -> 80 shares @ ₹750.00
    tx9_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "BONUS",
            "quantity": 40,
            "price": 0.0,
        },
    )
    assert tx9_res.status_code == 201
    p9 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p9["holdings"][0]["quantity"] == 80
    assert float(p9["holdings"][0]["average_buy_price"]) == 750.00

    # SCENARIO 10: Rights Issue Subscription
    # Subscribe to 20 rights shares @ ₹600.00
    # New Qty = 80 + 20 = 100 shares.
    # New Cost = (80 * 750) + (20 * 600) = 60,000 + 12,000 = 72,000
    # New WAC = 72,000 / 100 = ₹720.00
    tx10_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json={
            "symbol": "RELIANCE",
            "exchange": "NSE",
            "transaction_type": "RIGHTS",
            "quantity": 20,
            "price": 600.00,
        },
    )
    assert tx10_res.status_code == 201
    p10 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p10["holdings"][0]["quantity"] == 100
    assert float(p10["holdings"][0]["average_buy_price"]) == 720.00

    # SCENARIO 11: Transaction Reversal Audit
    # Reverse the Rights Issue transaction:
    # Restores holding to 80 shares @ ₹750.00 and credits cash back
    rights_tx_id = tx10_res.json()["data"]["id"]
    rev_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions/{rights_tx_id}/reverse",
        headers=headers,
        json={"reason": "Correction of duplicate rights application"},
    )
    assert rev_res.status_code == 200
    p11 = (await client.get(f"/api/v1/portfolio/{p_id}", headers=headers)).json()["data"]
    assert p11["holdings"][0]["quantity"] == 80
    assert float(p11["holdings"][0]["average_buy_price"]) == 750.00

    # SCENARIO 12: Ledger Verification as Single Source of Truth
    audit_res = await client.post(
        f"/api/v1/portfolio/{p_id}/audit-ledger",
        headers=headers,
    )
    assert audit_res.status_code == 200
    audit_data = audit_res.json()["data"]
    assert audit_data["is_consistent"] is True
    assert audit_data["status"] == "VERIFIED_CONSISTENT"
    assert float(audit_data["discrepancy_cash"]) <= 0.05


@pytest.mark.asyncio
async def test_duplicate_transaction_prevention(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}

    create_res = await client.post(
        "/api/v1/portfolio",
        headers=headers,
        json={"name": "Duplicate Prevention Portfolio", "initial_virtual_balance": 500000.00},
    )
    p_id = create_res.json()["data"]["id"]

    # 1. Idempotency Key / client_reference_id deduplication
    client_ref = "order_ref_" + str(uuid.uuid4())
    tx_payload = {
        "symbol": "TCS",
        "exchange": "NSE",
        "transaction_type": "BUY",
        "quantity": 10,
        "price": 2400.00,
        "client_reference_id": client_ref,
    }

    # First submission succeeds
    first_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json=tx_payload,
    )
    assert first_res.status_code == 201

    # Second submission with same client_reference_id MUST be rejected with 409
    dup_res = await client.post(
        f"/api/v1/portfolio/{p_id}/transactions",
        headers=headers,
        json=tx_payload,
    )
    assert dup_res.status_code == 409
    assert "duplicate transaction" in dup_res.json()["detail"].lower()

    # 2. Rapid double-click duplicate rejection (< 5 seconds)
    rapid_payload = {
        "symbol": "HDFCBANK",
        "exchange": "NSE",
        "transaction_type": "BUY",
        "quantity": 15,
        "price": 1400.00,
    }
    r1 = await client.post(f"/api/v1/portfolio/{p_id}/transactions", headers=headers, json=rapid_payload)
    assert r1.status_code == 201

    r2 = await client.post(f"/api/v1/portfolio/{p_id}/transactions", headers=headers, json=rapid_payload)
    assert r2.status_code == 409
    assert "duplicate transaction" in r2.json()["detail"].lower()
