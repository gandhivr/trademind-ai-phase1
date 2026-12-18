import uuid
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import DataResponse, MessageResponse
from app.schemas.watchlist import (
    WatchlistCreate,
    WatchlistItemAdd,
    WatchlistResponse,
)
from app.services.auth_service import get_current_user
from app.services.watchlist_service import WatchlistService

router = APIRouter(prefix="/watchlist", tags=["Watchlists"])


@router.get("", response_model=DataResponse[List[WatchlistResponse]])
async def get_watchlists(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves all watchlists for the currently authenticated user with strict isolation."""
    watchlists = await WatchlistService.get_user_watchlists(db=db, user_id=current_user.id)
    return DataResponse(
        success=True,
        data=watchlists,
    )


@router.post("", response_model=DataResponse[WatchlistResponse], status_code=status.HTTP_201_CREATED)
async def create_watchlist(
    req: WatchlistCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Creates a new user watchlist; validates unique name per user."""
    watchlist = await WatchlistService.create_watchlist(
        db=db, user_id=current_user.id, req=req
    )
    return DataResponse(
        success=True,
        data=watchlist,
        message=f"Watchlist '{watchlist.name}' created successfully.",
    )


@router.get("/{watchlist_id}", response_model=DataResponse[WatchlistResponse])
async def get_watchlist(
    watchlist_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetches a specific watchlist belonging to the user."""
    watchlist = await WatchlistService.get_watchlist_by_id(
        db=db, user_id=current_user.id, watchlist_id=watchlist_id
    )
    return DataResponse(
        success=True,
        data=watchlist,
    )


@router.delete("/{watchlist_id}", response_model=MessageResponse)
async def delete_watchlist(
    watchlist_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deletes a watchlist owned by the current user."""
    await WatchlistService.delete_watchlist(
        db=db, user_id=current_user.id, watchlist_id=watchlist_id
    )
    return MessageResponse(
        success=True,
        message="Watchlist deleted successfully.",
    )


@router.post("/{watchlist_id}/items", response_model=DataResponse[WatchlistResponse], status_code=status.HTTP_201_CREATED)
async def add_watchlist_item(
    watchlist_id: uuid.UUID,
    req: WatchlistItemAdd,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Adds a stock to a watchlist. Rejects duplicates."""
    watchlist = await WatchlistService.add_item_to_watchlist(
        db=db, user_id=current_user.id, watchlist_id=watchlist_id, req=req
    )
    return DataResponse(
        success=True,
        data=watchlist,
        message=f"Added {req.symbol.upper()} to watchlist.",
    )


@router.delete("/{watchlist_id}/items/{item_id}", response_model=MessageResponse)
async def remove_watchlist_item(
    watchlist_id: uuid.UUID,
    item_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Removes a stock item from a user's watchlist."""
    await WatchlistService.remove_item_from_watchlist(
        db=db, user_id=current_user.id, watchlist_id=watchlist_id, item_id=item_id
    )
    return MessageResponse(
        success=True,
        message="Stock removed from watchlist.",
    )
