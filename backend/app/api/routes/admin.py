import os
from typing import List, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.stock_sync import StockMasterSyncHistory
from app.models.user import User
from app.schemas.common import DataResponse
from app.schemas.stock import (
    StockMasterImportSummary,
    StockMasterPreviewResponse,
    StockMasterSyncRequest,
)
from app.services.auth_service import get_current_user
from app.services.stock_master.bse_adapter import BseMasterAdapter
from app.services.stock_master.importer import StockMasterImporter
from app.services.stock_master.nse_adapter import NseMasterAdapter

router = APIRouter(prefix="/admin/stock-master", tags=["Admin: Stock Master Management"])


async def get_current_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """RBAC Dependency: restricts route access strictly to ADMIN role."""
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrative privileges required to access this endpoint.",
        )
    return current_user


@router.post("/sync", response_model=DataResponse[List[StockMasterImportSummary]])
async def sync_stock_master(
    req: StockMasterSyncRequest,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Triggers download and synchronization of official NSE and BSE security masters."""
    summaries: List[StockMasterImportSummary] = []
    target_exchange = req.exchange.upper()

    if target_exchange in ["NSE", "ALL"]:
        nse_res = await NseMasterAdapter.fetch_and_parse()
        nse_summary = await StockMasterImporter.ingest(
            db=db,
            adapter_result=nse_res,
            exchange="NSE",
            sync_mode=req.sync_mode,
            dry_run=req.dry_run,
        )
        summaries.append(nse_summary)

    if target_exchange in ["BSE", "ALL"]:
        bse_res = await BseMasterAdapter.fetch_and_parse()
        bse_summary = await StockMasterImporter.ingest(
            db=db,
            adapter_result=bse_res,
            exchange="BSE",
            sync_mode=req.sync_mode,
            dry_run=req.dry_run,
        )
        summaries.append(bse_summary)

    mode_label = "Dry-run validation" if req.dry_run else "Synchronization"
    return DataResponse(
        success=True,
        data=summaries,
        message=f"{mode_label} completed for {target_exchange}.",
    )


@router.post("/import", response_model=DataResponse[StockMasterImportSummary])
async def import_custom_stock_file(
    file: UploadFile = File(..., description="Official security master file (.csv or .txt)"),
    exchange: str = Query(..., description="Target exchange: NSE or BSE"),
    dry_run: bool = Query(False, description="Dry run mode without DB modifications"),
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Uploads and ingests a manual exchange CSV security master file."""
    target_exchange = exchange.upper()
    if target_exchange not in ["NSE", "BSE"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exchange must be either 'NSE' or 'BSE'.",
        )

    # File type verification
    filename = file.filename or "uploaded_file.csv"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".csv", ".txt"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only CSV or plaintext TSV files are accepted.",
        )

    # 25 MB max file size restriction
    content = await file.read()
    if len(content) > 25 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File size exceeds maximum allowed limit of 25MB.",
        )

    if len(content) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    # Formula injection safeguard: check for formula execution prefix at start of lines
    if b"\n=cmd|" in content or b"\n+cmd|" in content or b"\n-cmd|" in content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File rejected due to unsafe formula injection patterns.",
        )

    if target_exchange == "NSE":
        adapter_result = await NseMasterAdapter.fetch_and_parse(custom_content=content, file_name=filename)
    else:
        adapter_result = await BseMasterAdapter.fetch_and_parse(custom_content=content, file_name=filename)

    summary = await StockMasterImporter.ingest(
        db=db,
        adapter_result=adapter_result,
        exchange=target_exchange,
        sync_mode="MANUAL",
        dry_run=dry_run,
    )

    return DataResponse(
        success=True,
        data=summary,
        message=f"Manual file import processed for {target_exchange}.",
    )


@router.get("/preview", response_model=DataResponse[StockMasterPreviewResponse])
async def preview_stock_master(
    exchange: str = Query("NSE", description="Exchange: NSE or BSE"),
    limit: int = Query(20, ge=1, le=50, description="Max rows to preview"),
    current_user: User = Depends(get_current_admin_user),
):
    """Previews the first N records from the exchange source without writing to the database."""
    target_exchange = exchange.upper()
    if target_exchange == "NSE":
        res = await NseMasterAdapter.fetch_and_parse()
    elif target_exchange == "BSE":
        res = await BseMasterAdapter.fetch_and_parse()
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Exchange must be 'NSE' or 'BSE'.",
        )

    sample = [
        {
            "symbol": s.symbol,
            "name": s.name,
            "isin": s.isin,
            "series": s.series,
            "is_sme": s.is_sme,
            "bse_scrip_code": s.bse_scrip_code,
            "listing_status": s.listing_status,
        }
        for s in res.securities[:limit]
    ]

    return DataResponse(
        success=True,
        data=StockMasterPreviewResponse(
            exchange=target_exchange,
            file_name=res.file_name or "unknown",
            total_detected_rows=res.valid_count,
            preview_rows=sample,
        ),
        message=f"Previewing first {len(sample)} detected rows from {target_exchange}.",
    )


@router.get("/import-history", response_model=DataResponse[List[StockMasterImportSummary]])
async def get_import_history(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves synchronization and ingestion history logs."""
    stmt = (
        select(StockMasterSyncHistory)
        .order_by(StockMasterSyncHistory.created_at.desc())
        .limit(limit)
    )
    res = await db.execute(stmt)
    logs = res.scalars().all()

    summaries = [
        StockMasterImportSummary(
            sync_id=l.id,
            exchange=l.exchange,
            source_name=l.source_name,
            file_name=l.file_name,
            file_checksum=l.file_checksum,
            sync_mode=l.sync_mode,
            status=l.status,
            total_records=l.total_records,
            added_records=l.added_records,
            updated_records=l.updated_records,
            unchanged_records=l.unchanged_records,
            error_records=l.error_records,
            duration_seconds=l.duration_seconds,
            sample_added=[],
            sample_updated=[],
            errors=[l.error_summary] if l.error_summary else [],
        )
        for l in logs
    ]

    return DataResponse(
        success=True,
        data=summaries,
        message=f"Retrieved {len(summaries)} sync history records.",
    )
