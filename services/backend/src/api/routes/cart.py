import logging
import time
from typing import Any
from urllib.parse import urlsplit
from uuid import NAMESPACE_DNS, UUID, uuid5

from fastapi import APIRouter, HTTPException, status

from src.core.visitors import cash_on_delivery_enabled, sandbox_cart, visitor_id
from src.schemas.cart import (
    AddCartItemRequest,
    Cart,
    CartItem,
    CheckoutItem,
    CheckoutRequest,
    CheckoutResponse,
    UpdateCartItemRequest,
)
from src.services.zepto.client import current_zepto, product_variant_id, store_product_id

logger = logging.getLogger("vaak")

router = APIRouter(prefix="/api/v1/cart", tags=["Cart"])

# In-memory session cart for development & testing fallback (guarantees zero test token burn)
_DEVELOPMENT_CART = Cart()

# In-memory TTL cache for Zepto MCP cart to prevent bombarding dark store upstream
_CART_CACHE: dict[str, Any] = {
    "cart": None,
    "timestamp": 0.0,
}
_CART_CACHE_TTL_SECONDS = 60.0


def _cart_cache() -> dict[str, Any]:
    return current_zepto().cart_cache if visitor_id.get() else _CART_CACHE


def _demo_cart(update=None) -> Cart:
    if visitor_id.get():
        return sandbox_cart(update)
    if update:
        update(_DEVELOPMENT_CART)
    return _DEVELOPMENT_CART


def invalidate_cart_cache() -> None:
    """Invalidate backend cart cache to force fresh fetch on next query."""
    _cart_cache()["cart"] = None
    _cart_cache()["timestamp"] = 0.0


def _parse_zepto_cart(tool_result: dict[str, Any]) -> Cart:
    """Parse Zepto MCP view_cart tool output into canonical Cart schema."""
    resp_payload = tool_result.get("response") or tool_result
    structured = resp_payload.get("structuredContent") or {}
    items_raw = structured.get("items", resp_payload.get("items"))
    if not isinstance(items_raw, list):
        if structured.get("isEmpty") is True:
            return Cart()
        raise ValueError("Zepto returned no cart items list.")

    cart_items: list[CartItem] = []
    for it in items_raw:
        pid = product_variant_id(it)
        name = it.get("name", "Product")
        qty = int(it.get("quantity", 1))
        raw_price = float(it.get("price") or it.get("unit_price") or 0.0)

        # Zepto MCP reports price in paise (e.g. 2600 paise -> ₹26.00)
        if "structuredContent" in resp_payload or raw_price >= 500:
            unit_price = round(raw_price / 100.0, 2)
        else:
            unit_price = round(raw_price, 2)

        try:
            item_uuid = UUID(pid)
        except Exception:
            item_uuid = uuid5(NAMESPACE_DNS, pid)

        cart_items.append(
            CartItem(
                id=item_uuid,
                product_id=pid,
                name=name,
                quantity=qty,
                unit_price=unit_price,
                image_url=it.get("imageUrl") or it.get("image_url"),
                pack_size=it.get("packSize") or it.get("pack_size"),
                store_product_id=store_product_id(it) or None,
            )
        )
    return Cart(items=cart_items)


@router.get("", response_model=Cart)
async def get_cart(refresh: bool = False):
    return await load_cart(refresh)


async def load_cart(refresh: bool = False, *, allow_cached_on_error: bool = True):
    """Retrieve current shopping cart and total.

    If connected to Zepto MCP, queries the live cart with 60s TTL caching.
    Pass ?refresh=true to bypass cache and query Zepto MCP directly.
    """
    if current_zepto().is_authenticated:
        now = time.time()
        if (
            not refresh
            and _cart_cache()["cart"] is not None
            and (now - _cart_cache()["timestamp"] < _CART_CACHE_TTL_SECONDS)
        ):
            return _cart_cache()["cart"]

        try:
            tool_res = await current_zepto().call_tool("view_cart", {})
            if tool_res.get("status") == "error":
                raise HTTPException(502, "Could not retrieve your Zepto cart.")
            cart = _parse_zepto_cart(tool_res)
            _cart_cache()["cart"] = cart
            _cart_cache()["timestamp"] = now
            return cart
        except Exception as e:
            logger.warning(f"Failed to fetch live Zepto cart: {e}. Falling back to cached or dev cart.")
            if allow_cached_on_error and _cart_cache()["cart"] is not None:
                return _cart_cache()["cart"]
            raise HTTPException(502, "Could not retrieve your Zepto cart.") from e

    return _demo_cart()


async def apply_live_cart_update(
    arguments: dict[str, Any], tool_name: str = "update_cart",
) -> tuple[Cart, list[CartItem]]:
    """Apply an exact product update and verify it against the refreshed Zepto cart."""
    zepto = current_zepto()
    async with zepto.cart_update_lock:
        try:
            result = await zepto.call_tool(tool_name, arguments)
        finally:
            invalidate_cart_cache()
        if result.get("status") != "success":
            raise HTTPException(502, "I couldn’t update that item on Zepto. Please check your cart.")
        cart = await load_cart(refresh=True, allow_cached_on_error=False)
    expected = result["raw_rpc_request"]["params"]["arguments"]["cartItems"]
    items_by_variant = {item.product_id: item for item in cart.items}
    confirmed = []
    for change in expected:
        item = items_by_variant.get(change["productVariantId"])
        if change["quantity"] == 0 and item is None:
            continue
        if (
            item is None or item.quantity != change["quantity"]
            or (item.store_product_id and item.store_product_id != change["storeProductId"])
        ):
            raise HTTPException(502, "Zepto didn’t confirm the requested change. Please check your cart.")
        confirmed.append(item)
    return cart, confirmed


@router.post("/items", response_model=Cart, status_code=status.HTTP_201_CREATED)
async def add_item_to_cart(item_in: AddCartItemRequest):
    """Add a product to the cart or increase quantity if already present."""
    if current_zepto().is_authenticated:
        current_cart = await get_cart(refresh=False)
        target_qty = item_in.quantity
        for existing in current_cart.items:
            if existing.product_id == item_in.product_id:
                target_qty = existing.quantity + item_in.quantity
                break

        cart, _ = await apply_live_cart_update(
            {"productVariantId": item_in.product_id, "quantity": target_qty},
        )
        return cart

    def add(cart: Cart) -> None:
        for item in cart.items:
            if item.product_id == item_in.product_id:
                item.quantity += item_in.quantity
                return
        cart.items.append(CartItem(**item_in.model_dump()))

    return _demo_cart(add)


@router.patch("/items/{item_id}", response_model=Cart)
async def update_cart_item(item_id: UUID, update_in: UpdateCartItemRequest):
    """Update quantity for a cart item. Setting quantity to 0 removes the item."""
    if current_zepto().is_authenticated:
        current_cart = await get_cart(refresh=False)
        matching_pid = None
        for it in current_cart.items:
            if it.id == item_id or it.product_id == str(item_id):
                matching_pid = it.product_id
                break

        if not matching_pid:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

        cart, _ = await apply_live_cart_update(
            {"productVariantId": matching_pid, "quantity": update_in.quantity},
        )
        return cart

    def update(cart: Cart) -> None:
        for item in cart.items:
            if item.id == item_id:
                if update_in.quantity == 0:
                    cart.items.remove(item)
                else:
                    item.quantity = update_in.quantity
                return
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")

    return _demo_cart(update)


@router.delete("/items/{item_id}", response_model=Cart)
async def remove_cart_item(item_id: UUID):
    """Remove a specific item from the cart."""
    return await update_cart_item(item_id, UpdateCartItemRequest(quantity=0))


@router.post("/checkout", response_model=CheckoutResponse)
async def checkout_cart(req: CheckoutRequest = CheckoutRequest()):
    """Preview a cart or submit a demo or live order."""
    payment_method = req.payment_method.upper()
    is_upi = payment_method == "UPI"
    tool_to_call = "create_online_payment_order" if is_upi else "create_order"

    zepto = current_zepto()
    if zepto.is_authenticated:
        if payment_method not in ("UPI", "COD"):
            raise HTTPException(400, "Choose online payment or cash on delivery.")
        if req.confirm_order and not is_upi and not cash_on_delivery_enabled():
            raise HTTPException(400, "Cash on delivery is disabled. Enable it in the shop to pay on delivery.")
        tool_result = await zepto.call_tool(
            tool_to_call,
            {"confirmOrder": req.confirm_order, "riderTip": req.rider_tip},
        )
        if req.confirm_order and tool_result.get("order_confirmation_guardrail_active"):
            raise HTTPException(400, "Cash on delivery is disabled. Enable it in the shop to pay on delivery.")
        resp_payload = tool_result.get("response") or tool_result
        structured = resp_payload.get("structuredContent") or {}

        if tool_result.get("status") == "error" or resp_payload.get("isError"):
            if req.confirm_order and tool_result.get("status_code", 0) >= 500:
                raise HTTPException(
                    502, "Zepto could not confirm the order result. Check the Zepto app before trying again."
                )
            err_msg = ""
            content = resp_payload.get("content")
            if isinstance(content, list) and content and isinstance(content[0], dict):
                err_msg = content[0].get("text", "")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=err_msg or "Order could not be created with Zepto. Check deliverability.",
            )

        items_out: list[CheckoutItem] = []
        for it in structured.get("items") or resp_payload.get("items") or []:
            raw_p = float(it.get("price") or it.get("unit_price") or 0.0)
            items_out.append(
                CheckoutItem(
                    name=it.get("name", "Product"),
                    price=round(raw_p / 100.0, 2) if raw_p >= 500 else round(raw_p, 2),
                    quantity=int(it.get("quantity", 1)),
                    product_id=str(it.get("productVariantId") or it.get("storeProductId") or ""),
                )
            )

        summary_data = structured.get("summary")
        if not isinstance(summary_data, dict):
            summary_data = {}
        total_items = (
            structured.get("totalItems") or summary_data.get("totalItems") or resp_payload.get("total_items")
            or sum(item.quantity for item in items_out)
        )
        order_id = str(
            summary_data.get("orderId")
            or structured.get("orderId")
            or resp_payload.get("order_id")
            or ""
        ) or None
        order_code = summary_data.get("orderCode") or structured.get("orderCode")
        payment_link = (
            structured.get("paymentLink") or summary_data.get("paymentLink")
            or structured.get("paymentUrl") or summary_data.get("paymentUrl")
            or resp_payload.get("paymentLink") or resp_payload.get("payment_url")
        )
        eta = (
            structured.get("etaInMinutes") or summary_data.get("etaInMinutes")
            or structured.get("etaMinutes") or summary_data.get("etaMinutes") or resp_payload.get("eta_minutes")
        )

        raw_to_pay = float(structured.get("toPayAmount") or summary_data.get("toPayAmount") or 0.0)
        to_pay_val = round(raw_to_pay / 100.0, 2)
        raw_sub = float(structured.get("subTotal") or summary_data.get("itemTotalAmount") or 0.0)
        sub_val = round(raw_sub / 100.0, 2) if raw_sub >= 500 else round(raw_sub, 2)
        raw_del = float(structured.get("deliveryFee") or 0.0)
        del_val = round(raw_del / 100.0, 2) if raw_del >= 500 else round(raw_del, 2)
        raw_pack = float(structured.get("packagingFee") or 0.0)
        pack_val = round(raw_pack / 100.0, 2) if raw_pack >= 500 else round(raw_pack, 2)

        addr = structured.get("deliveryAddress") or {}
        addr_text = addr.get("addressLine") or addr.get("label") or "Home"

        if req.confirm_order:
            url = urlsplit(payment_link) if isinstance(payment_link, str) else None
            if is_upi and (not url or url.scheme != "https" or not url.hostname):
                raise HTTPException(
                    502, "Zepto did not return a payment page. Check the Zepto app before trying again."
                )
            if not order_id:
                raise HTTPException(502, "Zepto did not return an order ID. Check the Zepto app before trying again.")
            invalidate_cart_cache()
            return CheckoutResponse(
                is_preview=False,
                status="INITIATED" if is_upi else "confirmed",
                order_id=order_id,
                order_code=order_code,
                payment_method="UPI" if is_upi else "COD",
                payment_link=payment_link if is_upi else None,
                subtotal=sub_val,
                delivery_fee=del_val,
                packaging_fee=pack_val,
                to_pay=to_pay_val,
                total_items=total_items,
                items=items_out,
                delivery_address=addr_text,
                eta_minutes=eta,
                requires_confirmation=False,
                message=(
                    "Zepto checkout started. Complete payment on the UPI page."
                    if is_upi else "Your Zepto order is placed. Pay cash when it arrives."
                ),
            )

        return CheckoutResponse(
            is_preview=True,
            status="preview",
            order_id=order_id,
            order_code=order_code,
            payment_method="UPI" if is_upi else "COD",
            payment_link=payment_link,
            subtotal=sub_val,
            delivery_fee=del_val,
            packaging_fee=pack_val,
            to_pay=to_pay_val,
            total_items=total_items,
            items=items_out,
            delivery_address=addr_text,
            eta_minutes=eta,
            requires_confirmation=True,
            message="Order summary ready. Would you like me to place your order?",
        )

    demo_cart = Cart()

    def clear(cart: Cart) -> None:
        nonlocal demo_cart
        if not cart.items:
            raise HTTPException(400, "Your cart is empty. Add something before placing an order.")
        demo_cart = cart.model_copy(deep=True)
        cart.items.clear()

    if req.confirm_order:
        _demo_cart(clear)
    else:
        demo_cart = _demo_cart()
    items_out = [
        CheckoutItem(
            name=it.name,
            price=it.unit_price,
            quantity=it.quantity,
            product_id=it.product_id,
        )
        for it in demo_cart.items
    ]
    subtotal = demo_cart.subtotal
    total_items = demo_cart.total_items

    if req.confirm_order:
        return CheckoutResponse(
            is_preview=False,
            status="confirmed",
            order_id=f"ZEP-TEST-{int(time.time())}",
            order_code=f"ZEP-CODE-{int(time.time()) % 10000}",
            payment_method="UPI" if is_upi else "COD",
            subtotal=subtotal,
            delivery_fee=0.0,
            packaging_fee=0.0,
            to_pay=subtotal,
            total_items=total_items,
            items=items_out,
            delivery_address="Home (Test)",
            eta_minutes=10,
            requires_confirmation=False,
            message="Simulated order placed.",
        )

    return CheckoutResponse(
        is_preview=True,
        status="preview",
        payment_method="UPI" if is_upi else "COD",
        subtotal=subtotal,
        delivery_fee=0.0,
        packaging_fee=0.0,
        to_pay=subtotal,
        total_items=total_items,
        items=items_out,
        delivery_address="Home (Test)",
        eta_minutes=10,
        requires_confirmation=True,
        message="Order summary ready. Would you like me to place your order?",
    )


@router.get("/checkout/{order_id}/status")
async def checkout_payment_status(order_id: str):
    zepto = current_zepto()
    if not zepto.is_authenticated:
        raise HTTPException(403, "Connect Zepto to check payment status.")
    result = await zepto.call_tool("check_payment_status", {"orderId": order_id})
    payload = result.get("response") or {}
    if result.get("status") == "error" or payload.get("isError"):
        raise HTTPException(502, "Zepto payment status is unavailable.")
    structured = payload.get("structuredContent") or payload
    payment_status = structured.get("paymentStatus") or structured.get("payment_status")
    paid = str(payment_status).upper() in {"PAID", "SUCCESS", "CHARGED"}
    if not payment_status:
        paid = str(structured.get("status")).upper() in {"PAID", "CHARGED"}
    return {"paid": paid}
