"""Make sure the stock catalog holds every NSE and BSE listing.

The hosted database may only contain a handful of demo stocks, which made the AI refuse any
other symbol ("not found in the verified stock master catalog"). On startup, if the catalog
is small, import the bundled NSE and BSE master files in the background.
"""
import asyncio
import logging
import os

from sqlalchemy import func, select

from app.db.session import AsyncSessionLocal
from app.models.stock import Stock
from app.services.stock_master.bse_adapter import BseMasterAdapter
from app.services.stock_master.importer import StockMasterImporter
from app.services.stock_master.nse_adapter import NseMasterAdapter

logger = logging.getLogger(__name__)
MIN_EXPECTED = 1500
_DATA = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", "data"))


async def ensure_stock_catalog() -> None:
    try:
        async with AsyncSessionLocal() as session:
            count = (await session.execute(select(func.count()).select_from(Stock))).scalar_one()
        if count >= MIN_EXPECTED:
            logger.info("Stock catalog already complete (%s rows)", count)
            return
        logger.info("Stock catalog has %s rows; importing the full NSE and BSE masters", count)
        for exchange, adapter, fname in (
            ("NSE", NseMasterAdapter, "nse_equity_master.csv"),
            ("BSE", BseMasterAdapter, "bse_security_master.csv"),
        ):
            with open(os.path.join(_DATA, fname), "rb") as fh:
                content = fh.read()
            result = await adapter.fetch_and_parse(custom_content=content, file_name=fname)
            async with AsyncSessionLocal() as session:
                summary = await StockMasterImporter.ingest(db=session, adapter_result=result, exchange=exchange, sync_mode="FULL")
            logger.info("%s catalog import: added=%s updated=%s errors=%s", exchange, summary.added_records, summary.updated_records, summary.error_records)
            await asyncio.sleep(0)
    except Exception:
        logger.exception("Stock catalog bootstrap failed")
