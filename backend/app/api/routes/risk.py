import uuid
from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import DataResponse
from app.schemas.risk import (
    PortfolioRiskResponse,
    PositionSizingRequest,
    PositionSizingResponse,
    RiskBreachItem,
    RiskConfigRequest,
    RiskConfigResponse,
)
from app.services.auth_service import get_current_user
from app.services.portfolio_risk_service import PortfolioRiskService

router = APIRouter(prefix="/risk", tags=["Portfolio Risk & Capital Sizing"])


@router.get("/portfolio/{portfolio_id}", response_model=DataResponse[PortfolioRiskResponse])
async def get_portfolio_risk(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Computes multi-asset Portfolio Risk:
    - Historical & Parametric Value at Risk (VaR 95% & 99%)
    - Conditional VaR (Expected Shortfall)
    - Full Covariance & Correlation Matrix
    - Portfolio Annualized Volatility
    - Benchmark Beta against NIFTY 50
    - Maximum Historical Drawdown
    - Downside Deviation & Sortino Ratio
    - Active limit breach detection
    """
    risk_data = await PortfolioRiskService.get_portfolio_risk_metrics(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id
    )
    return DataResponse(
        success=True,
        data=risk_data,
    )


@router.get("/portfolio/{portfolio_id}/limits", response_model=DataResponse[RiskConfigResponse])
async def get_risk_limits(
    portfolio_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetches user-configured risk limits for portfolio with ownership verification."""
    cfg = await PortfolioRiskService.get_or_create_risk_config(
        db=db, portfolio_id=portfolio_id, user_id=current_user.id
    )
    return DataResponse(
        success=True,
        data=RiskConfigResponse.model_validate(cfg),
    )


@router.put("/portfolio/{portfolio_id}/limits", response_model=DataResponse[RiskConfigResponse])
async def update_risk_limits(
    portfolio_id: uuid.UUID,
    req: RiskConfigRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Updates portfolio risk limits (concentration, drawdown, minimum cash buffer)."""
    cfg = await PortfolioRiskService.update_risk_config(
        db=db, user_id=current_user.id, portfolio_id=portfolio_id, req=req
    )
    return DataResponse(
        success=True,
        data=cfg,
        message="Portfolio risk limits updated successfully.",
    )


@router.post("/position-size", response_model=DataResponse[PositionSizingResponse])
async def calculate_position_size(
    req: PositionSizingRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Manual Position Sizing Calculator:
    Computes max permissible quantity, capital required, and line-item statutory Indian equity taxes (STT, Stamp Duty, GST, Exchange).
    """
    res = PortfolioRiskService.calculate_position_size(req=req)
    return DataResponse(
        success=True,
        data=res,
    )
