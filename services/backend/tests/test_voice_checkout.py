import io
import wave
from unittest.mock import AsyncMock

import httpx
import pytest

from src.services.sarvam.client import DEMO_VOICE_PHRASES, sarvam_client
from src.services.zepto.client import ZeptoMCPClient


async def chat(client, message, session_id=None, *, review_checkout=False, language="auto"):
    response = await client.post(
        "/api/v1/chat/message",
        json={
            "message": message, "session_id": session_id, "generate_audio": False,
            "review_checkout": review_checkout, "language": language,
        },
    )
    assert response.status_code == 200
    return response.json()


def checkout_tool(arguments=None):
    return {
        "choices": [{"message": {"tool_calls": [{
            "id": "checkout", "type": "function",
            "function": {"name": "checkout_order", "arguments": arguments or {}},
        }]}}]
    }


async def test_scripted_voice_checkout_cues_match_and_place_demo_order(client):
    sample = io.BytesIO()
    with wave.open(sample, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(bytes(32000))

    session_id = None
    replies = []
    for index, phrase in enumerate(DEMO_VOICE_PHRASES):
        assert (await client.get("/api/v1/shop")).json()["next_demo_phrase"] == phrase
        response = await client.post(
            "/api/v1/voice/transcribe",
            files={"audio": ("sample.wav", sample.getvalue(), "audio/wav")},
        )
        transcription = response.json()
        assert transcription["transcript"] == phrase
        assert transcription["next_demo_phrase"] == DEMO_VOICE_PHRASES[(index + 1) % len(DEMO_VOICE_PHRASES)]
        turn = await chat(client, phrase, session_id or transcription["session_id"])
        session_id = turn["session_id"]
        replies.append(turn)

    assert "Should I place your order?" in replies[1]["reply_text"]
    placed = replies[2]
    assert placed["action_type"] == "order_placed"
    assert placed["payment_link"] is None
    assert "demo cart" not in placed["reply_text"].lower()
    assert placed["demo_order"]["total_items"] == 3
    assert "Milk" in placed["demo_order"]["items"][0]["name"]
    assert "Eggs" in placed["demo_order"]["items"][1]["name"]
    assert (await client.get("/api/v1/cart")).json()["total_items"] == 0


async def test_configured_sarvam_places_demo_order_on_first_hindi_request(client, monkeypatch):
    await chat(client, "Add two packets of Nandini milk and brown bread")
    monkeypatch.setattr(sarvam_client, "api_key", "test-configured-sarvam")
    await client.post("/api/v1/shop", json={"shop": "demo"})

    # Replay the preview-only checkout tool call that caused the repeated question.
    completion = AsyncMock(return_value=checkout_tool({"confirmOrder": False}))
    translation = AsyncMock(return_value="डेमो ऑर्डर हो गया है।")
    monkeypatch.setattr(sarvam_client, "chat_completion", completion)
    monkeypatch.setattr(sarvam_client, "translate_text", translation)

    placed = await chat(client, "मेरा ऑर्डर कर दो")
    assert placed["action_type"] == "order_placed"
    assert placed["payment_link"] is None
    assert placed["demo_order"]["eta_minutes"] == 10
    assert placed["detected_language"] == "hi-IN"
    assert placed["reply_text"] == translation.return_value
    assert translation.await_args.kwargs["text"] == "Simulated order placed."
    assert "demo cart" not in translation.await_args.kwargs["text"].lower()
    assert (await client.get("/api/v1/cart")).json()["total_items"] == 0
    completion.assert_awaited_once()


@pytest.mark.parametrize("payment_link", ["https://pay.zeptonow.com/order/test", None])
@pytest.mark.parametrize("order_request", ["Order my groceries", "Cash on delivery se karo"])
async def test_connected_checkout_opens_online_payment_on_first_request_and_blocks_cod(
    client, monkeypatch, connect_test_visitor, payment_link, order_request,
):
    await connect_test_visitor(client, "test-zepto-token")
    checkout_with_cart_read = checkout_tool()
    checkout_with_cart_read["choices"][0]["message"]["tool_calls"].insert(0, {
        "id": "view-cart", "type": "function",
        "function": {"name": "view_cart", "arguments": {}},
    })
    if order_request == "Cash on delivery se karo":
        checkout_with_cart_read = {"choices": [{"message": {"content": "Should I use online payment?"}}]}
    completion = AsyncMock(return_value=checkout_with_cart_read)
    monkeypatch.setattr(sarvam_client, "chat_completion", completion)
    upstream = []
    payment_status = {"status": "success"}
    original_post = httpx.AsyncClient.post

    async def mock_post(self, url, **kwargs):
        if "mcp.zepto.co.in" not in str(url):
            return await original_post(self, url, **kwargs)
        rpc = kwargs["json"]
        assert kwargs["headers"]["Authorization"] == "Bearer test-zepto-token"
        result = {}
        if rpc["method"] == "tools/call":
            tool = rpc["params"]
            if tool["name"] == "list_saved_addresses":
                return httpx.Response(200, json={"result": {"structuredContent": {"addresses": []}}})
            upstream.append(tool)
            response = {"totalItems": 2, "toPayAmount": 5400, "etaInMinutes": 8}
            if tool["name"] == "check_payment_status":
                response = payment_status
            elif tool["arguments"]["confirmOrder"]:
                response = {"summary": {"orderId": "order-123", "paymentLink": payment_link, "etaInMinutes": 8}}
            result = {"structuredContent": response}
        return httpx.Response(200, headers={"Mcp-Session-Id": "mcp-test"}, json={"result": result})

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    cod = await client.post("/api/v1/cart/checkout", json={"confirm_order": True, "payment_method": "COD"})
    assert cod.status_code == 400
    assert not upstream
    assert "Cash on delivery is disabled" in cod.json()["detail"]

    confirmed = await chat(client, order_request)
    assert [req["arguments"]["confirmOrder"] for req in upstream] == [True]
    completion.assert_awaited_once()
    assert {req["name"] for req in upstream} == {"create_online_payment_order"}
    assert upstream[-1]["arguments"]["useZeptoCash"] is False
    assert confirmed["payment_link"] == payment_link
    if payment_link:
        assert confirmed["action_type"] == "redirect_payment"
        assert "8 minutes after payment" in confirmed["reply_text"]
        assert "check the zepto app" in confirmed["reply_text"].lower()
    else:
        assert confirmed["action_type"] == "none"
        assert "did not return a payment page" in confirmed["reply_text"]

    # Even the raw tools endpoint cannot confirm a live COD order through an alias.
    diagnostic = await client.post("/api/v1/zepto/mcp/call", json={
        "tool_name": "place_order", "arguments": {"confirmOrder": True},
    })
    assert diagnostic.json()["order_confirmation_guardrail_active"] is True
    assert upstream[-1]["name"] == "create_order"
    assert upstream[-1]["arguments"]["confirmOrder"] is False

    pending = await client.get("/api/v1/cart/checkout/order-123/status")
    assert pending.json() == {"paid": False}
    payment_status = {"paymentStatus": "PAID"}
    paid = await client.get("/api/v1/cart/checkout/order-123/status")
    assert paid.json() == {"paid": True}


@pytest.mark.parametrize("message", ["How do I place order?", "Don't place order", "View cart"])
async def test_keyless_demo_keeps_cart_without_explicit_order_command(client, message):
    await chat(client, "Add two packets of Nandini milk and brown bread")
    reply = await chat(client, message)
    assert reply["action_type"] != "order_placed"
    assert (await client.get("/api/v1/cart")).json()["total_items"] == 3


async def test_shopper_checkout_reviews_changed_cart_before_placing(client):
    async def shopper_turn(message, session_id=None):
        response = await client.post("/api/v1/chat/message", json={
            "message": message,
            "session_id": session_id,
            "generate_audio": False,
            "review_checkout": True,
        })
        assert response.status_code == 200
        return response.json()

    await chat(client, "Add two packets of Nandini milk and brown bread")
    review = await shopper_turn("Place order")
    assert review["action_type"] == "order_confirmation_requested"
    assert review["reviewed_cart"]["total_items"] == 3

    item = review["reviewed_cart"]["items"][0]
    response = await client.patch(f"/api/v1/cart/items/{item['id']}", json={"quantity": 3})
    assert response.status_code == 200

    stale_confirmation = await shopper_turn("Yes, place it", review["session_id"])
    assert stale_confirmation["action_type"] == "order_confirmation_requested"
    assert stale_confirmation["reviewed_cart"]["total_items"] == 4

    placed = await shopper_turn("Place order", review["session_id"])
    assert placed["action_type"] == "order_placed"
    assert placed["demo_order"]["total_items"] == 4
    duplicate = await shopper_turn("Place order", review["session_id"])
    assert duplicate["action_type"] != "order_placed"


@pytest.mark.parametrize(("order_request", "approval", "language"), [
    ("order place kardijiye", "Yes", "en-IN"),
    ("ऑर्डर प्लेस कर दीजिए", "Confirm order", "en-IN"),
    ("Place order", "हाँ जी", "hi-IN"),
])
async def test_shopper_confirms_once_across_languages(client, monkeypatch, order_request, approval, language):
    await chat(client, "Add two packets of Nandini milk and brown bread")
    monkeypatch.setattr(sarvam_client, "api_key", "test-configured-sarvam")
    await client.post("/api/v1/shop", json={"shop": "demo"})
    completion = AsyncMock(return_value={"choices": [{"message": {"content": "Shall I place it?"}}]})
    translation = AsyncMock(return_value="क्या मैं यह ऑर्डर कर दूँ?")
    monkeypatch.setattr(sarvam_client, "chat_completion", completion)
    monkeypatch.setattr(sarvam_client, "translate_text", translation)

    review = await chat(client, order_request, review_checkout=True)
    assert review["action_type"] == "order_confirmation_requested"
    assert review["reviewed_cart"]["total_items"] == 3
    review_copy = translation.await_args.kwargs["text"] if translation.await_count else review["reply_text"]
    assert "milk" in review_copy.lower() and "bread" in review_copy.lower()
    assert "rupees" in review_copy and "Are you sure you want to place this order?" in review_copy
    assert review["detected_language"] == ("en-IN" if order_request == "Place order" else "hi-IN")

    placed = await chat(client, approval, review["session_id"], review_checkout=True, language=language)
    assert placed["action_type"] == "order_placed"
    assert placed["detected_language"] == language
    assert placed["demo_order"]["total_items"] == 3
    completion.assert_not_awaited()


async def test_model_can_confirm_in_another_language_and_cannot_override_rejection(client, monkeypatch):
    await chat(client, "Add two packets of Nandini milk and brown bread")
    monkeypatch.setattr(sarvam_client, "api_key", "test-configured-sarvam")
    await client.post("/api/v1/shop", json={"shop": "demo"})
    completion = AsyncMock(return_value=checkout_tool({"confirm_reviewed_order": True}))
    monkeypatch.setattr(sarvam_client, "chat_completion", completion)
    monkeypatch.setattr(sarvam_client, "translate_text", AsyncMock(return_value="ஆர்டர் செய்யப்பட்டது."))

    review = await chat(client, "Place order", review_checkout=True)
    rejected = await chat(client, "No, don't place it", review["session_id"], review_checkout=True)
    assert rejected["action_type"] == "none"
    assert (await client.get("/api/v1/cart")).json()["total_items"] == 3

    request = await chat(client, "Place order", review["session_id"], review_checkout=True)
    approved = await chat(client, "ஆம், ஆர்டர் செய்யுங்கள்", request["session_id"], review_checkout=True)
    assert approved["action_type"] == "order_placed"
    assert approved["detected_language"] == "ta-IN"
    assert "approval is pending" in completion.await_args.kwargs["messages"][0]["content"]


async def test_live_shopper_rechecks_payable_and_submits_once(client, monkeypatch, connect_test_visitor):
    await connect_test_visitor(client, "test-zepto-token")
    tool_calls = []
    payable = 5400
    payment_link = "https://pay.zeptonow.com/order/test"

    async def call_tool(_client, name, args, **_kwargs):
        tool_calls.append((name, args))
        if name == "view_cart":
            return {"response": {"structuredContent": {"items": [
                {"id": "milk", "name": "Milk", "price": 2500, "quantity": 2},
            ]}}}
        assert name == "create_online_payment_order"
        summary = {"toPayAmount": payable}
        if args["confirmOrder"]:
            summary.update(orderId="order-123", paymentLink=payment_link)
        return {"response": {"structuredContent": {"summary": summary}}}

    monkeypatch.setattr(ZeptoMCPClient, "call_tool", call_tool)
    review = await chat(client, "confirm order", review_checkout=True)
    assert review["action_type"] == "order_confirmation_requested"
    assert "2 × Milk" in review["reply_text"]
    assert "54.00 rupees" in review["reply_text"]
    assert tool_calls[-1][1]["confirmOrder"] is False

    payable = 5600
    stale = await chat(client, "yes", review["session_id"], review_checkout=True)
    assert stale["action_type"] == "order_confirmation_requested"
    assert "56.00 rupees" in stale["reply_text"]
    assert tool_calls[-1][1]["confirmOrder"] is False

    placed = await chat(client, "confirm order", review["session_id"], review_checkout=True)
    assert placed["action_type"] == "redirect_payment"
    assert placed["payment_link"] == payment_link
    assert placed["order_id"] == "order-123"
    duplicate = await chat(client, "confirm order", review["session_id"], review_checkout=True)
    assert duplicate["action_type"] == "none"
    assert sum(args.get("confirmOrder", False) for _, args in tool_calls) == 1


async def test_connected_shopper_can_ask_for_order_status(client, monkeypatch, connect_test_visitor):
    await connect_test_visitor(client, "test-zepto-token")
    completion = AsyncMock(side_effect=[
        {"choices": [{"message": {"tool_calls": [{
            "id": "tracking", "type": "function",
            "function": {"name": "get_order_detail", "arguments": {"orderId": "order-123"}},
        }]}}]},
        {"choices": [{"message": {"content": "Your order is being packed."}}]},
    ])
    monkeypatch.setattr(sarvam_client, "chat_completion", completion)
    call_tool = AsyncMock(return_value={"response": {"structuredContent": {"status": "PACKING"}}})
    monkeypatch.setattr(ZeptoMCPClient, "call_tool", call_tool)

    response = await chat(client, "Where is order order-123?", review_checkout=True)
    assert response["reply_text"] == "Your order is being packed."
    call_tool.assert_awaited_once_with("get_order_detail", {"orderId": "order-123"}, enforce_guardrail=True)
    tools = completion.await_args_list[0].kwargs["tools"]
    assert {"list_order_history", "get_order_detail", "check_payment_status"} <= {
        tool["function"]["name"] for tool in tools
    }


async def test_live_cash_on_delivery_requires_opt_in_and_fresh_review(client, monkeypatch, connect_test_visitor):
    await connect_test_visitor(client, "test-zepto-token")
    upstream = []
    original_post = httpx.AsyncClient.post

    async def mock_post(self, url, **kwargs):
        if "mcp.zepto.co.in" not in str(url):
            return await original_post(self, url, **kwargs)
        rpc = kwargs["json"]
        response = {}
        if rpc["method"] == "tools/call":
            tool = rpc["params"]
            if tool["name"] == "view_cart":
                response = {"items": [{"id": "milk", "name": "Milk", "price": 2500, "quantity": 2}]}
            elif tool["name"] in ("create_order", "create_online_payment_order"):
                upstream.append(tool)
                response = {"summary": {"toPayAmount": 5400}}
                if tool["arguments"]["confirmOrder"]:
                    response["summary"]["orderId"] = "cod-order-123"
        return httpx.Response(
            200, headers={"Mcp-Session-Id": "mcp-test"}, json={"result": {"structuredContent": response}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)
    shop_url = "/api/v1/shop"
    toggle_url = f"{shop_url}/cash-on-delivery"
    assert (await client.get(shop_url)).json()["cash_on_delivery_enabled"] is False
    review = await chat(client, "Place order", review_checkout=True)
    assert "pay online" in review["reply_text"]
    session = review["session_id"]

    enabled = await client.put(toggle_url, json={"enabled": True})
    assert enabled.json()["cash_on_delivery_enabled"] is True
    assert (await client.get(shop_url)).json()["cash_on_delivery_enabled"] is True

    refreshed = await chat(client, "yes", session, review_checkout=True)
    assert refreshed["action_type"] == "order_confirmation_requested"
    assert "pay cash" in refreshed["reply_text"]
    assert all(not call["arguments"]["confirmOrder"] for call in upstream)

    diagnostic = await client.post("/api/v1/zepto/mcp/call", json={"tool_name": "confirm_order_cod"})
    assert diagnostic.json()["order_confirmation_guardrail_active"] is True

    placed = await chat(client, "yes", session, review_checkout=True)
    assert placed["action_type"] == "order_placed"
    assert placed["order_id"] == "cod-order-123"
    assert placed["payment_link"] is None
    assert placed["demo_order"] is None
    assert "Pay cash when it arrives" in placed["reply_text"]
    confirmed = [call["name"] for call in upstream if call["arguments"]["confirmOrder"]]
    assert confirmed == ["create_order"]

    disabled = await client.put(toggle_url, json={"enabled": False})
    assert disabled.json()["cash_on_delivery_enabled"] is False
    cod = await client.post("/api/v1/cart/checkout", json={"confirm_order": True, "payment_method": "COD"})
    assert cod.status_code == 400
