import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_stocks(client: AsyncClient):
    resp = await client.get("/api/v1/stocks?page=1&page_size=10")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["total"] > 0
    assert len(data["items"]) <= 10
    # Verify sample data flag is present
    assert data["items"][0]["is_sample_data"] is True


@pytest.mark.asyncio
async def test_filter_stocks_by_exchange(client: AsyncClient):
    resp = await client.get("/api/v1/stocks?exchange=BSE")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) > 0
    for stock in data["items"]:
        assert stock["exchange"] == "BSE"


@pytest.mark.asyncio
async def test_stock_search(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/search?q=RELIANCE")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert len(data["data"]) >= 1
    symbols = [s["symbol"] for s in data["data"]]
    assert "RELIANCE" in symbols or "500325" in symbols


@pytest.mark.asyncio
async def test_get_stock_by_symbol(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/TCS?exchange=NSE")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["symbol"] == "TCS"
    assert data["exchange"] == "NSE"
    assert data["sector"] == "Information Technology"
    assert float(data["demo_ltp"]) > 0


@pytest.mark.asyncio
async def test_stock_not_found(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/NONEXISTENT999?exchange=NSE")
    assert resp.status_code == 404
