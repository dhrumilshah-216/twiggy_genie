from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.app.config import get_settings
from backend.app.database import get_db
from backend.app.models.user import User, UserProfile
from backend.app.schemas.eval import EvalTokenRequest, EvalTokenResponse
from backend.app.security.tokens import generate_opaque_token, hash_token

router = APIRouter(prefix="/api/eval", tags=["eval"])


@router.post("/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    """Create a fresh user and profile for evaluation and return an opaque bearer token."""
    settings = get_settings()
    raw_token = generate_opaque_token(settings.TOKEN_BYTES)
    token_digest = hash_token(raw_token)

    user = User(token_hash=token_digest)
    user.profile = UserProfile(
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )
    db.add(user)
    db.commit()

    return EvalTokenResponse(token=raw_token)
