from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.schemas.common import DataResponse, PaginatedResponse
from app.schemas.stock import StockResponse, StockSearchItem, StockSummaryResponse
from app.services.stock_service import StockService

router = APIRouter(prefix="/stocks", tags=["Indian Stocks & Market Data"])


@router.get("", response_model=PaginatedResponse[StockResponse])
async def list_stocks(
    exchange: Optional[str] = Query(None, description="Exchange filter: NSE or BSE"),
    sector: Optional[str] = Query(None, description="Sector filter"),
    listing_status: Optional[str] = Query(None, description="Listing status filter: ACTIVE, SUSPENDED, DELISTED, REVIEW"),
    is_sme: Optional[bool] = Query(None, description="Filter for SME securities"),
    q: Optional[str] = Query(None, description="Keyword search in symbol, name, or ISIN"),
    sort_by: str = Query("symbol", description="Field to sort by: symbol, name, created_at"),
    order: str = Query("asc", description="Sort order: asc or desc"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: AsyncSession = Depends(get_db),
):
    """Lists Indian equities with exchange, sector, SME, and listing status filters and pagination."""
    items, total, total_pages = await StockService.get_stocks(
        db=db,
        exchange=exchange,
        sector=sector,
        listing_status=listing_status,
        is_sme=is_sme,
        query_str=q,
        sort_by=sort_by,
        order=order,
        page=page,
        page_size=page_size,
    )

    return PaginatedResponse(
        success=True,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        items=items,
    )


@router.get("/summary", response_model=DataResponse[StockSummaryResponse])
async def get_stocks_summary(
    db: AsyncSession = Depends(get_db),
):
    """Returns database-wide metrics on imported securities, exchange breakdown, and data freshness."""
    summary = await StockService.get_summary(db=db)
    return DataResponse(
        success=True,
        data=summary,
        message="Market security master summary retrieved successfully.",
    )


@router.get("/search", response_model=DataResponse[List[StockSearchItem]])
async def search_stocks(
    q: str = Query(..., min_length=1, description="Search by symbol, company name, BSE scrip code, or ISIN"),
    exchange: Optional[str] = Query(None, description="Optional exchange filter: NSE or BSE"),
    limit: int = Query(15, ge=1, le=50, description="Max results"),
    db: AsyncSession = Depends(get_db),
):
    """Fast multi-field autocomplete search across company names, NSE symbols, BSE scrip codes, and ISINs."""
    results = await StockService.search_stocks(
        db=db,
        query_str=q,
        exchange=exchange,
        limit=limit,
    )
    return DataResponse(
        success=True,
        data=results,
        message=f"Found {len(results)} matching instruments.",
    )


@router.get("/by-isin/{isin}", response_model=DataResponse[List[StockResponse]])
async def get_stocks_by_isin(
    isin: str,
    db: AsyncSession = Depends(get_db),
):
    """Fetches all exchange listings (NSE & BSE) associated with an ISIN."""
    stocks = await StockService.get_stocks_by_isin(
        db=db,
        isin=isin,
    )
    return DataResponse(
        success=True,
        data=stocks,
    )


@router.get("/{symbol}", response_model=DataResponse[StockResponse])
async def get_stock(
    symbol: str,
    exchange: Optional[str] = Query("NSE", description="Exchange: NSE or BSE"),
    db: AsyncSession = Depends(get_db),
):
    """Fetches details for a specific stock symbol or BSE scrip code."""
    stock = await StockService.get_stock_by_symbol(
        db=db,
        symbol=symbol,
        exchange=exchange,
    )
    return DataResponse(
        success=True,
        data=stock,
    )
