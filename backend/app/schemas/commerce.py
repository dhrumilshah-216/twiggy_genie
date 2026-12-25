from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class CartItemAddRequest(BaseModel):
    dish_id: str = Field(..., min_length=1, max_length=16)
    quantity: int = Field(default=1, ge=1, le=50)


class CartItemUpdateRequest(BaseModel):
    quantity: int = Field(..., ge=0, le=50)


class CartItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dish_id: str
    dish_name: str
    unit_price: float
    quantity: int
    line_total: float


class CartResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str | None
    subtotal: float
    delivery_fee: float
    total: float
    items: list[CartItemResponse]


class OrderPreviewResponse(BaseModel):
    confirmation_id: str
    cart_id: str
    total_amount: float
    estimated_eta_minutes: int
    requires_high_value_approval: bool
    expires_at: datetime


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., min_length=1)
    high_value_approved: bool = False


class OrderItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    dish_id: str
    dish_name: str
    unit_price: float
    quantity: int
    line_total: float


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    restaurant_id: str
    confirmation_id: str
    status: str
    subtotal: float
    delivery_fee: float
    total: float
    estimated_eta_minutes: int
    delivery_address: str | None
    created_at: datetime
    items: list[OrderItemResponse]
