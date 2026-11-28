from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes import auth, cart, chat, health, me, orders, shop, voice, zepto_mcp
from src.core.config import settings
from src.core.errors import VaakException, generic_exception_handler, vaak_exception_handler
from src.core.visitors import COOKIE, find_or_create_visitor, visitor_id

app = FastAPI(
    title="Vaak API",
    description="Voice-first AI conversational commerce backend for Zepto",
    version="0.1.0",
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Vaak-Visitor"],
)

@app.middleware("http")
async def load_visitor(request: Request, call_next):
    if not request.url.path.startswith("/api/v1/") or request.url.path == "/api/v1/health":
        return await call_next(request)

    if request.method == "OPTIONS":
        return await call_next(request)

    native = request.headers.get("X-Vaak-Visitor")
    identifier, created = find_or_create_visitor(native or request.cookies.get(COOKIE))
    context = visitor_id.set(identifier)
    try:
        response = await call_next(request)
    finally:
        visitor_id.reset(context)

    response.headers["Cache-Control"] = "no-store"
    if native is not None:
        response.headers["X-Vaak-Visitor"] = identifier
    elif created:
        response.set_cookie(
            COOKIE, identifier, max_age=365 * 86400, httponly=True,
            samesite="lax", secure=request.url.scheme == "https" or settings.ZEPTO_REDIRECT_URI.startswith("https://"),
        )
    return response


# Register exception handlers
app.add_exception_handler(VaakException, vaak_exception_handler)
app.add_exception_handler(Exception, generic_exception_handler)

# Mount API routers
app.include_router(health.router)
app.include_router(me.router)
app.include_router(voice.router)
app.include_router(chat.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(auth.router)
app.include_router(shop.router)
app.include_router(zepto_mcp.router)

# Cloudflare Python Workers ASGI Entrypoint
try:
    from workers import asgi

    Default = asgi.entrypoint(app)
except ImportError:
    # Running outside Cloudflare Workers (e.g. local Uvicorn)
    Default = None
