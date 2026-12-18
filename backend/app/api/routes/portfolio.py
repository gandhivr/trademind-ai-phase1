import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import DataResponse, MessageResponse
from app.schemas.portfolio import (
    HoldingCreate,
    HoldingUpdate,
    LedgerAuditResponse,
    PortfolioAllocationResponse,
    PortfolioCreate,
    PortfolioPerformanceResponse,
    PortfolioResponse,
    PortfolioUpdate,
    TransactionCreate,
    TransactionResponse,
    TransactionReverseRequest,
)
from app.services.auth_service import get_current_user
from app.services.portfolio_service import PortfolioService

router = APIRouter(prefix="/portfolio", tags=["Portfolio & Paper Trading"])


@router.get("", response_model=DataResponse[List[PortfolioResponse]])
async def get_portfolios(
    include_archived: bool = Query(default=False, description="Include archived portfolios"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves all portfolios owned by the authenticated user with real-time simulated P&L."""
    portfolios = await PortfolioService.get_user_portfolios(
        db=db, user_id=current_user.id, include_archived=include_archived
    )
    return DataResponse(
        success=True,
        data=portfolios,
    )


@router.post("", response_model=DataResponse[PortfolioResponse], status_code=status.HTTP_201_CREATED)
async def create_portfolio(
    req: PortfolioCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Creates a new virtual portfolio with customizable starting demo capital in INR."""
    portfolio = await PortfolioService.create_portfolio(
        db=db, user_id=current_user.id, req=req
    )
    return DataResponse(
        success=True,
        data=portfolio,
        message=f"Portfolio '{portfolio.name}' created.",
    )


@router.get("/{portfolio_id}", response_model=DataResponse[PortfolioResponse])
async def get_portfolio(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetches a specific portfolio with all stock holdings and mark-to-market valuations."""
    portfolio = await PortfolioService.get_portfolio_by_id(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id
    )
    return DataResponse(
        success=True,
        data=portfolio,
    )


@router.put("/{portfolio_id}", response_model=DataResponse[PortfolioResponse])
async def update_portfolio(
    portfolio_id: uuid.UUID,
    req: PortfolioUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Updates the name or description of an existing portfolio."""
    portfolio = await PortfolioService.update_portfolio(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id, req=req
    )
    return DataResponse(
        success=True,
        data=portfolio,
        message="Portfolio details updated successfully.",
    )


@router.post("/{portfolio_id}/archive", response_model=DataResponse[PortfolioResponse])
async def archive_portfolio(
    portfolio_id: uuid.UUID,
    archive: bool = Query(default=True, description="True to archive, False to restore"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Archives or restores a portfolio. Archived portfolios reject new transactions."""
    portfolio = await PortfolioService.archive_portfolio(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id, archive=archive
    )
    action_str = "archived" if archive else "restored"
    return DataResponse(
        success=True,
        data=portfolio,
        message=f"Portfolio '{portfolio.name}' {action_str} successfully.",
    )


@router.delete("/{portfolio_id}", response_model=MessageResponse)
async def delete_portfolio(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Safely deletes a portfolio and cascades all associated transactions and holdings."""
    await PortfolioService.delete_portfolio(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id
    )
    return MessageResponse(
        success=True,
        message="Portfolio deleted successfully.",
    )


# -----------------------------------------------------------------------------
# Transactions
# -----------------------------------------------------------------------------
@router.post("/{portfolio_id}/transactions", response_model=DataResponse[TransactionResponse], status_code=status.HTTP_201_CREATED)
async def record_transaction(
    portfolio_id: uuid.UUID,
    req: TransactionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Records an immutable transaction (BUY, SELL, DIVIDEND, SPLIT, BONUS) with statutory fee accounting."""
    tx = await PortfolioService.record_transaction(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id, req=req
    )
    return DataResponse(
        success=True,
        data=tx,
        message=f"{req.transaction_type} of {req.quantity} shares of {req.symbol.upper()} recorded.",
    )


@router.get("/{portfolio_id}/transactions", response_model=DataResponse[List[TransactionResponse]])
async def get_portfolio_transactions(
    portfolio_id: uuid.UUID,
    symbol: Optional[str] = Query(default=None, description="Filter by stock symbol"),
    transaction_type: Optional[str] = Query(default=None, description="Filter by type (BUY, SELL, etc.)"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetches transaction history and audit trail for portfolio."""
    txs = await PortfolioService.get_portfolio_transactions(
        db=db,
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        symbol=symbol,
        tx_type=transaction_type,
        limit=limit,
        offset=offset,
    )
    return DataResponse(
        success=True,
        data=txs,
    )


@router.post("/{portfolio_id}/transactions/{transaction_id}/reverse", response_model=DataResponse[TransactionResponse])
async def reverse_transaction(
    portfolio_id: uuid.UUID,
    transaction_id: uuid.UUID,
    req: TransactionReverseRequest = TransactionReverseRequest(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Reverses an existing transaction, restoring cash, WAC, and realized P&L,
    and recording an immutable REVERSAL transaction in the audit ledger.
    """
    rev_tx = await PortfolioService.reverse_transaction(
        db=db,
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        transaction_id=transaction_id,
        reason=req.reason,
    )
    return DataResponse(
        success=True,
        data=rev_tx,
        message=f"Transaction {transaction_id} successfully reversed.",
    )


@router.post("/{portfolio_id}/audit-ledger", response_model=DataResponse[LedgerAuditResponse])
async def audit_portfolio_ledger(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Independently verifies that the transaction ledger matches current cash and holdings,
    proving the ledger is the single source of truth.
    """
    audit_res = await PortfolioService.audit_ledger(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id
    )
    return DataResponse(
        success=True,
        data=audit_res,
        message=audit_res.message,
    )


# -----------------------------------------------------------------------------
# Allocation & Performance
# -----------------------------------------------------------------------------
@router.get("/{portfolio_id}/allocation", response_model=DataResponse[PortfolioAllocationResponse])
async def get_portfolio_allocation(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Calculates asset breakdown by stock, sector, and exchange."""
    allocation = await PortfolioService.get_portfolio_allocation(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id
    )
    return DataResponse(
        success=True,
        data=allocation,
    )


@router.get("/{portfolio_id}/performance", response_model=DataResponse[PortfolioPerformanceResponse])
async def get_portfolio_performance(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves portfolio returns, daily P&L, and equity curve snapshots."""
    performance = await PortfolioService.get_portfolio_performance(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id
    )
    return DataResponse(
        success=True,
        data=performance,
    )


# -----------------------------------------------------------------------------
# Backward Compatible Holdings Endpoints (Phases 1–5)
# -----------------------------------------------------------------------------
@router.post("/{portfolio_id}/holdings", response_model=DataResponse[PortfolioResponse], status_code=status.HTTP_201_CREATED)
async def add_holding(
    portfolio_id: uuid.UUID,
    req: HoldingCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Adds a holding to the portfolio. If already held, calculates the weighted average cost."""
    portfolio = await PortfolioService.add_holding(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id, req=req
    )
    return DataResponse(
        success=True,
        data=portfolio,
        message=f"Added {req.quantity} shares of {req.symbol.upper()} to portfolio.",
    )


@router.put("/{portfolio_id}/holdings/{holding_id}", response_model=DataResponse[PortfolioResponse])
async def update_holding(
    portfolio_id: uuid.UUID,
    holding_id: uuid.UUID,
    req: HoldingUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Updates holding quantity, execution average cost, or notes."""
    portfolio = await PortfolioService.update_holding(
        db=db,
        user_id=current_user.id,
        portfolio_id=portfolio_id,
        holding_id=holding_id,
        req=req,
    )
    return DataResponse(
        success=True,
        data=portfolio,
        message="Holding updated successfully.",
    )


@router.delete("/{portfolio_id}/holdings/{holding_id}", response_model=DataResponse[PortfolioResponse])
async def remove_holding(
    portfolio_id: uuid.UUID,
    holding_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Removes a holding from the portfolio and liquidates position."""
    portfolio = await PortfolioService.remove_holding(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id, holding_id=holding_id
    )
    return DataResponse(
        success=True,
        data=portfolio,
        message="Holding closed and liquidated.",
    )
