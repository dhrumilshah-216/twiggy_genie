from typing import Literal
from pydantic import BaseModel, Field, field_validator

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class EvalTokenRequest(BaseModel):
    diet: DietType
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(..., min_length=1, max_length=100)
    budget: float = Field(..., gt=0)

    @field_validator("city")
    @classmethod
    def strip_city(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("city must not be blank")
        return cleaned

    @field_validator("allergens")
    @classmethod
    def normalize_allergens(cls, v: list[str]) -> list[str]:
        return [a.strip().lower() for a in v if a and a.strip()]


class EvalTokenResponse(BaseModel):
    token: str
