import uuid
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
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
    verify_password,
)
from app.db.session import get_db
from app.models.portfolio import Portfolio
from app.models.user import User, UserProfile
from app.models.watchlist import Watchlist
from app.schemas.auth import UserLoginRequest, UserRegisterRequest
from app.schemas.user import UserProfileUpdate

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login"
)
oauth2_scheme_optional = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_STR}/auth/login",
    auto_error=False,
)


class AuthService:
    @staticmethod
    async def register_user(db: AsyncSession, req: UserRegisterRequest) -> User:
        """Registers a new user, hashes password with Argon2, and creates initial workspace resources."""
        stmt = select(User).where(User.email == req.email.lower())
        result = await db.execute(stmt)
        if result.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email address already exists.",
            )

        new_user = User(
            email=req.email.lower(),
            hashed_password=get_password_hash(req.password),
            full_name=req.full_name.strip(),
            role="USER",
            is_active=True,
            is_verified=False,
            workspace_type="PERSONAL",
        )
        db.add(new_user)
        await db.flush()

        # Create Profile
        profile = UserProfile(
            user_id=new_user.id,
            risk_tolerance="MODERATE",
            default_exchange="NSE",
        )
        db.add(profile)

        # Create default primary watchlist
        watchlist = Watchlist(
            user_id=new_user.id,
            name="Primary Watchlist",
            description="Default tracking list",
            is_default=True,
        )
        db.add(watchlist)

        # Create default paper portfolio with 10 Lakhs INR demo balance
        portfolio = Portfolio(
            user_id=new_user.id,
            name="Default Paper Portfolio",
            is_paper_trading=True,
        )
        db.add(portfolio)

        await db.commit()
        stmt = (
            select(User)
            .options(selectinload(User.profile))
            .where(User.id == new_user.id)
        )
        res = await db.execute(stmt)
        return res.scalars().first()

    @staticmethod
    async def authenticate_user(db: AsyncSession, req: UserLoginRequest) -> User:
        """Validates credentials against Argon2 hash."""
        stmt = (
            select(User)
            .options(selectinload(User.profile))
            .where(User.email == req.email.lower())
        )
        result = await db.execute(stmt)
        user = result.scalars().first()

        if not user or not verify_password(req.password, user.hashed_password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User account is inactive. Please contact system support.",
            )

        return user

    @staticmethod
    async def update_profile(
        db: AsyncSession, user_id: uuid.UUID, update_data: UserProfileUpdate
    ) -> UserProfile:
        stmt = select(UserProfile).where(UserProfile.user_id == user_id)
        res = await db.execute(stmt)
        profile = res.scalars().first()

        if not profile:
            profile = UserProfile(user_id=user_id)
            db.add(profile)

        if update_data.phone_number is not None:
            profile.phone_number = update_data.phone_number
        if update_data.risk_tolerance is not None:
            profile.risk_tolerance = update_data.risk_tolerance.upper()
        if update_data.default_exchange is not None:
            profile.default_exchange = update_data.default_exchange.upper()
        if update_data.avatar_url is not None:
            profile.avatar_url = update_data.avatar_url
        if update_data.bio is not None:
            profile.bio = update_data.bio

        await db.commit()
        await db.refresh(profile)
        return profile


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dependency that authenticates the user from JWT bearer token and enforces user existence & activity."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or token expired.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_token(token)
        user_id_str: str = payload.get("sub")
        if user_id_str is None or payload.get("type") != "access":
            raise credentials_exception
        user_id = uuid.UUID(user_id_str)
    except (jwt.PyJWTError, ValueError):
        raise credentials_exception

    stmt = select(User).options(selectinload(User.profile)).where(User.id == user_id)
    result = await db.execute(stmt)
    user = result.scalars().first()

    if user is None:
        raise credentials_exception
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is currently disabled.",
        )

    return user


async def get_current_pro_or_admin_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """RBAC Dependency: restricts route access to PRO or ADMIN role tiers."""
    if current_user.role not in ["PRO", "ADMIN"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This quantitative analytical endpoint requires a TradeMind Pro subscription tier.",
        )
    return current_user


async def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme_optional),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """Dependency that returns User if valid JWT is present, or None if unauthenticated."""
    if not token:
        return None
    try:
        payload = decode_token(token)
        user_id_str: str = payload.get("sub")
        if user_id_str is None or payload.get("type") != "access":
            return None
        user_id = uuid.UUID(user_id_str)
        stmt = select(User).where(User.id == user_id)
        result = await db.execute(stmt)
        user = result.scalars().first()
        return user if user and user.is_active else None
    except Exception:
        return None

