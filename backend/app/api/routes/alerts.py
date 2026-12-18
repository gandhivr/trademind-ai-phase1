import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.alert import (
    AlertCreateRequest,
    AlertHealthResponse,
    AlertResponse,
    AlertTriggerHistoryResponse,
    AlertUpdateRequest,
)
from app.schemas.common import DataResponse, MessageResponse
from app.services.alert_scheduler import alert_scheduler
from app.services.alert_service import AlertService
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/alerts", tags=["Intelligent Alerting Engine"])


@router.get("", response_model=DataResponse[List[AlertResponse]])
async def get_alerts(
    status_filter: Optional[str] = Query(default=None, description="Filter by status: ACTIVE, PAUSED, TRIGGERED"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Lists all intelligent alert rules configured by the authenticated user."""
    alerts = await AlertService.get_user_alerts(
        db=db, user_id=current_user.id, status_filter=status_filter
    )
    return DataResponse(
        success=True,
        data=alerts,
    )


@router.post("", response_model=DataResponse[AlertResponse], status_code=status.HTTP_201_CREATED)
async def create_alert(
    req: AlertCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Creates a new intelligent alert rule with custom thresholds and cooldown periods."""
    alert = await AlertService.create_alert(
        db=db, user_id=current_user.id, req=req
    )
    return DataResponse(
        success=True,
        data=alert,
        message="Alert rule created successfully.",
    )


@router.get("/health", response_model=DataResponse[AlertHealthResponse])
async def get_alert_engine_health(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Admin-visible operational health status of background alert evaluation engine."""
    health = await AlertService.get_health_status(db=db)
    return DataResponse(
        success=True,
        data=health,
    )


@router.post("/evaluate", response_model=DataResponse[dict])
async def evaluate_alerts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Triggers immediate evaluation cycle for user's active alerts."""
    res = await AlertService.evaluate_active_alerts(db=db, user_id=current_user.id)
    return DataResponse(
        success=True,
        data=res,
        message=f"Evaluation complete. {res['evaluated_count']} evaluated, {res['triggered_count']} triggered.",
    )


@router.get("/scheduler/status", response_model=DataResponse[dict])
async def get_scheduler_status(
    current_user: User = Depends(get_current_user),
):
    """Operational status and diagnostics of background evaluation worker."""
    status_info = alert_scheduler.get_status()
    return DataResponse(
        success=True,
        data=status_info,
    )


@router.post("/scheduler/trigger-tick", response_model=DataResponse[dict])
async def trigger_scheduler_tick(
    current_user: User = Depends(get_current_user),
):
    """Forces an immediate execution of the background scheduler loop."""
    result = await alert_scheduler.trigger_tick()
    return DataResponse(
        success=True,
        data=result,
        message="Scheduler tick executed successfully.",
    )


@router.get("/history", response_model=DataResponse[List[AlertTriggerHistoryResponse]])
async def get_alert_history(
    alert_id: Optional[uuid.UUID] = Query(default=None, description="Filter history by alert ID"),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves chronological alert trigger logs and delivery audit trail."""
    history = await AlertService.get_alert_history(
        db=db, user_id=current_user.id, alert_id=alert_id, limit=limit
    )
    return DataResponse(
        success=True,
        data=history,
    )


@router.get("/{alert_id}", response_model=DataResponse[AlertResponse])
async def get_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Fetches single alert rule details."""
    alert = await AlertService.get_alert_by_id(
        db=db, user_id=current_user.id, alert_id=alert_id
    )
    return DataResponse(
        success=True,
        data=alert,
    )


@router.put("/{alert_id}", response_model=DataResponse[AlertResponse])
async def update_alert(
    alert_id: uuid.UUID,
    req: AlertUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Updates threshold, operator, status or cooldown for an alert rule."""
    alert = await AlertService.update_alert(
        db=db, user_id=current_user.id, alert_id=alert_id, req=req
    )
    return DataResponse(
        success=True,
        data=alert,
        message="Alert rule updated successfully.",
    )


@router.patch("/{alert_id}/toggle", response_model=DataResponse[AlertResponse])
async def toggle_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Toggles alert between ACTIVE and PAUSED states."""
    alert = await AlertService.toggle_alert_status(
        db=db, user_id=current_user.id, alert_id=alert_id
    )
    return DataResponse(
        success=True,
        data=alert,
        message=f"Alert status toggled to {alert.status}.",
    )


@router.delete("/{alert_id}", response_model=MessageResponse)
async def delete_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Deletes an alert rule."""
    await AlertService.delete_alert(
        db=db, user_id=current_user.id, alert_id=alert_id
    )
    return MessageResponse(
        success=True,
        message="Alert rule deleted successfully.",
    )
