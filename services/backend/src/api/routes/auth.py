import base64
import hashlib
import secrets
import time
from dataclasses import dataclass
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from src.core.config import settings
from src.core.visitors import connect_zepto, visitor_id, visitor_shop
from src.services.sarvam.client import sarvam_client

router = APIRouter(prefix="/api/v1/auth/zepto", tags=["Zepto Auth"])


@dataclass
class PendingLogin:
    visitor: str
    verifier: str
    expires_at: float
    native: bool


_ACTIVE_PKCE_SESSIONS: dict[str, PendingLogin] = {}


def _generate_code_challenge(code_verifier: str) -> str:
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _prepare_login(request: Request) -> tuple[str, str, PendingLogin]:
    visitor = visitor_id.get()
    if not sarvam_client.is_configured or not settings.ZEPTO_CLIENT_ID or not visitor:
        raise HTTPException(409, "Zepto sign-in is unavailable.")

    now = time.monotonic()
    for state, pending in list(_ACTIVE_PKCE_SESSIONS.items()):
        if pending.expires_at <= now:
            _ACTIVE_PKCE_SESSIONS.pop(state)

    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(32)
    pending = PendingLogin(
        visitor, verifier, now + 600, "X-Vaak-Visitor" in request.headers,
    )
    params = urlencode({
        "response_type": "code",
        "client_id": settings.ZEPTO_CLIENT_ID,
        "redirect_uri": settings.ZEPTO_REDIRECT_URI,
        "scope": "tools:read tools:write dev.ucp.shopping.cart:manage dev.ucp.shopping.catalog.search:read",
        "code_challenge": _generate_code_challenge(verifier),
        "code_challenge_method": "S256",
        "state": state,
    })
    return f"https://auth.zepto.co.in/authorize?{params}", state, pending


async def _check_authorization_url(url: str) -> None:
    unavailable = "Could not check Zepto sign-in. Try again in a moment."
    try:
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
            response = await client.get(url)
    except httpx.RequestError as exc:
        raise HTTPException(502, unavailable) from exc

    if response.is_success:
        return

    location = response.headers.get("location")
    if response.is_redirect and location:
        target = urlsplit(urljoin(url, location))
        params = parse_qs(target.query)
        if target.scheme == "https" and target.netloc == "auth.zepto.co.in":
            if target.path == "/error" and params.get("message") == ["domain_not_whitelisted"]:
                raise HTTPException(
                    403, "Zepto hasn’t approved this website yet. Sign-in will be available once it does.",
                )
            if target.path != "/error" and "error" not in params:
                return

    raise HTTPException(502, unavailable)


@router.get("/login")
async def zepto_login(request: Request):
    url, state, pending = _prepare_login(request)
    _ACTIVE_PKCE_SESSIONS[state] = pending
    return RedirectResponse(url)


@router.post("/login")
async def start_zepto_login(request: Request):
    url, state, pending = _prepare_login(request)
    await _check_authorization_url(url)
    _ACTIVE_PKCE_SESSIONS[state] = pending
    return {"url": url}


@router.get("/callback", response_class=HTMLResponse)
async def zepto_callback(code: str = Query(...), state: str = Query(...)):
    if not sarvam_client.is_configured:
        raise HTTPException(409, "Zepto sign-in is unavailable.")
    pending = _ACTIVE_PKCE_SESSIONS.get(state)
    if (
        not pending
        or pending.expires_at <= time.monotonic()
        or (not pending.native and pending.visitor != visitor_id.get())
    ):
        raise HTTPException(400, "Invalid or expired OAuth state")
    _ACTIVE_PKCE_SESSIONS.pop(state)

    data = {
        "grant_type": "authorization_code",
        "client_id": settings.ZEPTO_CLIENT_ID,
        "code": code,
        "redirect_uri": settings.ZEPTO_REDIRECT_URI,
        "code_verifier": pending.verifier,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post("https://auth.zepto.co.in/token", data=data)
            response.raise_for_status()
            tokens = response.json()
        access_token = tokens["access_token"]
        if not isinstance(access_token, str) or not access_token:
            raise ValueError("Empty access token")
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return HTMLResponse(
            "<h1>Zepto sign-in failed</h1><p>Return to Vaak to try again or use the demo shop.</p>",
            status_code=400,
        )

    connect_zepto(pending.visitor, access_token, tokens.get("refresh_token"))
    return HTMLResponse(
        "<h1>Connected to Zepto</h1><p>Close this window and return to Vaak.</p>",
        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
    )


@router.get("/status")
async def zepto_status():
    shop, access_token, _ = visitor_shop()
    return {
        "is_authenticated": sarvam_client.is_configured and shop == "live" and bool(access_token),
        "endpoint": settings.ZEPTO_MCP_ENDPOINT,
    }
