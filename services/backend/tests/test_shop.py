from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from src.core.config import settings
from src.core.visitors import COOKIE
from src.main import app
from src.services.sarvam.client import sarvam_client
from src.services.zepto.client import _live_clients

SHOP = "/api/v1/shop"
CART = "/api/v1/cart"
CHAT = "/api/v1/chat/message"
LOGIN = "/api/v1/auth/zepto/login"
CALLBACK = "/api/v1/auth/zepto/callback"
SAMPLE = {"message": "Add two packets of Nandini milk and brown bread", "generate_audio": False}


@pytest.mark.parametrize("key", ["", "your_sarvam_api_key_here"])
async def test_keyless_checkout_can_simulate_and_keep_cart(client, monkeypatch, key):
    async def no_network(*args, **kwargs):
        raise AssertionError("The keyless demo attempted a provider call")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", no_network)
    monkeypatch.setattr(sarvam_client, "api_key", key)

    assert (await client.get(SHOP)).json() == {
        "sarvam_configured": False, "shop": "demo", "zepto_available": False, "zepto_connected": False,
        "cash_on_delivery_enabled": False,
        "next_demo_phrase": "I need two litres of milk and six eggs",
    }
    assert (await client.get(LOGIN)).status_code == 409
    assert (await client.post(CHAT, json=SAMPLE)).status_code == 200
    assert (await client.get(CART)).json()["total_items"] == 3

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as new_browser:
        assert (await new_browser.get(CART)).json()["total_items"] == 0
        new_browser.cookies.set(COOKIE, client.cookies[COOKIE])
        assert (await new_browser.get(CART)).json()["total_items"] == 3


async def test_sarvam_key_prompts_for_shop_and_uses_real_chat_transport_for_demo(client, monkeypatch):
    await client.get(SHOP)
    await client.post(CHAT, json=SAMPLE)
    monkeypatch.setattr(sarvam_client, "api_key", "configured-test-key")
    assert (await client.get(SHOP)).json()["shop"] is None

    provider_calls = []
    original_post = httpx.AsyncClient.post

    async def provider_post(self, url, **kwargs):
        if "api.sarvam.ai" not in str(url):
            assert "zepto" not in str(url)
            return await original_post(self, url, **kwargs)
        assert kwargs["headers"]["api-subscription-key"] == "configured-test-key"
        provider_calls.append(kwargs["json"])
        if len(provider_calls) == 1:
            return httpx.Response(200, request=httpx.Request("POST", url), json={
                "choices": [{"message": {"tool_calls": [{
                    "id": "demo-tool", "type": "function",
                    "function": {
                        "name": "update_cart", "arguments": '{"productVariantId":"z_eggs_6pk","quantity":2}',
                    },
                }]}}],
            })
        return httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": "Added eggs."}}],
        })

    monkeypatch.setattr(httpx.AsyncClient, "post", provider_post)
    assert (await client.post(SHOP, json={"shop": "demo"})).json()["shop"] == "demo"
    assert (await client.get(CART)).json()["total_items"] == 3
    assert (await client.post(CHAT, json={"message": "Add eggs", "generate_audio": False})).status_code == 200
    # The cart tool supplies the confirmation directly from the persisted basket.
    assert len(provider_calls) == 1
    assert (await client.get(CART)).json()["total_items"] == 5
    assert (await client.get(SHOP)).json()["shop"] == "demo"


async def test_zepto_oauth_is_visitor_scoped_and_durable(client, monkeypatch):
    monkeypatch.setattr(sarvam_client, "api_key", "configured-test-key")
    monkeypatch.setattr(settings, "ZEPTO_REDIRECT_URI", "https://vaak.example/api/v1/auth/zepto/callback")
    client.base_url = "https://test"
    auth = await client.get(LOGIN)
    params = parse_qs(urlparse(auth.headers["location"]).query)
    assert params["redirect_uri"] == [settings.ZEPTO_REDIRECT_URI]
    callback = f"{CALLBACK}?code=test-code&state={params['state'][0]}"
    original_post = httpx.AsyncClient.post

    async def provider_post(self, url, **kwargs):
        if url == "https://auth.zepto.co.in/token":
            assert kwargs["data"]["redirect_uri"] == settings.ZEPTO_REDIRECT_URI
            return httpx.Response(200, request=httpx.Request("POST", url), json={
                "access_token": "visitor-specific-token", "refresh_token": "visitor-refresh-token",
            })
        if "mcp.zepto.co.in" in str(url):
            assert kwargs["headers"]["Authorization"] == "Bearer visitor-specific-token"
            return httpx.Response(200, headers={"Mcp-Session-Id": "test"}, json={
                "result": {"items": [{"product_id": "live_item", "quantity": 1, "name": "Live item", "price": 20}]},
            })
        return await original_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", provider_post)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://test") as second:
        assert (await second.get(callback)).status_code == 400
        assert (await client.get(callback)).status_code == 200
        assert (await client.get(SHOP)).json()["shop"] == "live"
        assert (await second.get(SHOP)).json()["shop"] is None
        assert (await second.get(CART)).json()["total_items"] == 0

        _live_clients.clear()
        assert (await client.get(CART)).json()["items"][0]["product_id"] == "live_item"
        assert (await client.post(SHOP, json={"shop": "demo"})).json()["shop"] == "demo"
        assert (await client.get(CART)).json()["total_items"] == 0
        assert (await client.post(SHOP, json={"shop": "live"})).json()["shop"] == "live"


async def test_invalid_sarvam_key_reports_configuration_error(client, monkeypatch):
    monkeypatch.setattr(sarvam_client, "api_key", "invalid-test-key")
    original_post = httpx.AsyncClient.post

    async def provider_post(self, url, **kwargs):
        if "api.sarvam.ai" in str(url):
            return httpx.Response(401, request=httpx.Request("POST", url))
        return await original_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "post", provider_post)
    await client.post(SHOP, json={"shop": "demo"})
    response = await client.post(CHAT, json=SAMPLE)
    assert response.status_code == 503
    assert "Sarvam rejected the configured key" in response.json()["error"]["message"]
    assert (await client.get(SHOP)).json()["shop"] == "demo"


async def test_mock_microphone_progress_is_private_to_each_visitor(client):
    import io
    import wave

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(bytes(32000))

    async def transcribe(browser):
        response = await browser.post(
            "/api/v1/voice/transcribe",
            files={"audio": ("sample.wav", buffer.getvalue(), "audio/wav")},
        )
        assert response.status_code == 200
        return response.json()["transcript"]

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as second:
        assert await transcribe(client) == "I need two litres of milk and six eggs"
        assert await transcribe(client) == "Yes, add them to my cart"
        assert await transcribe(second) == "I need two litres of milk and six eggs"
