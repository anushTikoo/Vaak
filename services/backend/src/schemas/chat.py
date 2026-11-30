from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

from src.schemas.cart import Cart, CheckoutResponse


class ChatMessageRequest(BaseModel):
    session_id: UUID | None = None
    message: str = Field(..., min_length=1, description="User prompt or transcribed speech")
    language: str = "auto"
    generate_audio: bool = True
    review_checkout: bool = False


class ProductCard(BaseModel):
    product_id: str
    name: str
    price: float
    pack_size: str | None = None
    image_url: str | None = None
    is_available: bool = True


class ToolExecutionLog(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    status: str = "success"  # "success" | "error" | "guardrail_intercepted"
    execution_time_ms: float | None = None
    summary: str | None = None


class ChatMessageResponse(BaseModel):
    session_id: UUID = Field(default_factory=uuid4)
    reply_text: str
    spoken_text: str | None = None
    suggested_products: list[ProductCard] = Field(default_factory=list)
    action_type: str = "none"  # "none", "cart_updated", "clarification_needed", 
                                # "redirect_payment", "order_placed"
    detected_language: str = "en-IN"
    audio_base64: str | None = None
    order_guardrail_active: bool = False
    tools_invoked: list[str] = Field(default_factory=list)
    tool_logs: list[ToolExecutionLog] = Field(default_factory=list)
    payment_link: str | None = None
    order_id: str | None = None
    updated_cart: Cart | None = None
    reviewed_cart: Cart | None = None
    demo_order: CheckoutResponse | None = None
