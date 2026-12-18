"""
Admin Endpoints for AI Model Training, Walk-Forward Validation, and Lifecycle Management.
"""
from datetime import datetime
import logging
from typing import Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.services.auth_service import get_current_user
from app.services.ai_service import AIService
from app.ai_engine.model_training import train_model_pipeline

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/ai", tags=["Admin AI Model Operations"])


async def get_current_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """RBAC Dependency: restricts route access strictly to ADMIN role."""
    if current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required for AI model operations.",
        )
    return current_user


class ModelTrainRequest(BaseModel):
    symbol: str
    exchange: str = "NSE"
    horizon: str = "5d"
    model_type: str = "ENSEMBLE"  # ENSEMBLE, RANDOM_FOREST, GRADIENT_BOOSTING, LOGISTIC_REGRESSION
    version: str = "1.0.0"


@router.post("/train")
async def trigger_model_training(
    req: ModelTrainRequest,
    current_admin: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Triggers walk-forward model training and validation pipeline for a target stock.
    Saves trained artifact in registry upon completion.
    """
    ai_service = AIService(db=db)
    df = await ai_service._fetch_candle_dataframe(req.exchange, req.symbol, interval="1d", days=300)

    if df.empty or len(df) < 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient candles to train model for {req.symbol} (have {len(df)}, require 100+).",
        )

    result = train_model_pipeline(
        candles_df=df,
        horizon=req.horizon,
        model_type=req.model_type,
        version=req.version,
    )

    if not result.get("success"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("error", "Training failed."),
        )

    return result


@router.get("/metrics")
async def get_model_diagnostics(
    current_admin: User = Depends(get_current_admin_user),
):
    """Returns model health, active horizons, and registry information."""
    return {
        "engine_status": "ONLINE",
        "supported_horizons": ["1d", "5d", "10d", "20d"],
        "cost_model": {
            "brokerage": "0.05%",
            "slippage": "0.05%",
            "stt": "0.10%",
        },
        "timestamp": datetime.utcnow().isoformat(),
    }
