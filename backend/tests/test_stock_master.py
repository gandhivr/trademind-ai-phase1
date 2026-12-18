import hashlib
from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.stock import Stock
from app.models.watchlist import Watchlist, WatchlistItem
from app.services.stock_master.bse_adapter import BseMasterAdapter
from app.services.stock_master.importer import StockMasterImporter
from app.services.stock_master.models import AdapterResult, ParsedSecurity
from app.services.stock_master.nse_adapter import NseMasterAdapter


# 1. NSE security file parsing
def test_nse_security_file_parsing():
    sample_csv = (
        "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT, ISIN NUMBER, FACE VALUE\n"
        "INFY,Infosys Limited,EQ,08-FEB-1995,5,1,INE009A01021,5\n"
        "TATAMOTORS,Tata Motors Limited,EQ,22-JUL-1998,2,1,INE155A01022,2\n"
    ).encode("utf-8")

    checksum = hashlib.sha256(sample_csv).hexdigest()
    res = NseMasterAdapter.parse_csv_content(
        content=sample_csv,
        source_name="TEST_NSE",
        source_url="http://test.nse",
        file_name="test_nse.csv",
        checksum=checksum,
    )

    assert res.valid_count == 2
    assert res.invalid_count == 0
    assert len(res.securities) == 2
    assert res.securities[0].symbol == "INFY"
    assert res.securities[0].exchange == "NSE"
    assert res.securities[0].isin == "INE009A01021"
    assert res.securities[0].is_sme is False


# 2. BSE security file parsing
def test_bse_security_file_parsing():
    sample_csv = (
        "Security Code,Security Id,Security Name,Status,Group,Face Value,ISIN No,Industry,Instrument\n"
        "500209,INFY,INFOSYS LTD.,Active,A,5,INE009A01021,Computers - Software,Equity\n"
        "500570,TATAMOTORS,TATA MOTORS LTD.,Active,A,2,INE155A01022,Commercial Vehicles,Equity\n"
    ).encode("utf-8")

    checksum = hashlib.sha256(sample_csv).hexdigest()
    res = BseMasterAdapter.parse_csv_content(
        content=sample_csv,
        source_name="TEST_BSE",
        source_url="http://test.bse",
        file_name="test_bse.csv",
        checksum=checksum,
    )

    assert res.valid_count == 2
    assert res.invalid_count == 0
    assert res.securities[0].symbol == "500209"
    assert res.securities[0].bse_scrip_code == "500209"
    assert res.securities[0].exchange == "BSE"
    assert res.securities[0].is_sme is False


# 3. Invalid file handling
def test_invalid_file_handling():
    # Empty file
    empty_res = NseMasterAdapter.parse_csv_content(b"", "TEST", None, "empty.csv", "")
    assert len(empty_res.errors) > 0
    assert empty_res.valid_count == 0

    # Corrupted / Missing mandatory columns
    corrupted_csv = "COL_A,COL_B,COL_C\n1,2,3\n".encode("utf-8")
    bad_res = NseMasterAdapter.parse_csv_content(corrupted_csv, "TEST", None, "bad.csv", "")
    assert len(bad_res.errors) > 0
    assert bad_res.valid_count == 0


# 4. Duplicate securities handling
def test_duplicate_securities():
    dup_csv = (
        "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT, ISIN NUMBER, FACE VALUE\n"
        "WIPRO,Wipro Limited,EQ,01-JAN-1995,2,1,INE075A01022,2\n"
        "WIPRO,Wipro Limited Duplicate,EQ,01-JAN-1995,2,1,INE075A01022,2\n"
    ).encode("utf-8")

    res = NseMasterAdapter.parse_csv_content(dup_csv, "TEST", None, "dup.csv", "chk")
    assert res.valid_count == 1
    assert res.invalid_count == 1
    assert any("Duplicate symbol" in err for err in res.errors)


# 5. ISIN matching across exchanges
@pytest.mark.asyncio
async def test_isin_matching(db_session: AsyncSession):
    # Ingest BSE stock with ISIN INE123456789
    bse_sec = ParsedSecurity(
        exchange="BSE",
        symbol="599999",
        name="Cross Match Industries",
        company_name="Cross Match Industries Ltd",
        isin="INE123456789",
        bse_scrip_code="599999",
    )
    bse_res = AdapterResult(source_name="TEST_BSE", source_url=None, file_name="bse.csv", file_checksum="1", securities=[bse_sec], raw_count=1, valid_count=1)
    await StockMasterImporter.ingest(db_session, bse_res, exchange="BSE", sync_mode="FULL")

    # Ingest NSE stock with same ISIN
    nse_sec = ParsedSecurity(
        exchange="NSE",
        symbol="CROSSMATCH",
        name="Cross Match Industries",
        company_name="Cross Match Industries Ltd",
        isin="INE123456789",
    )
    nse_res = AdapterResult(source_name="TEST_NSE", source_url=None, file_name="nse.csv", file_checksum="2", securities=[nse_sec], raw_count=1, valid_count=1)
    await StockMasterImporter.ingest(db_session, nse_res, exchange="NSE", sync_mode="FULL")

    # Verify that the NSE record now has bse_scrip_code cross-populated
    stmt = select(Stock).where(Stock.symbol == "CROSSMATCH", Stock.exchange == "NSE")
    res = await db_session.execute(stmt)
    stock = res.scalars().first()
    assert stock is not None
    assert stock.bse_scrip_code == "599999"


# 6. Same company listed on both exchanges
@pytest.mark.asyncio
async def test_same_company_listed_on_both_exchanges(db_session: AsyncSession):
    stmt_nse = select(Stock).where(Stock.symbol == "RELIANCE", Stock.exchange == "NSE")
    stmt_bse = select(Stock).where(Stock.symbol == "500325", Stock.exchange == "BSE")

    nse_stock = (await db_session.execute(stmt_nse)).scalars().first()
    bse_stock = (await db_session.execute(stmt_bse)).scalars().first()

    assert nse_stock is not None
    assert bse_stock is not None
    assert nse_stock.isin == bse_stock.isin == "INE002A01018"
    assert nse_stock.id != bse_stock.id


# 7. SME identification
def test_sme_identification():
    # NSE SME series SM
    sample_nse_sme = (
        "SYMBOL,NAME OF COMPANY, SERIES, DATE OF LISTING, PAID UP VALUE, MARKET LOT, ISIN NUMBER, FACE VALUE\n"
        "TECHKNOW,Techknow Green Solutions Ltd,SM,27-SEP-2023,10,1000,INE0P4A01014,10\n"
    ).encode("utf-8")
    nse_res = NseMasterAdapter.parse_csv_content(sample_nse_sme, "NSE", None, "nse.csv", "1")
    assert nse_res.valid_count == 1
    assert nse_res.securities[0].is_sme is True
    assert nse_res.securities[0].security_type == "SME_EQUITY"

    # BSE SME group M
    sample_bse_sme = (
        "Security Code,Security Id,Security Name,Status,Group,Face Value,ISIN No,Industry,Instrument\n"
        "543991,TECHKNOW,Techknow Green Solutions Ltd,Active,M,10,INE0P4A01014,Environmental Services,Equity\n"
    ).encode("utf-8")
    bse_res = BseMasterAdapter.parse_csv_content(sample_bse_sme, "BSE", None, "bse.csv", "2")
    assert bse_res.valid_count == 1
    assert bse_res.securities[0].is_sme is True
    assert bse_res.securities[0].security_type == "SME_EQUITY"


# 8. Incremental synchronization
@pytest.mark.asyncio
async def test_incremental_synchronization(db_session: AsyncSession):
    sec = ParsedSecurity(
        exchange="NSE",
        symbol="TESTINC",
        name="Initial Name Ltd",
        company_name="Initial Name Ltd",
        isin="INE999999999",
        series="EQ",
    )
    res1 = AdapterResult(source_name="TEST", source_url=None, file_name="f1.csv", file_checksum="1", securities=[sec], raw_count=1, valid_count=1)
    summary1 = await StockMasterImporter.ingest(db_session, res1, exchange="NSE", sync_mode="INCREMENTAL")
    assert summary1.added_records == 1

    # Second sync with updated name
    sec_updated = ParsedSecurity(
        exchange="NSE",
        symbol="TESTINC",
        name="Updated Corporate Name Ltd",
        company_name="Updated Corporate Name Ltd",
        isin="INE999999999",
        series="EQ",
    )
    res2 = AdapterResult(source_name="TEST", source_url=None, file_name="f2.csv", file_checksum="2", securities=[sec_updated], raw_count=1, valid_count=1)
    summary2 = await StockMasterImporter.ingest(db_session, res2, exchange="NSE", sync_mode="INCREMENTAL")
    assert summary2.added_records == 0
    assert summary2.updated_records == 1

    # Verify updated in database
    stmt = select(Stock).where(Stock.symbol == "TESTINC", Stock.exchange == "NSE")
    updated_stock = (await db_session.execute(stmt)).scalars().first()
    assert updated_stock.name == "Updated Corporate Name Ltd"


# 9. Dry-run import
@pytest.mark.asyncio
async def test_dry_run_import(db_session: AsyncSession):
    sec = ParsedSecurity(
        exchange="NSE",
        symbol="TESTDRYRUN",
        name="Dry Run Global Ltd",
        company_name="Dry Run Global Ltd",
        isin="INE888888888",
    )
    res = AdapterResult(source_name="TEST", source_url=None, file_name="f.csv", file_checksum="1", securities=[sec], raw_count=1, valid_count=1)
    summary = await StockMasterImporter.ingest(db_session, res, exchange="NSE", dry_run=True)

    assert summary.sync_mode == "DRY_RUN"
    assert summary.added_records == 1

    # Verify NOT in database
    stmt = select(Stock).where(Stock.symbol == "TESTDRYRUN")
    db_stock = (await db_session.execute(stmt)).scalars().first()
    assert db_stock is None


# 10. Failed import recovery
@pytest.mark.asyncio
async def test_failed_import_recovery(db_session: AsyncSession):
    res = AdapterResult(
        source_name="TEST_FAILED",
        source_url="http://corrupt.source",
        file_name="corrupt.csv",
        file_checksum=None,
        securities=[],
        errors=["File header missing mandatory fields."],
    )
    summary = await StockMasterImporter.ingest(db_session, res, exchange="NSE", dry_run=False)
    assert summary.status == "FAILED"
    assert summary.error_records > 0


# 11. Existing watchlist references remain valid
@pytest.mark.asyncio
async def test_existing_watchlist_references_remain_valid(db_session: AsyncSession):
    # Fetch existing Reliance stock
    stmt = select(Stock).where(Stock.symbol == "RELIANCE", Stock.exchange == "NSE")
    rel = (await db_session.execute(stmt)).scalars().first()

    # Create watchlist referencing Reliance
    wl_stmt = select(Watchlist).limit(1)
    wl = (await db_session.execute(wl_stmt)).scalars().first()

    item = WatchlistItem(watchlist_id=wl.id, stock_id=rel.id)
    db_session.add(item)
    await db_session.commit()

    # Re-run ingestion of Reliance
    sec = ParsedSecurity(
        exchange="NSE",
        symbol="RELIANCE",
        name="Reliance Industries Limited",
        company_name="Reliance Industries Limited",
        isin="INE002A01018",
    )
    res = AdapterResult(source_name="TEST", source_url=None, file_name="rel.csv", file_checksum="1", securities=[sec], raw_count=1, valid_count=1)
    await StockMasterImporter.ingest(db_session, res, exchange="NSE", sync_mode="INCREMENTAL")

    # Verify watchlist item still references Reliance without foreign key breakage
    item_stmt = select(WatchlistItem).where(WatchlistItem.stock_id == rel.id)
    verified_item = (await db_session.execute(item_stmt)).scalars().first()
    assert verified_item is not None
    assert verified_item.stock_id == rel.id


# 12. Search by company name
@pytest.mark.asyncio
async def test_search_by_company_name(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/search?q=Reliance")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1
    assert any("RELIANCE" in item["symbol"] or "Reliance" in item["name"] for item in data)


# 13. Search by NSE symbol
@pytest.mark.asyncio
async def test_search_by_nse_symbol(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/search?q=TCS")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1
    assert any(item["symbol"] == "TCS" for item in data)


# 14. Search by BSE scrip code
@pytest.mark.asyncio
async def test_search_by_bse_scrip_code(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/search?q=500325")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1
    assert any(item["symbol"] == "500325" or item.get("bse_scrip_code") == "500325" for item in data)


# 15. Search by ISIN and lookup by ISIN
@pytest.mark.asyncio
async def test_search_by_isin(client: AsyncClient):
    # Multi-field search
    resp = await client.get("/api/v1/stocks/search?q=INE002A01018")
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert len(data) >= 1

    # Exact ISIN lookup
    isin_resp = await client.get("/api/v1/stocks/by-isin/INE002A01018")
    assert isin_resp.status_code == 200
    isin_data = isin_resp.json()["data"]
    assert len(isin_data) >= 1
    assert any(item["exchange"] == "NSE" for item in isin_data)


# 16. Exchange filtering
@pytest.mark.asyncio
async def test_exchange_filtering(client: AsyncClient):
    nse_resp = await client.get("/api/v1/stocks?exchange=NSE")
    assert nse_resp.status_code == 200
    for item in nse_resp.json()["items"]:
        assert item["exchange"] == "NSE"

    bse_resp = await client.get("/api/v1/stocks?exchange=BSE")
    assert bse_resp.status_code == 200
    for item in bse_resp.json()["items"]:
        assert item["exchange"] == "BSE"


# 17. Pagination
@pytest.mark.asyncio
async def test_pagination(client: AsyncClient):
    resp = await client.get("/api/v1/stocks?page=1&page_size=3")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) == 3
    assert body["page"] == 1
    assert body["page_size"] == 3
    assert body["total_pages"] >= 1


# 18. Admin authorization
@pytest.mark.asyncio
async def test_admin_authorization(client: AsyncClient, admin_token: str):
    headers = {"Authorization": f"Bearer {admin_token}"}
    resp = await client.post(
        "/api/v1/admin/stock-master/sync",
        headers=headers,
        json={"exchange": "NSE", "sync_mode": "FULL", "dry_run": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True


# 19. User authorization rejected
@pytest.mark.asyncio
async def test_user_authorization_rejected(client: AsyncClient, auth_token: str):
    headers = {"Authorization": f"Bearer {auth_token}"}  # standard PRO/USER, not ADMIN
    resp = await client.post(
        "/api/v1/admin/stock-master/sync",
        headers=headers,
        json={"exchange": "NSE", "sync_mode": "FULL", "dry_run": True},
    )
    assert resp.status_code == 403


# 20. Import summary accuracy
@pytest.mark.asyncio
async def test_import_summary_accuracy(client: AsyncClient):
    resp = await client.get("/api/v1/stocks/summary")
    assert resp.status_code == 200
    summary = resp.json()["data"]
    assert summary["total_securities"] > 0
    assert summary["nse_count"] > 0
    assert summary["bse_count"] > 0
    assert summary["active_count"] > 0
    assert summary["unique_isins"] > 0
