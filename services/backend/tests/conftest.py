import pytest
from httpx import ASGITransport, AsyncClient

from src.api.routes import cart as cart_routes
from src.core.config import settings
from src.core.visitors import COOKIE, connect_zepto
from src.main import app


@pytest.fixture(autouse=True)
def prevent_external_api_token_consumption(monkeypatch):
    """Ensure automated tests never consume live Sarvam AI API tokens or cloud credits."""
    from src.services.sarvam.client import sarvam_client
    from src.services.zepto.client import zepto_client

    monkeypatch.setattr(sarvam_client, "api_key", "mock_dev_key")
    monkeypatch.setattr(zepto_client, "access_token", None)
    monkeypatch.setattr(zepto_client, "refresh_token", None)


@pytest.fixture(autouse=True)
def reset_development_cart():
    """Keep tests independent from the process-wide development cart."""
    cart_routes._DEVELOPMENT_CART.items.clear()
    yield
    cart_routes._DEVELOPMENT_CART.items.clear()


@pytest.fixture(autouse=True)
def visitor_database(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "VISITOR_DB_PATH", str(tmp_path / "visitors.sqlite3"))


@pytest.fixture
def connect_test_visitor(monkeypatch):
    from src.services.sarvam.client import sarvam_client

    async def connect(client, access_token):
        monkeypatch.setattr(sarvam_client, "api_key", "test-configured-sarvam")
        await client.get("/api/v1/shop")
        connect_zepto(client.cookies[COOKIE], access_token, None)

    return connect


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
