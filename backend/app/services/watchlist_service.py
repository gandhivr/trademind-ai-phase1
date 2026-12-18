import uuid
from typing import List
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.models.stock import Stock
from app.models.watchlist import Watchlist, WatchlistItem
from app.schemas.watchlist import (
    WatchlistCreate,
    WatchlistItemAdd,
    WatchlistItemResponse,
    WatchlistResponse,
)
from app.services.stock_service import StockService


class WatchlistService:
    @staticmethod
    def _format_watchlist_response(wl: Watchlist) -> WatchlistResponse:
        items_resp = []
        for item in wl.items:
            stock_resp = StockService._compute_stock_metrics(item.stock)
            items_resp.append(
                WatchlistItemResponse(
                    id=item.id,
                    stock=stock_resp,
                    notes=item.notes,
                    created_at=item.created_at,
                )
            )

        return WatchlistResponse(
            id=wl.id,
            name=wl.name,
            description=wl.description,
            is_default=wl.is_default,
            items_count=len(items_resp),
            items=items_resp,
            created_at=wl.created_at,
        )

    @staticmethod
    async def get_user_watchlists(db: AsyncSession, user_id: uuid.UUID) -> List[WatchlistResponse]:
        """Retrieves all watchlists belonging strictly to the current user."""
        stmt = (
            select(Watchlist)
            .options(
                selectinload(Watchlist.items).selectinload(WatchlistItem.stock)
            )
            .where(Watchlist.user_id == user_id)
            .order_by(Watchlist.is_default.desc(), Watchlist.created_at.asc())
        )
        res = await db.execute(stmt)
        watchlists = res.scalars().all()
        return [WatchlistService._format_watchlist_response(wl) for wl in watchlists]

    @staticmethod
    async def create_watchlist(
        db: AsyncSession, user_id: uuid.UUID, req: WatchlistCreate
    ) -> WatchlistResponse:
        """Creates a new watchlist for the user; prevents duplicate names per user."""
        # Check duplicate name
        existing_stmt = select(Watchlist).where(
            Watchlist.user_id == user_id,
            Watchlist.name.ilike(req.name.strip()),
        )
        res = await db.execute(existing_stmt)
        if res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"A watchlist with name '{req.name.strip()}' already exists.",
            )

        # If marked as default, clear other default watchlists
        if req.is_default:
            clear_stmt = select(Watchlist).where(Watchlist.user_id == user_id, Watchlist.is_default.is_(True))
            clear_res = await db.execute(clear_stmt)
            for old_default in clear_res.scalars().all():
                old_default.is_default = False

        new_wl = Watchlist(
            user_id=user_id,
            name=req.name.strip(),
            description=req.description,
            is_default=req.is_default,
        )
        db.add(new_wl)
        await db.commit()
        await db.refresh(new_wl)

        # Reload with items relationship
        return await WatchlistService.get_watchlist_by_id(db, user_id, new_wl.id)

    @staticmethod
    async def get_watchlist_by_id(
        db: AsyncSession, user_id: uuid.UUID, watchlist_id: uuid.UUID
    ) -> WatchlistResponse:
        """Fetches a specific watchlist with strict user ownership verification."""
        stmt = (
            select(Watchlist)
            .options(
                selectinload(Watchlist.items).selectinload(WatchlistItem.stock)
            )
            .where(Watchlist.id == watchlist_id, Watchlist.user_id == user_id)
        )
        res = await db.execute(stmt)
        wl = res.scalars().first()

        if not wl:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found or you do not have permission to access it.",
            )

        return WatchlistService._format_watchlist_response(wl)

    @staticmethod
    async def delete_watchlist(
        db: AsyncSession, user_id: uuid.UUID, watchlist_id: uuid.UUID
    ) -> None:
        """Deletes a watchlist owned by the current user."""
        stmt = select(Watchlist).where(
            Watchlist.id == watchlist_id,
            Watchlist.user_id == user_id,
        )
        res = await db.execute(stmt)
        wl = res.scalars().first()

        if not wl:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found or you do not have permission to delete it.",
            )

        await db.delete(wl)
        await db.commit()

    @staticmethod
    async def add_item_to_watchlist(
        db: AsyncSession, user_id: uuid.UUID, watchlist_id: uuid.UUID, req: WatchlistItemAdd
    ) -> WatchlistResponse:
        """Adds a stock to a user's watchlist; verifies stock and prevents duplicates."""
        # 1. Verify watchlist ownership
        wl_stmt = select(Watchlist).where(
            Watchlist.id == watchlist_id,
            Watchlist.user_id == user_id,
        )
        wl_res = await db.execute(wl_stmt)
        watchlist = wl_res.scalars().first()
        if not watchlist:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist not found or access denied.",
            )

        # 2. Verify stock existence
        stock_stmt = select(Stock).where(
            Stock.symbol == req.symbol.upper(),
            Stock.exchange == req.exchange.upper(),
            Stock.is_active.is_(True),
        )
        stock_res = await db.execute(stock_stmt)
        stock = stock_res.scalars().first()
        if not stock:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stock '{req.symbol.upper()}' on {req.exchange.upper()} not found.",
            )

        # 3. Prevent duplicate watchlist item
        duplicate_stmt = select(WatchlistItem).where(
            WatchlistItem.watchlist_id == watchlist_id,
            WatchlistItem.stock_id == stock.id,
        )
        dup_res = await db.execute(duplicate_stmt)
        if dup_res.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock '{stock.symbol}' is already present in this watchlist.",
            )

        item = WatchlistItem(
            watchlist_id=watchlist_id,
            stock_id=stock.id,
            notes=req.notes,
        )
        db.add(item)
        await db.commit()

        return await WatchlistService.get_watchlist_by_id(db, user_id, watchlist_id)

    @staticmethod
    async def remove_item_from_watchlist(
        db: AsyncSession, user_id: uuid.UUID, watchlist_id: uuid.UUID, item_id: uuid.UUID
    ) -> None:
        """Removes a stock item from a user's watchlist."""
        # Verify ownership through join
        stmt = (
            select(WatchlistItem)
            .join(Watchlist, WatchlistItem.watchlist_id == Watchlist.id)
            .where(
                WatchlistItem.id == item_id,
                Watchlist.id == watchlist_id,
                Watchlist.user_id == user_id,
            )
        )
        res = await db.execute(stmt)
        item = res.scalars().first()

        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Watchlist item not found or access denied.",
            )

        await db.delete(item)
        await db.commit()
