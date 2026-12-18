from datetime import timedelta
import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
import jwt
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_action_token,
    create_refresh_token,
    decode_token,
    get_password_hash,
    revoke_token,
    verify_action_token,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    EmailVerifyRequest,
    PasswordResetConfirm,
    PasswordResetRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
)
from app.schemas.common import DataResponse, MessageResponse
from app.schemas.user import UserProfileResponse, UserProfileUpdate, UserResponse
from app.services.auth_service import AuthService, get_current_user, oauth2_scheme

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication & User Management"])


@router.post("/register", response_model=DataResponse[UserResponse], status_code=status.HTTP_201_CREATED)
async def register(
    req: UserRegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    """Registers a new user and hashes password with Argon2."""
    user = await AuthService.register_user(db, req)
    return DataResponse(
        success=True,
        data=UserResponse.model_validate(user),
        message="Registration successful. Default workspace created.",
    )


@router.post("/login", response_model=DataResponse[TokenResponse])
async def login(
    req: UserLoginRequest,
    db: AsyncSession = Depends(get_db),
):
    """Authenticates user credentials and returns JWT access & refresh tokens."""
    user = await AuthService.authenticate_user(db, req)

    access_token = create_access_token(
        subject=user.id,
        extra_claims={"email": user.email, "role": user.role},
    )
    refresh_token = create_refresh_token(subject=user.id)

    return DataResponse(
        success=True,
        data=TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        ),
        message="Login successful.",
    )


@router.post("/refresh", response_model=DataResponse[TokenResponse])
async def refresh_access_token(
    req: RefreshTokenRequest,
):
    """Refreshes an access token using a valid refresh token."""
    try:
        payload = decode_token(req.refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type for refresh.",
            )
        user_id = payload.get("sub")
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is expired or invalid.",
        )

    new_access = create_access_token(subject=user_id)
    new_refresh = create_refresh_token(subject=user_id)

    return DataResponse(
        success=True,
        data=TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        ),
        message="Token refreshed successfully.",
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
):
    """Revokes the current JWT access token so it cannot be used again."""
    revoke_token(token)
    return MessageResponse(
        success=True,
        message="Logout successful. Session revoked.",
    )


@router.get("/me", response_model=DataResponse[UserResponse])
async def get_me(
    current_user: User = Depends(get_current_user),
):
    """Returns the authenticated user details and profile."""
    return DataResponse(
        success=True,
        data=UserResponse.model_validate(current_user),
    )


@router.put("/profile", response_model=DataResponse[UserProfileResponse])
async def update_profile(
    req: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Updates user preferences (risk tolerance, default exchange, bio)."""
    profile = await AuthService.update_profile(db, current_user.id, req)
    return DataResponse(
        success=True,
        data=UserProfileResponse.model_validate(profile),
        message="Profile updated successfully.",
    )


@router.post("/password-reset-request", response_model=MessageResponse)
async def request_password_reset(
    req: PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
):
    """Requests a password reset via signed action token.

    SECURITY: the reset token is NEVER returned in the HTTP response (that would let anyone
    reset any account, including admin, just by knowing the email). It must be delivered
    out-of-band (email). Until an email provider is wired up, the token is written to the
    server log in development only. The response is identical whether or not the account
    exists, to prevent account enumeration.
    """
    from sqlalchemy import select
    email = req.email.lower()
    res = await db.execute(select(User).where(User.email == email))
    user = res.scalars().first()
    if user and user.is_active:
        token = create_action_token(email, action="password_reset", expires_minutes=30)
        # TODO: dispatch via SMTP / SendGrid / Amazon SES in production.
        if settings.ENVIRONMENT in ("development", "test"):
            logger.warning("DEV ONLY - password reset token for %s: %s", email, token)
    return MessageResponse(
        success=True,
        message="If an account exists with this email, password reset instructions have been sent.",
    )


@router.post("/password-reset-confirm", response_model=MessageResponse)
async def confirm_password_reset(
    req: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
):
    """Completes password reset using verified action token."""
    email = verify_action_token(req.token, expected_action="password_reset")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is invalid or has expired.",
        )

    from sqlalchemy import select
    res = await db.execute(select(User).where(User.email == email))
    user = res.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.hashed_password = get_password_hash(req.new_password)
    await db.commit()

    return MessageResponse(
        success=True,
        message="Password has been reset successfully. You can now login with your new credentials.",
    )


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    req: EmailVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    """Completes email address verification using signed token."""
    email = verify_action_token(req.token, expected_action="verify_email")
    if not email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token is invalid or has expired.",
        )

    from sqlalchemy import select
    res = await db.execute(select(User).where(User.email == email))
    user = res.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.is_verified = True
    await db.commit()

    return MessageResponse(
        success=True,
        message="Email address has been successfully verified.",
    )
