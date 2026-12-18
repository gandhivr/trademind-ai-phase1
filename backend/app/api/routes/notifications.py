import uuid
from typing import List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import DataResponse, MessageResponse
from app.schemas.notification import NotificationListResponse, NotificationResponse
from app.services.alert_service import AlertService
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/notifications", tags=["In-App Notification Center"])


@router.get("", response_model=DataResponse[NotificationListResponse])
async def get_notifications(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieves in-app notifications with total and unread counts."""
    data = await AlertService.get_user_notifications(
        db=db, user_id=current_user.id, limit=limit, offset=offset
    )
    return DataResponse(
        success=True,
        data=data,
    )


@router.patch("/{notification_id}/read", response_model=DataResponse[NotificationResponse])
async def mark_as_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Marks a single notification as read."""
    notif = await AlertService.mark_notification_as_read(
        db=db, user_id=current_user.id, notification_id=notification_id
    )
    return DataResponse(
        success=True,
        data=notif,
        message="Notification marked as read.",
    )


@router.post("/read-all", response_model=MessageResponse)
async def mark_all_as_read(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Marks all unread notifications for the user as read."""
    count = await AlertService.mark_all_notifications_as_read(
        db=db, user_id=current_user.id
    )
    return MessageResponse(
        success=True,
        message=f"{count} notifications marked as read.",
    )


@router.delete("/{notification_id}", response_model=MessageResponse)
async def delete_notification(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Dismisses and deletes a notification."""
    await AlertService.delete_notification(
        db=db, user_id=current_user.id, notification_id=notification_id
    )
    return MessageResponse(
        success=True,
        message="Notification dismissed.",
    )
