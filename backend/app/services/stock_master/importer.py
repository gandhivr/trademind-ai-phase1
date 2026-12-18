import json
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional
import uuid
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.stock import Stock
from app.models.stock_sync import StockMasterSyncHistory
from app.schemas.stock import StockMasterImportSummary
from app.services.stock_master.models import AdapterResult, ParsedSecurity


class StockMasterImporter:
    """Ingestion engine for Indian Stock Market security masters (NSE + BSE)."""

    @classmethod
    async def ingest(
        cls,
        db: AsyncSession,
        adapter_result: AdapterResult,
        exchange: str,
        sync_mode: str = "FULL",
        dry_run: bool = False,
    ) -> StockMasterImportSummary:
        start_time = time.time()
        now = datetime.now(timezone.utc)
        effective_mode = "DRY_RUN" if dry_run else sync_mode

        # If adapter failed to yield valid rows and had errors
        if not adapter_result.securities and adapter_result.errors:
            duration = round(time.time() - start_time, 2)
            sync_log = StockMasterSyncHistory(
                exchange=exchange,
                source_name=adapter_result.source_name,
                source_url=adapter_result.source_url,
                file_name=adapter_result.file_name,
                file_checksum=adapter_result.file_checksum,
                sync_mode=effective_mode,
                status="FAILED",
                total_records=0,
                added_records=0,
                updated_records=0,
                unchanged_records=0,
                error_records=len(adapter_result.errors),
                duration_seconds=duration,
                error_summary="; ".join(adapter_result.errors[:10]),
            )
            if not dry_run:
                db.add(sync_log)
                await db.commit()

            return StockMasterImportSummary(
                sync_id=sync_log.id if not dry_run else None,
                exchange=exchange,
                source_name=adapter_result.source_name,
                file_name=adapter_result.file_name,
                file_checksum=adapter_result.file_checksum,
                sync_mode=effective_mode,
                status="FAILED",
                total_records=0,
                added_records=0,
                updated_records=0,
                unchanged_records=0,
                error_records=len(adapter_result.errors),
                duration_seconds=duration,
                errors=adapter_result.errors[:50],
            )

        # 1. Fetch existing stocks for this exchange and build lookup maps
        stmt = select(Stock).where(Stock.exchange == exchange.upper())
        res = await db.execute(stmt)
        existing_stocks_list = res.scalars().all()
        existing_map: Dict[str, Stock] = {s.symbol.upper(): s for s in existing_stocks_list}

        # Also fetch all stocks across the other exchange to enable cross-exchange ISIN linking
        isin_cross_stmt = select(Stock).where(Stock.isin.is_not(None))
        isin_res = await db.execute(isin_cross_stmt)
        all_isin_stocks = isin_res.scalars().all()
        isin_to_stock: Dict[str, List[Stock]] = {}
        for s in all_isin_stocks:
            if s.isin:
                isin_to_stock.setdefault(s.isin.upper(), []).append(s)

        added_count = 0
        updated_count = 0
        unchanged_count = 0
        error_count = adapter_result.invalid_count
        sample_added: List[str] = []
        sample_updated: List[str] = []
        seen_incoming_symbols = set()

        # 2. Process incoming parsed securities
        for sec in adapter_result.securities:
            symbol = sec.symbol.upper()
            seen_incoming_symbols.add(symbol)

            # Check cross-exchange ISIN matching
            cross_bse_code = sec.bse_scrip_code
            if not cross_bse_code and sec.isin and sec.isin.upper() in isin_to_stock:
                counterparts = isin_to_stock[sec.isin.upper()]
                for cp in counterparts:
                    if cp.exchange == "BSE" and cp.bse_scrip_code:
                        cross_bse_code = cp.bse_scrip_code
                        break

            if symbol in existing_map:
                existing = existing_map[symbol]
                has_changes = False

                if existing.name != sec.name:
                    existing.name = sec.name
                    has_changes = True
                if existing.company_name != sec.company_name:
                    existing.company_name = sec.company_name
                    has_changes = True
                if sec.isin and existing.isin != sec.isin:
                    existing.isin = sec.isin
                    has_changes = True
                if cross_bse_code and existing.bse_scrip_code != cross_bse_code:
                    existing.bse_scrip_code = cross_bse_code
                    has_changes = True
                if sec.series and existing.series != sec.series:
                    existing.series = sec.series
                    has_changes = True
                if existing.is_sme != sec.is_sme:
                    existing.is_sme = sec.is_sme
                    has_changes = True
                if existing.listing_status != sec.listing_status:
                    existing.listing_status = sec.listing_status
                    has_changes = True
                if existing.is_active != sec.is_active:
                    existing.is_active = sec.is_active
                    has_changes = True

                if has_changes:
                    updated_count += 1
                    if len(sample_updated) < 10:
                        sample_updated.append(symbol)
                    if not dry_run:
                        existing.last_verified_at = now
                        existing.source_name = sec.source_name
                else:
                    unchanged_count += 1
            else:
                # New security
                added_count += 1
                if len(sample_added) < 10:
                    sample_added.append(symbol)

                if not dry_run:
                    new_stock = Stock(
                        symbol=symbol,
                        name=sec.name,
                        company_name=sec.company_name,
                        exchange=sec.exchange.upper(),
                        isin=sec.isin,
                        bse_scrip_code=cross_bse_code,
                        series=sec.series,
                        security_type=sec.security_type,
                        sector=sec.sector,
                        industry=sec.industry,
                        listing_status=sec.listing_status,
                        is_active=sec.is_active,
                        is_sme=sec.is_sme,
                        is_sample_data=False,
                        source_name=sec.source_name,
                        source_updated_at=sec.source_updated_at or now,
                        last_verified_at=now,
                        # Live or sample figures remain null for pure security-master imports
                        demo_ltp=None,
                        prev_close=None,
                        fifty_two_week_high=None,
                        fifty_two_week_low=None,
                        market_cap=None,
                    )
                    db.add(new_stock)

        # 3. Handle missing securities in full synchronization (mark for REVIEW, never hard-delete)
        if sync_mode == "FULL" and not dry_run:
            for sym, stock in existing_map.items():
                if sym not in seen_incoming_symbols and stock.listing_status == "ACTIVE":
                    stock.listing_status = "REVIEW"

        duration = round(time.time() - start_time, 2)
        status_str = "COMPLETED"

        sync_log = None
        if not dry_run:
            await db.commit()

            sync_log = StockMasterSyncHistory(
                exchange=exchange.upper(),
                source_name=adapter_result.source_name,
                source_url=adapter_result.source_url,
                file_name=adapter_result.file_name,
                file_checksum=adapter_result.file_checksum,
                sync_mode=sync_mode,
                status=status_str,
                total_records=adapter_result.raw_count,
                added_records=added_count,
                updated_records=updated_count,
                unchanged_records=unchanged_count,
                error_records=error_count,
                duration_seconds=duration,
                error_summary="; ".join(adapter_result.errors[:10]) if adapter_result.errors else None,
                details_json=json.dumps({
                    "sample_added": sample_added,
                    "sample_updated": sample_updated,
                    "is_fallback": adapter_result.is_fallback,
                }),
            )
            db.add(sync_log)
            await db.commit()

        return StockMasterImportSummary(
            sync_id=sync_log.id if sync_log else None,
            exchange=exchange.upper(),
            source_name=adapter_result.source_name,
            file_name=adapter_result.file_name,
            file_checksum=adapter_result.file_checksum,
            sync_mode=effective_mode,
            status=status_str,
            total_records=adapter_result.raw_count,
            added_records=added_count,
            updated_records=updated_count,
            unchanged_records=unchanged_count,
            error_records=error_count,
            duration_seconds=duration,
            sample_added=sample_added,
            sample_updated=sample_updated,
            errors=adapter_result.errors[:50],
        )
