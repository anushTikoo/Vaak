from unittest.mock import AsyncMock

import httpx
import pytest

from src.services.sarvam.client import sarvam_client
from src.services.zepto.client import ZeptoMCPClient

MILK = {
    "id": "milk-catalog-record", "productVariantId": "milk-variant", "storeProductId": "milk-store-product",
    "name": "Amul Lactose Free Milk 250 ml", "price": 3000, "packSize": "250 ml",
}
OAT = {
    "productVariantId": "oat-variant", "storeProductId": "oat-store-product",
    "name": "So Good Plant Based Oat Beverage", "price": 6700, "quantity": 1,
}


def completion(*, name=None, arguments=None, content=None):
    message = {"content": content} if name is None else {"tool_calls": [{
        "id": name,
        "type": "function",
        "function": {"name": name, "arguments": arguments},
    }]}
    return {"choices": [{"message": message}]}


@pytest.mark.parametrize(
    "scenario", ["verified", "details_lookup", "substituted", "missing_store_id", "conflicting_store_id"],
)
async def test_live_voice_add_uses_exact_product_and_confirms_verified_cart(
    client, monkeypatch, connect_test_visitor, scenario,
):
    await connect_test_visitor(client, "test-zepto-token")
    monkeypatch.setattr(ZeptoMCPClient, "_ensure_session", AsyncMock(return_value="test-session"))
    update = {"productVariantId": MILK["productVariantId"], "quantity": 1}
    if scenario == "conflicting_store_id":
        update["storeProductId"] = OAT["storeProductId"]
    model = AsyncMock(side_effect=[
        completion(name="search_products", arguments={"query": MILK["name"]}),
        completion(content=f"I found {MILK['name']}."),
        completion(name="update_cart", arguments=update),
    ])
    monkeypatch.setattr(sarvam_client, "chat_completion", model)
    mutations = []
    cart = []
    original_post = httpx.AsyncClient.post
    product = MILK.copy()
    if scenario in {"details_lookup", "missing_store_id"}:
        del product["storeProductId"]

    async def provider_post(self, url, **kwargs):
        if "mcp.zepto.co.in" not in str(url):
            return await original_post(self, url, **kwargs)
        tool = kwargs["json"]["params"]
        match tool["name"]:
            case "search_products":
                result = {"products": [product]}
            case "get_product_details":
                assert tool["arguments"]["product_variant_id"] == MILK["productVariantId"]
                result = {"product": MILK if scenario == "details_lookup" else product}
            case "update_cart":
                item = tool["arguments"]["cartItems"][0]
                mutations.append(item)
                matches = item["storeProductId"] == MILK["storeProductId"]
                cart[:] = [OAT if scenario == "substituted" or not matches else {**MILK, "quantity": 1}]
                result = {"success": True}
            case "view_cart":
                result = {"items": cart}
            case _:
                raise AssertionError(f"Unexpected tool {tool['name']}")
        return httpx.Response(200, json={"result": {"structuredContent": result}})

    monkeypatch.setattr(httpx.AsyncClient, "post", provider_post)

    async def chat(message, session_id=None):
        response = await client.post("/api/v1/chat/message", json={
            "message": message, "session_id": session_id, "generate_audio": False, "review_checkout": True,
        })
        assert response.status_code == 200
        return response.json()

    search = await chat(f"Find {MILK['name']}")
    assert search["suggested_products"][0]["product_id"] == MILK["productVariantId"]
    added = await chat("Add it", search["session_id"])
    assert model.await_count == 3
    context = model.await_args.kwargs["messages"][0]["content"]
    assert f"{MILK['name']} [{MILK['productVariantId']}]" in context
    displayed_cart = (await client.get("/api/v1/cart")).json()["items"]
    if scenario in {"verified", "details_lookup"}:
        assert displayed_cart[0]["name"] == MILK["name"]
        assert added["action_type"] == "cart_updated"
        assert MILK["name"] in added["spoken_text"]
    else:
        assert added["action_type"] != "cart_updated"
        assert "check your cart" in added["spoken_text"].lower()
        assert added["tool_logs"][0]["status"] == "error"
        if scenario == "substituted":
            assert displayed_cart[0]["name"] == OAT["name"]
        else:
            assert displayed_cart == []
            assert mutations == []
            return
    assert mutations == [{
        "productVariantId": MILK["productVariantId"], "storeProductId": MILK["storeProductId"], "quantity": 1,
    }]
