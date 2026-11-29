import io
import wave
from unittest.mock import AsyncMock

import httpx
import pytest

from src.services.sarvam.client import DEMO_VOICE_PHRASES, sarvam_client


async def chat(client, message, session_id=None):
    response = await client.post(
        "/api/v1/chat/message",
        json={"message": message, "session_id": session_id, "generate_audio": False},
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
    translation = AsyncMock(return_value="डेमो ऑर्डर हो गया है। अनुमानित समय १० मिनट है।")
    monkeypatch.setattr(sarvam_client, "chat_completion", completion)
    monkeypatch.setattr(sarvam_client, "translate_text", translation)

    placed = await chat(client, "मेरा ऑर्डर कर दो")
    assert placed["action_type"] == "order_placed"
    assert placed["payment_link"] is None
    assert placed["demo_order"]["eta_minutes"] == 10
    assert placed["detected_language"] == "hi-IN"
    assert placed["reply_text"] == translation.return_value
    assert "10 minutes" in translation.await_args.kwargs["text"]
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
