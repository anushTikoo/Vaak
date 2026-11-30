# Vaak (वाक्) — API Interface Contracts

All endpoints are served by the FastAPI backend (`services/backend/src/main.py`).

- **Direct Local Backend**: `http://localhost:8000` (Swagger UI at `/docs`, ReDoc at `/redoc`)
- **Docker Compose Proxy**: `http://localhost:3000` (Nginx proxies `/api/*` and `/health` to the backend container)

### Visitor Session Context

All `/api/v1/*` routes (except `/api/v1/health`) pass through the visitor middleware:
- **Web clients**: receive an HttpOnly `vaak_visitor` cookie.
- **Native clients**: send and read the `X-Vaak-Visitor` header.

---

## 1. Health & Status

### `GET /health`
Returns root service health.
- **Response `200 OK`**:
```json
{
  "status": "healthy",
  "service": "vaak-backend",
  "environment": "development"
}
```

### `GET /api/v1/health`
Detailed subsystem health and integration configuration status.
- **Response `200 OK`**:
```json
{
  "status": "healthy",
  "version": "v1",
  "integrations": {
    "sarvam": "configured",
    "zepto_mcp": "ready",
    "database": "unconfigured"
  }
}
```
*(When `SARVAM_API_KEY` is unset, `sarvam` reports `"development_mock"`.)*

---

## 2. User & Session

### `GET /api/v1/me`
Retrieves the current user profile and Zepto authentication state.
- **Response `200 OK`**:
```json
{
  "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "phone_number": "+91 98765 43210",
  "is_zepto_authenticated": false,
  "preferred_language": "en-IN"
}
```

---

## 3. Shop Mode & Payment Preferences

### `GET /api/v1/shop`
Returns current shop selection, Sarvam configuration status, Zepto connection state, opt-in Cash on Delivery status, and `next_demo_phrase` when running without a Sarvam key.
- **Response `200 OK`**:
```json
{
  "sarvam_configured": true,
  "shop": "live",
  "zepto_available": true,
  "zepto_connected": true,
  "cash_on_delivery_enabled": false
}
```

### `POST /api/v1/shop`
Switches between `"demo"` and `"live"` shops (`409 Conflict` if `SARVAM_API_KEY` is missing or Zepto is not yet connected for `"live"`).
- **Request Body**:
```json
{
  "shop": "demo"
}
```

### `PUT /api/v1/shop/cash-on-delivery`
Enables or disables opt-in Cash on Delivery for the authenticated live Zepto visitor (`409 Conflict` if not in connected live shop).
- **Request Body**:
```json
{
  "enabled": true
}
```

---

## 4. Zepto PKCE OAuth

### `GET /api/v1/auth/zepto/login` & `POST /api/v1/auth/zepto/login`
Generates a PKCE (`S256`) Zepto authorization URL (`https://auth.zepto.co.in/authorize`).
- `GET` responds with a `307`/`302` redirect to Zepto login.
- `POST` performs a **preflight HTTP check** of the authorization URL before committing the PKCE session. It returns JSON: `{"url": "https://auth.zepto.co.in/authorize?..."}` on success.
  - Returns `403` with `{"detail": "Zepto hasn't approved this website yet. Sign-in will be available once it does."}` if the authorization server returns a `domain_not_whitelisted` error.
  - Returns `502` if the Zepto authorization endpoint is unreachable during the preflight check.

### `GET /api/v1/auth/zepto/callback`
OAuth callback (`code` and `state` query parameters) that exchanges the authorization code at `https://auth.zepto.co.in/token`, persists tokens in SQLite, switches the visitor to `"live"` shop, and returns an HTML confirmation page.

### `GET /api/v1/auth/zepto/status`
Returns whether the active visitor is authenticated against Zepto MCP:
```json
{
  "is_authenticated": false,
  "endpoint": "https://mcp.zepto.co.in/mcp"
}
```

---

## 5. Voice Infrastructure

### `POST /api/v1/voice/session`
Initiates a new voice session.
- **Request Body**: `{"language_code": "auto"}`
- **Response `200 OK`**:
```json
{
  "session_id": "c1f729f2-2ea9-42b4-82a1-fae792b0fa1a",
  "ws_endpoint": "/api/v1/voice/stream",
  "status": "ready",
  "active_language": "auto"
}
```

### `POST /api/v1/voice/transcribe`
Multipart upload (`audio: UploadFile`, optional query params `session_id` and `language`, default `"auto"`). Pre-validates audio duration/format before calling Sarvam STT; in keyless demo mode, cycles through `DEMO_VOICE_PHRASES` and includes `next_demo_phrase`.
- **Response `200 OK`**:
```json
{
  "session_id": "c1f729f2-2ea9-42b4-82a1-fae792b0fa1a",
  "transcript": "I need two litres of milk and six eggs",
  "detected_language": "en-IN",
  "confidence": 0.95,
  "next_demo_phrase": "Yes, add them to my cart"
}
```

### `POST /api/v1/voice/simulate`
Query param `query` (default `"Add 2 Nandini milk and bread to my cart"`). Simulates transcription and language detection for diagnostics.

### `POST /api/v1/voice/tts`
Synthesizes WAV speech (base64-encoded) via Sarvam `bulbul:v4-flash` or offline Piper / eSpeak NG in demo mode.
- **Request Body**: `{"text": "Added to your cart.", "language": "en-IN"}`
- **Response `200 OK`**: `{"audio_base64": "...", "format": "wav"}`

---

## 6. Conversational Chat & Intent

### `POST /api/v1/chat/message`
Processes natural language input, executes up to 2 Zepto MCP / Demo Shop tool calls, optionally synthesizes spoken audio, and returns visual product cards, checkout state, and an inline cart update.
- **Request Body**:
```json
{
  "session_id": "c1f729f2-2ea9-42b4-82a1-fae792b0fa1a",
  "message": "I need two litres of milk and six eggs",
  "language": "auto",
  "generate_audio": true,
  "review_checkout": false
}
```
- **Response `200 OK`**:
```json
{
  "session_id": "c1f729f2-2ea9-42b4-82a1-fae792b0fa1a",
  "reply_text": "I found Amul Taaza Toned Fresh Milk and Eggoz White Eggs. Should I add them to your cart?",
  "spoken_text": "I found Amul Taaza milk and Eggoz eggs. Should I add them to your cart?",
  "suggested_products": [
    {
      "product_id": "z_milk_toned_1l",
      "name": "Amul Taaza Toned Fresh Milk",
      "price": 54.0,
      "pack_size": "1 L",
      "image_url": "https://cdn.zeptonow.com/catalog/milk.jpg",
      "is_available": true
    }
  ],
  "action_type": "clarification_needed",
  "detected_language": "en-IN",
  "audio_base64": null,
  "order_guardrail_active": false,
  "tools_invoked": ["search_multiple_products"],
  "tool_logs": [],
  "payment_link": null,
  "order_id": null,
  "reviewed_cart": null,
  "demo_order": null,
  "updated_cart": null
}
```

**Key Response Fields:**

| Field | Type | Description |
| --- | --- | --- |
| `action_type` | string | `"none"`, `"cart_updated"`, `"clarification_needed"`, `"redirect_payment"`, or `"order_placed"` |
| `updated_cart` | Cart \| null | When non-null, carries the refreshed cart state inline after a cart mutation — the client can apply this directly without a separate `GET /api/v1/cart` call. Present for both Demo Shop and Live Zepto cart mutations. |
| `payment_link` | string \| null | Zepto HTTPS payment URL for UPI redirect checkout (`action_type: "redirect_payment"`). |
| `reviewed_cart` | object \| null | Cart snapshot included in checkout review confirmations. |
| `demo_order` | object \| null | Simulated order result for Demo Shop mode. |

### `GET /api/v1/chat/history/{session_id}`
Retrieves recent conversational turns stored in memory for a session.

### `DELETE /api/v1/chat/history/{session_id}`
Clears conversational memory for a session.

---

## 7. Shopping Cart & Checkout

### `GET /api/v1/cart`
Returns the active shopping cart and calculated INR subtotal (query param `refresh: bool = false` bypasses the 60-second TTL cache in live Zepto mode).
- **Response `200 OK`**:
```json
{
  "items": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "product_id": "z_milk_toned_1l",
      "name": "Amul Taaza Toned Fresh Milk",
      "quantity": 2,
      "unit_price": 54.0,
      "total_price": 108.0,
      "image_url": "https://cdn.zeptonow.com/catalog/milk.jpg",
      "pack_size": "1 L"
    }
  ],
  "currency": "INR",
  "subtotal": 108.0,
  "total_items": 2
}
```

### `POST /api/v1/cart/items`
Adds an item to the cart (`201 Created`).

### `PATCH /api/v1/cart/items/{item_id}`
Updates item quantity. Setting `quantity: 0` removes the item. In Live Zepto mode, mutations are verified against the actual Zepto cart after the MCP call completes (`apply_live_cart_update()`); a `502` is returned if Zepto's cart state does not reflect the requested change.

### `DELETE /api/v1/cart/items/{item_id}`
Removes an item from the cart. In Live Zepto mode this delegates directly to `PATCH /api/v1/cart/items/{item_id}` with `quantity: 0`, unifying the removal path with quantity-based updates.

### `POST /api/v1/cart/checkout`
Previews (`confirm_order: false`) or submits (`confirm_order: true`) a Demo Shop or live Zepto order (`payment_method`: `"UPI"` or `"COD"`, `rider_tip`: integer INR). Live `"COD"` confirmations require opt-in Cash on Delivery enabled via `PUT /api/v1/shop/cash-on-delivery`. Live `"UPI"` confirmations return a `payment_link` for redirect to Zepto's payment page.

### `GET /api/v1/cart/checkout/{order_id}/status`
Checks payment status for a live Zepto order (`403` when not connected to Zepto).

---

## 8. Orders

### `GET /api/v1/orders`
Retrieves past order records (currently returns `[]`).

---

## 9. Zepto MCP Diagnostics (Developer Mode)

### `GET /api/v1/zepto/mcp/tools`
Lists all registered Zepto MCP tool definitions, schemas, and auth status.

### `GET /api/v1/zepto/mcp/ping`
Measures upstream reachability and latency to `https://mcp.zepto.co.in/mcp` (`403` if unauthenticated).

### `POST /api/v1/zepto/mcp/call`
Executes a single Zepto MCP tool call with JSON-RPC payload tracking (`tool_name`, `arguments`, `force_upstream`).

### `POST /api/v1/zepto/mcp/run-all-tests`
Runs non-destructive Zepto MCP tools (excluding order creation/confirmation tools) and returns an aggregate pass/fail timing report.