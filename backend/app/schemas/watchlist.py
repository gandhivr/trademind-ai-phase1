import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict
from app.schemas.stock import StockResponse


class WatchlistCreate(BaseModel):
    name: str
    description: Optional[str] = None
    is_default: bool = False


class WatchlistItemAdd(BaseModel):
    symbol: str
    exchange: str = "NSE"
    notes: Optional[str] = None


class WatchlistItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    stock: StockResponse
    notes: Optional[str] = None
    created_at: datetime


class WatchlistResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: Optional[str] = None
    is_default: bool
    items_count: int
    items: List[WatchlistItemResponse]
    created_at: datetime
