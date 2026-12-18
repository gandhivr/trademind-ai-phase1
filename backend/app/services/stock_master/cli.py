import argparse
import asyncio
import os
import sys
from app.db.session import AsyncSessionLocal, async_engine
from app.models.base import Base
import app.models  # ensure models are registered
from app.services.stock_master.bse_adapter import BseMasterAdapter
from app.services.stock_master.importer import StockMasterImporter
from app.services.stock_master.nse_adapter import NseMasterAdapter


async def run_import(
    exchange: str,
    file_path: str = None,
    sync_mode: str = "FULL",
    dry_run: bool = False,
):
    print(f"=== TradeMind AI: Indian Stock Master Ingestion ===")
    print(f"Exchange: {exchange} | Mode: {sync_mode} | Dry Run: {dry_run}")

    # Ensure tables exist
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        if exchange in ["NSE", "ALL"]:
            print("\n[NSE] Fetching and parsing National Stock Exchange security master...")
            custom_content = None
            custom_name = None
            if file_path and exchange == "NSE":
                with open(file_path, "rb") as f:
                    custom_content = f.read()
                custom_name = os.path.basename(file_path)

            nse_res = await NseMasterAdapter.fetch_and_parse(custom_content=custom_content, file_name=custom_name)
            print(f"[NSE] Source: {nse_res.source_name} | Valid: {nse_res.valid_count} | Invalid: {nse_res.invalid_count} | Checksum: {nse_res.file_checksum[:12] if nse_res.file_checksum else 'N/A'}")

            summary = await StockMasterImporter.ingest(
                db=session,
                adapter_result=nse_res,
                exchange="NSE",
                sync_mode=sync_mode,
                dry_run=dry_run,
            )
            print(f"[NSE Ingestion Result]")
            print(f"  - Total Processed : {summary.total_records}")
            print(f"  - Added           : {summary.added_records}")
            print(f"  - Updated         : {summary.updated_records}")
            print(f"  - Unchanged       : {summary.unchanged_records}")
            print(f"  - Errors          : {summary.error_records}")
            print(f"  - Duration        : {summary.duration_seconds}s")
            print(f"  - Sample Added    : {', '.join(summary.sample_added[:5])}")

        if exchange in ["BSE", "ALL"]:
            print("\n[BSE] Fetching and parsing Bombay Stock Exchange security master...")
            custom_content = None
            custom_name = None
            if file_path and exchange == "BSE":
                with open(file_path, "rb") as f:
                    custom_content = f.read()
                custom_name = os.path.basename(file_path)

            bse_res = await BseMasterAdapter.fetch_and_parse(custom_content=custom_content, file_name=custom_name)
            print(f"[BSE] Source: {bse_res.source_name} | Valid: {bse_res.valid_count} | Invalid: {bse_res.invalid_count} | Checksum: {bse_res.file_checksum[:12] if bse_res.file_checksum else 'N/A'}")

            summary = await StockMasterImporter.ingest(
                db=session,
                adapter_result=bse_res,
                exchange="BSE",
                sync_mode=sync_mode,
                dry_run=dry_run,
            )
            print(f"[BSE Ingestion Result]")
            print(f"  - Total Processed : {summary.total_records}")
            print(f"  - Added           : {summary.added_records}")
            print(f"  - Updated         : {summary.updated_records}")
            print(f"  - Unchanged       : {summary.unchanged_records}")
            print(f"  - Errors          : {summary.error_records}")
            print(f"  - Duration        : {summary.duration_seconds}s")
            print(f"  - Sample Added    : {', '.join(summary.sample_added[:5])}")

    await async_engine.dispose()
    print("\nIngestion pipeline finished successfully.")


def main():
    parser = argparse.ArgumentParser(description="TradeMind AI - Stock Master Ingestion CLI")
    parser.add_argument("--exchange", choices=["NSE", "BSE", "ALL"], default="ALL", help="Target exchange")
    parser.add_argument("--file", type=str, default=None, help="Path to custom CSV file for manual import")
    parser.add_argument("--mode", choices=["FULL", "INCREMENTAL"], default="FULL", help="Synchronization mode")
    parser.add_argument("--dry-run", action="store_true", help="Perform validation without database write")

    args = parser.parse_args()
    asyncio.run(run_import(
        exchange=args.exchange,
        file_path=args.file,
        sync_mode=args.mode,
        dry_run=args.dry_run,
    ))


if __name__ == "__main__":
    main()
