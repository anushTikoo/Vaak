import json
from unittest.mock import AsyncMock

import pytest

from src.services.sarvam.client import sarvam_client
from src.services.zepto.demo_catalog import search_catalog


def completion(name=None, arguments=None):
    message = {"role": "assistant", "content": "I added it to your cart."}
    if name:
        message["tool_calls"] = [{
            "id": f"call_{name}", "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments)},
        }]
    return {"choices": [{"message": message}]}


@pytest.fixture
def configured_demo(monkeypatch):
    monkeypatch.setattr(sarvam_client, "api_key", "configured-test")
    chat = AsyncMock()
    monkeypatch.setattr(sarvam_client, "chat_completion", chat)
    monkeypatch.setattr(sarvam_client, "translate_text", AsyncMock(return_value=""))
    return chat


@pytest.mark.asyncio
async def test_demo_voice_search_then_add_returns_persisted_cart(client, configured_demo):
    await client.post("/api/v1/shop", json={"shop": "demo"})
    configured_demo.side_effect = [
        completion("search_multiple_products", {"queries": ["चावल", "प्याज"]}),
        completion("update_cart", {"cartItems": [
            {"productVariantId": "z_rice", "quantity": 1}, {"productVariantId": "z_onion", "quantity": 2},
        ]}),
    ]
    turn = (await client.post("/api/v1/chat/message", json={
        "message": "चावल और दो पैकेट प्याज जोड़ दीजिए", "generate_audio": False, "review_checkout": True,
    })).json()
    assert turn["tools_invoked"] == ["search_multiple_products", "update_cart"]
    assert turn["action_type"] == "cart_updated"
    cart = (await client.get("/api/v1/cart")).json()
    assert turn["updated_cart"] == cart
    assert [(i["product_id"], i["quantity"]) for i in cart["items"]] == [("z_rice", 1), ("z_onion", 2)]
    assert "Basmati Rice" in turn["reply_text"] and "Onions" in turn["reply_text"]


@pytest.mark.asyncio
async def test_demo_followup_recovers_missed_call_and_rejects_unknown_variant(client, configured_demo):
    await client.post("/api/v1/shop", json={"shop": "demo"})
    configured_demo.side_effect = [
        completion("search_products", {"query": "அரிசி"}), completion(),
        completion(), completion("update_cart", {"productVariantId": "z_rice", "quantity": 1}),
        completion("update_cart", {"cartItems": [
            {"productVariantId": "z_rice", "quantity": 4}, {"productVariantId": "unknown", "quantity": 1},
        ]}),
    ]

    async def say(message, session=None):
        return (await client.post("/api/v1/chat/message", json={
            "message": message, "session_id": session, "generate_audio": False,
        })).json()

    browse = await say("அரிசி இருக்கா?")
    assert "I added" not in browse["reply_text"]
    assert (await client.get("/api/v1/cart")).json()["items"] == []
    added = await say("इसे डाल दो", browse["session_id"])
    assert added["updated_cart"]["items"][0]["name"] == "Basmati Rice"
    assert "Basmati Rice [z_rice]" in configured_demo.await_args.kwargs["messages"][0]["content"]
    failed = await say("एक और डाल दो", browse["session_id"])
    assert failed["action_type"] != "cart_updated"
    assert failed["tool_logs"][-1]["status"] == "error"
    assert failed["updated_cart"] is None
    assert (await client.get("/api/v1/cart")).json() == added["updated_cart"]


def test_demo_search_aliases_and_missing_items():
    for query in ("चावल", "चावल।", "அரிசி", "బియ్యం", "chawal"):
        assert search_catalog(query, 1)[0]["productVariantId"] == "z_rice"
    assert search_catalog("unobtainium", 5) == []


@pytest.mark.asyncio
async def test_text_only_confirmation_never_changes_or_confirms_demo_cart(client, configured_demo):
    await client.post("/api/v1/shop", json={"shop": "demo"})
    configured_demo.side_effect = [completion(), completion()]
    turn = (await client.post("/api/v1/chat/message", json={
        "message": "इसे कार्ट में डाल दो", "generate_audio": False,
    })).json()
    assert turn["action_type"] == "none"
    assert "haven’t changed" in turn["reply_text"]
    assert (await client.get("/api/v1/cart")).json()["items"] == []
