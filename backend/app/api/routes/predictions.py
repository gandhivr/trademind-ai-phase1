import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import DataResponse
from app.schemas.prediction import (
    PredictionAnalyzeRequest,
    PredictionContractResponse,
)
from app.services.auth_service import get_current_user
from app.services.prediction_service import PredictionService

router = APIRouter(prefix="/predictions", tags=["AI Prediction Studio"])


@router.post("/analyze", response_model=DataResponse[PredictionContractResponse])
async def analyze_prediction(
    req: PredictionAnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Executes a prediction request.
    
    In Phase 2, this endpoint verifies stock validity and parameters, logs the request,
    and returns an explicit structured contract with status 'PENDING_MODEL_INTEGRATION'
    disclosing that the ML inference pipeline is pending integration, preventing fabricated predictions.
    """
    result = await PredictionService.analyze_stock(
        db=db,
        user_id=current_user.id,
        req=req,
    )
    return DataResponse(
        success=True,
        data=result,
        message="Prediction request processed. ML model weights integration pending.",
    )


@router.get("/history", response_model=DataResponse[List[PredictionContractResponse]])
async def get_prediction_history(
    symbol: Optional[str] = Query(None, description="Filter history by stock symbol"),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves history of analytical prediction queries."""
    results = await PredictionService.get_prediction_history(
        db=db,
        user_id=current_user.id,
        symbol=symbol,
        skip=skip,
        limit=limit,
    )
    return DataResponse(
        success=True,
        data=results,
    )


@router.get("/{prediction_id}", response_model=DataResponse[PredictionContractResponse])
async def get_prediction_by_id(
    prediction_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetches details of a specific prediction query."""
    result = await PredictionService.get_prediction_by_id(
        db=db,
        prediction_id=prediction_id,
    )
    return DataResponse(
        success=True,
        data=result,
    )
