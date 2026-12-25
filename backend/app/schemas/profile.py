from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.schemas.eval import DietType


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    diet: DietType
    allergens: list[str]
    city: str
    budget: float
    address: str | None = None


class ProfileUpdateRequest(BaseModel):
    diet: DietType | None = None
    allergens: list[str] | None = None
    city: str | None = Field(default=None, min_length=1, max_length=100)
    budget: float | None = Field(default=None, gt=0)
    address: str | None = Field(default=None, max_length=500)

    @field_validator("city")
    @classmethod
    def strip_city(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("city must not be blank")
        return cleaned

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return [a.strip().lower() for a in v if a and a.strip()]

    @field_validator("address")
    @classmethod
    def strip_address(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return v.strip() or None
