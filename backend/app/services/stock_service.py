import math
from typing import List, Optional, Tuple
from decimal import Decimal
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.stock import Stock
from app.models.market_data import MarketCandle, MarketQuote
from app.models.stock_sync import StockMasterSyncHistory
from app.schemas.stock import StockResponse, StockSearchItem, StockSummaryResponse
from app.services.market_data.price_book import price_book

# A live price older than this is reported as DELAYED rather than LIVE.
_LIVE_MAX_AGE_SECONDS = 300


class StockService:
    @staticmethod
    def _live_price_fields(stock: Stock) -> dict:
        """Live price fields from the price book. Never falls back to seeded/fabricated prices:
        if there is no genuine quote, last_price is None and price_status is UNAVAILABLE."""
        entry = price_book.get(stock.exchange, stock.symbol)
        if entry is None and stock.bse_scrip_code:
            entry = price_book.get("BSE", stock.bse_scrip_code)
        if entry is None:
            return {
                "last_price": None,
                "price_status": "UNAVAILABLE",
                "price_timestamp": None,
                "price_provider": None,
                "prev_close": None,
                "change": None,
                "change_percent": None,
            }
        status_label = entry.data_status
        if status_label == "LIVE" and entry.age_seconds > _LIVE_MAX_AGE_SECONDS:
            status_label = "DELAYED"
        return {
            "last_price": round(entry.last_price, 2),
            "price_status": status_label,
            "price_timestamp": entry.timestamp,
            "price_provider": entry.provider,
            "prev_close": round(entry.previous_close, 2) if entry.previous_close else None,
            "change": round(entry.change, 2) if entry.change is not None else None,
            "change_percent": round(entry.change_percent, 2) if entry.change_percent is not None else None,
        }

    @staticmethod
    async def _load_live_prices(db: AsyncSession, stocks) -> None:
        await price_book.ensure_prices(db, [(s.exchange, s.symbol) for s in stocks])

    @staticmethod
    def _compute_stock_metrics(stock: Stock) -> StockResponse:
        """Builds the API representation of a stock with its LIVE price (or N/A)."""
        live = StockService._live_price_fields(stock)

        return StockResponse(
            id=stock.id,
            symbol=stock.symbol,
            name=stock.name,
            company_name=stock.company_name or stock.name,
            exchange=stock.exchange,
            sector=stock.sector,
            industry=stock.industry,
            isin=stock.isin,
            bse_scrip_code=stock.bse_scrip_code,
            series=stock.series,
            security_type=stock.security_type,
            listing_status=stock.listing_status,
            is_sme=stock.is_sme,
            is_active=stock.is_active,
            is_sample_data=stock.is_sample_data,
            source_name=stock.source_name,
            source_updated_at=stock.source_updated_at,
            last_verified_at=stock.last_verified_at,
            demo_ltp=stock.demo_ltp,
            **live,
            # Only stored values - never derived from a guessed price.
            fifty_two_week_high=stock.fifty_two_week_high,
            fifty_two_week_low=stock.fifty_two_week_low,
            market_cap=stock.market_cap,
            pe_ratio=stock.pe_ratio,
            pb_ratio=stock.pb_ratio,
        )

    @staticmethod
    async def get_stocks(
        db: AsyncSession,
        exchange: Optional[str] = None,
        sector: Optional[str] = None,
        listing_status: Optional[str] = None,
        is_sme: Optional[bool] = None,
        query_str: Optional[str] = None,
        sort_by: str = "symbol",
        order: str = "asc",
        page: int = 1,
        page_size: int = 20,
    ) -> Tuple[List[StockResponse], int, int]:
        """Lists stocks with pagination and rich filters across NSE and BSE."""
        query = select(Stock)

        if listing_status:
            query = query.where(Stock.listing_status == listing_status.upper())
        else:
            query = query.where(Stock.is_active.is_(True))

        if exchange:
            query = query.where(Stock.exchange == exchange.upper())
        if sector:
            query = query.where(Stock.sector.ilike(f"%{sector.strip()}%"))
        if is_sme is not None:
            query = query.where(Stock.is_sme.is_(is_sme))

        if query_str and query_str.strip():
            term = f"%{query_str.strip()}%"
            query = query.where(
                or_(
                    Stock.symbol.ilike(term),
                    Stock.name.ilike(term),
                    Stock.company_name.ilike(term),
                    Stock.isin.ilike(term),
                    Stock.bse_scrip_code.ilike(term),
                )
            )

        # Total count
        count_stmt = select(func.count()).select_from(query.subquery())
        count_res = await db.execute(count_stmt)
        total_items = count_res.scalar() or 0

        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 1
        offset = (page - 1) * page_size

        # Sorting
        sort_col = Stock.symbol
        if sort_by == "name":
            sort_col = Stock.name
        elif sort_by == "created_at":
            sort_col = Stock.created_at

        if order.lower() == "desc":
            query = query.order_by(sort_col.desc())
        else:
            query = query.order_by(sort_col.asc())

        paginated_query = query.offset(offset).limit(page_size)
        res = await db.execute(paginated_query)
        stocks = res.scalars().all()

        await StockService._load_live_prices(db, stocks)
        stock_responses = [StockService._compute_stock_metrics(s) for s in stocks]
        return stock_responses, total_items, total_pages

    @staticmethod
    async def get_stock_by_symbol(
        db: AsyncSession,
        symbol: str,
        exchange: Optional[str] = "NSE",
    ) -> StockResponse:
        """Fetches a single stock by symbol and exchange."""
        query = select(Stock).where(
            Stock.symbol == symbol.upper(),
            Stock.is_active.is_(True),
        )
        if exchange:
            query = query.where(Stock.exchange == exchange.upper())

        res = await db.execute(query)
        stock = res.scalars().first()

        if not stock:
            # Check if searched by BSE scrip code or cross exchange
            alt_query = select(Stock).where(
                or_(
                    Stock.bse_scrip_code == symbol,
                    Stock.symbol == symbol.upper(),
                ),
                Stock.is_active.is_(True),
            )
            alt_res = await db.execute(alt_query)
            stock = alt_res.scalars().first()

        if not stock:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stock with symbol '{symbol.upper()}' on exchange '{exchange}' was not found.",
            )

        await StockService._load_live_prices(db, [stock])
        return StockService._compute_stock_metrics(stock)

    @staticmethod
    async def get_stocks_by_isin(
        db: AsyncSession,
        isin: str,
    ) -> List[StockResponse]:
        """Fetches all exchange listings associated with an ISIN."""
        query = select(Stock).where(
            Stock.isin == isin.strip().upper(),
            Stock.is_active.is_(True),
        ).order_by(Stock.exchange.asc())

        res = await db.execute(query)
        stocks = res.scalars().all()

        if not stocks:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No active securities found for ISIN '{isin.strip().upper()}'.",
            )

        await StockService._load_live_prices(db, stocks)
        return [StockService._compute_stock_metrics(s) for s in stocks]

    @staticmethod
    async def search_stocks(
        db: AsyncSession,
        query_str: str,
        exchange: Optional[str] = None,
        limit: int = 15,
    ) -> List[StockSearchItem]:
        """Fast autocomplete and multi-field search across company name, NSE symbol, BSE code, and ISIN."""
        search_term = f"%{query_str.strip()}%"
        exact_term = query_str.strip().upper()

        query = select(Stock).where(
            Stock.is_active.is_(True),
            or_(
                Stock.symbol.ilike(search_term),
                Stock.name.ilike(search_term),
                Stock.company_name.ilike(search_term),
                Stock.isin.ilike(search_term),
                Stock.bse_scrip_code.ilike(search_term),
            ),
        )

        if exchange:
            query = query.where(Stock.exchange == exchange.upper())

        # Prioritize exact symbol matches first
        query = query.order_by(
            (Stock.symbol == exact_term).desc(),
            (Stock.bse_scrip_code == exact_term).desc(),
            Stock.symbol.asc(),
        ).limit(limit)

        res = await db.execute(query)
        stocks = res.scalars().all()

        # Live exchange prices for every result (concurrent, cached). Previously this used the
        # static demo_ltp seed / hard-coded BASE_PRICES table / stale candles, which is why
        # some stocks looked right and others were completely wrong.
        await StockService._load_live_prices(db, stocks)

        search_results = []
        for s in stocks:
            live = StockService._live_price_fields(s)
            search_results.append(
                StockSearchItem(
                    id=s.id,
                    symbol=s.symbol,
                    name=s.name,
                    company_name=s.company_name or s.name,
                    exchange=s.exchange,
                    bse_scrip_code=s.bse_scrip_code,
                    isin=s.isin,
                    series=s.series,
                    sector=s.sector,
                    is_sme=s.is_sme,
                    listing_status=s.listing_status,
                    last_price=live["last_price"],
                    price_status=live["price_status"],
                    price_timestamp=live["price_timestamp"],
                    prev_close=live["prev_close"],
                    change=live["change"],
                    change_percent=live["change_percent"],
                    demo_ltp=s.demo_ltp,
                )
            )

        return search_results

    @staticmethod
    async def get_summary(db: AsyncSession) -> StockSummaryResponse:
        """Computes system-wide security counts, breakdown by exchange, and data freshness."""
        total_stmt = select(func.count(Stock.id))
        nse_stmt = select(func.count(Stock.id)).where(Stock.exchange == "NSE")
        bse_stmt = select(func.count(Stock.id)).where(Stock.exchange == "BSE")
        active_stmt = select(func.count(Stock.id)).where(Stock.is_active.is_(True))
        sme_stmt = select(func.count(Stock.id)).where(Stock.is_sme.is_(True))
        unique_isin_stmt = select(func.count(func.distinct(Stock.isin))).where(Stock.isin.is_not(None))

        total_count = (await db.execute(total_stmt)).scalar() or 0
        nse_count = (await db.execute(nse_stmt)).scalar() or 0
        bse_count = (await db.execute(bse_stmt)).scalar() or 0
        active_count = (await db.execute(active_stmt)).scalar() or 0
        sme_count = (await db.execute(sme_stmt)).scalar() or 0
        unique_isins = (await db.execute(unique_isin_stmt)).scalar() or 0

        # Last sync history record
        last_sync_stmt = (
            select(StockMasterSyncHistory)
            .order_by(StockMasterSyncHistory.created_at.desc())
            .limit(1)
        )
        last_sync = (await db.execute(last_sync_stmt)).scalars().first()

        return StockSummaryResponse(
            total_securities=total_count,
            nse_count=nse_count,
            bse_count=bse_count,
            active_count=active_count,
            sme_count=sme_count,
            unique_isins=unique_isins,
            last_sync_time=last_sync.created_at if last_sync else None,
            last_source=last_sync.source_name if last_sync else None,
        )
