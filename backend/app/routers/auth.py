from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.models.user import User, UserProfile
from backend.app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    SignUpRequest,
    UpgradeRequest,
)
from backend.app.security.dependencies import get_current_user
from backend.app.security.passwords import hash_password, verify_password
from backend.app.security.tokens import generate_opaque_token, hash_token

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignUpRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Create a persistent user account and profile, returning an opaque bearer token."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    settings = get_settings()
    raw_token = generate_opaque_token(settings.TOKEN_BYTES)
    user = User(
        email=payload.email,
        name=payload.name,
        password_hash=hash_password(payload.password),
        token_hash=hash_token(raw_token),
    )
    user.profile = UserProfile(
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )

    try:
        db.add(user)
        db.commit()
        db.refresh(user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc

    return AuthResponse(
        token=raw_token,
        user_id=user.id,
        email=user.email,
        name=user.name or "",
    )


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    """Authenticate an existing account by email/password and rotate its bearer token."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    settings = get_settings()
    raw_token = generate_opaque_token(settings.TOKEN_BYTES)
    user.token_hash = hash_token(raw_token)
    db.add(user)
    db.commit()

    return AuthResponse(
        token=raw_token,
        user_id=user.id,
        email=user.email or "",
        name=user.name or "",
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    """Revoke the current bearer token without deleting any user data."""
    current_user.token_hash = hash_token(generate_opaque_token(32))
    db.add(current_user)
    db.commit()
    return {"status": "logged_out"}


@router.post("/upgrade", response_model=AuthResponse)
def upgrade_anonymous_user(
    payload: UpgradeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthResponse:
    """Upgrade an authenticated anonymous eval user into a registered account."""
    if current_user.email is not None or current_user.password_hash is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Account is already registered",
        )

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    settings = get_settings()
    raw_token = generate_opaque_token(settings.TOKEN_BYTES)
    current_user.name = payload.name
    current_user.email = payload.email
    current_user.password_hash = hash_password(payload.password)
    current_user.token_hash = hash_token(raw_token)

    try:
        db.add(current_user)
        db.commit()
        db.refresh(current_user)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        ) from exc

    return AuthResponse(
        token=raw_token,
        user_id=current_user.id,
        email=current_user.email or "",
        name=current_user.name or "",
    )
