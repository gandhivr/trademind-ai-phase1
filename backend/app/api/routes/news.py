"""News Intelligence Endpoints (real headlines + transparent sentiment)."""
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.stock import Stock
from app.services.news_service import NewsService

router = APIRouter(prefix="/news", tags=["News Intelligence"])


@router.get("/market")
async def get_market_news(limit: int = Query(40, ge=1, le=100)):
    """Latest Indian market & economy headlines with sentiment scores."""
    return await NewsService.get_market_news(limit=limit)


@router.get("/stock/{exchange}/{symbol}")
async def get_stock_news(
    exchange: str,
    symbol: str,
    limit: int = Query(25, ge=1, le=60),
    db: AsyncSession = Depends(get_db),
):
    """Recent company-specific headlines with recency-weighted sentiment."""
    stock = (
        await db.execute(
            select(Stock).where(Stock.symbol == symbol.upper(), Stock.exchange == exchange.upper())
        )
    ).scalars().first()
    if stock is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stock not found.")
    return await NewsService.get_stock_news(stock.symbol, stock.company_name or stock.name, limit=limit)
