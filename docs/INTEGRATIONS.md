# Vaak (वाक्) — External Integrations & Providers

This document details the technical specifications, security models, and behavior of Vaak's external integrations and local fallbacks.

---

## 1. Sarvam AI (Voice & Indic Intelligence)

Sarvam provides speech-to-text, text-to-speech, and conversational reasoning tailored for Indian languages and accents (`services/backend/src/services/sarvam/client.py`).

### A. Speech-to-Text (STT)
- **Model**: `saaras:v4`
- **Configured Streaming Endpoint**: `wss://api.sarvam.ai/speech-to-text-realtime/ws` (`SARVAM_STT_ENDPOINT`)
- **Features**: Automatic language detection across Indian English and 10 regional Indic languages (`hi-IN`, `bn-IN`, `gu-IN`, `kn-IN`, `mr-IN`, `pa-IN`, `ta-IN`, `te-IN`, `ml-IN`, `od-IN` / `or-IN`).
- **Billing Guardrail**: Uploaded audio is pre-validated locally (`services/backend/src/utils/audio_validator.py`) before calling Sarvam STT to prevent billing on empty, silent, or corrupted clips.

### B. Text-to-Speech (TTS)
- **Model**: `bulbul:v4-flash`
- **Configured Streaming Endpoint**: `wss://api.sarvam.ai/text-to-speech/ws` (`SARVAM_TTS_ENDPOINT`)
- **Speaker Mapping & Caching**: `LANGUAGE_SPEAKER_MAP` maps detected language codes to regional speakers and caches up to 256 synthesized responses in an in-memory LRU cache (`_audio_cache`).

### C. Conversational LLM
- **Primary Model**: `sarvam-105b-conversations` (`SARVAM_LLM_MODEL`)
- **Role**: Intent extraction and structured tool calling (`MAX_TOOL_CALLS_PER_TURN = 2`) for product search, cart viewing/updates, address/serviceability lookup, order tracking, and checkout.
- **Elderly-First Persona & Guardrail**: `VAAK_105B_SYSTEM_PROMPT` instructs Vaak to keep spoken responses concise (`<= 350` chars / 1–2 sentences), warm, and free of technical jargon while backend business rules enforce pricing and checkout transitions deterministically.
- **Demo Shop Context Injection**: In `configured_demo` mode (Sarvam key set, Demo Shop selected), the system prompt is extended with the current cart quantities and the full demo catalog context. Tool call routing uses retry logic to recover from unexpected LLM responses.

### D. Keyless Offline Demo Fallback
When `SARVAM_API_KEY` is unset or empty:
- **STT**: Cycles through the 3-turn `DEMO_VOICE_PHRASES` sequence per visitor (`"I need two litres of milk and six eggs"`, `"Yes, add them to my cart"`, `"Place order"`).
- **TTS**: Synthesizes English replies locally using Piper (`en_US-ljspeech-high.onnx`, bundled in `services/backend/Dockerfile`) and falls back to `espeak-ng` for other languages or local non-Docker setups.

---

## 2. Zepto MCP (Quick Commerce Integration)

### A. Specification & Endpoint
- **Repository**: [https://github.com/zeptonow/mcp](https://github.com/zeptonow/mcp)
- **Hosted MCP Endpoint**: `https://mcp.zepto.co.in/mcp` (`ZEPTO_MCP_ENDPOINT`)
- **Client Implementation**: `services/backend/src/services/zepto/client.py`

### B. Authentication (OAuth 2.0 PKCE)
- Zepto sign-in uses **OAuth 2.0 Authorization Code Flow with PKCE (`S256`)** via `https://auth.zepto.co.in/authorize` and `https://auth.zepto.co.in/token` (`services/backend/src/api/routes/auth.py`).
- Uses the public PKCE client ID (`ZEPTO_CLIENT_ID`, no client secret required locally) and `ZEPTO_REDIRECT_URI` (default `http://localhost:8000/api/v1/auth/zepto/callback`).
- **Preflight Authorization Check**: `POST /api/v1/auth/zepto/login` performs a preflight HTTP check (`_check_authorization_url`) of the generated authorization URL before committing the PKCE session. If Zepto's authorization server returns a `domain_not_whitelisted` error (HTTP 403), the endpoint returns `403` with `"Zepto hasn't approved this website yet. Sign-in will be available once it does."` — surfaced in the app as a `connectionWarning`. If the endpoint is unreachable, a `502` is returned. This check runs with an `AbortController`-based timeout and is cancellable on the client side.
- Pending PKCE verifier/state pairs expire after 10 minutes (`600s`). Access and refresh tokens are persisted on the backend in SQLite and refreshed automatically on `401` responses.
- **Security Invariant**: Never expose Zepto OAuth tokens or visitor secrets to the mobile/web client.

### C. Cart Synchronization & Caching
Investigated GitHub issues on Zepto MCP (`#21`, `#62`, `#74`) showed session/cart scoping and sync delays between MCP clients and the consumer Zepto app.
**Vaak Solution**:
- **Demo Shop**: Uses an authoritative SQLite-backed cart per visitor (`visitors.sqlite3` via `sandbox_cart`). The catalog is defined in `services/backend/src/services/zepto/demo_catalog.py` with 40+ grocery items spanning vegetables, fruits, dairy, grains, pulses, oils, and spices. Each item carries multilingual search aliases in Hindi, Tamil, Telugu, Bengali, Marathi, Punjabi, Gujarati, Kannada, Malayalam, and Odia — enabling natural queries like *"pyaaz"*, *"doodh"*, *"tamatar"*, *"chawal"*, *"dal"*, *"anda"*, *"sabji"*.
- **Live Zepto Shop**: Caches `view_cart` results for 60 seconds (`_CART_CACHE_TTL_SECONDS = 60.0`) to avoid rate-limiting upstream dark stores, invalidates on mutations (`update_cart`, `checkout`), and exposes explicit `refresh=true` reloads.
- **Live Cart Verification** (`apply_live_cart_update()`): All cart mutations in Live Zepto mode use a lock + post-mutation verification step. After calling `update_cart` on the MCP server, Vaak re-fetches the cart and compares the result to confirm the change was actually reflected before reporting success. If there is a mismatch, a `502` is returned. The `updated_cart` field on `ChatMessageResponse` carries the verified cart state inline, eliminating the need for a separate `GET /api/v1/cart` round-trip after cart mutations.

### D. Checkout & Opt-In Cash on Delivery
- **Online Payment (Default)**: Uses `create_online_payment_order` and returns Zepto's HTTPS `payment_link` so the shopper completes payment via UPI on an external app (GooglePay, PhonePe, etc.). The voice assistant goes silent during this redirect — the user must enter their UPI PIN independently. Payment status is polled via `check_payment_status`.
- **Opt-In Cash on Delivery (COD)**: Users in a connected live Zepto shop can toggle **Cash on Delivery** on in the bottom-right footer (`PUT /api/v1/shop/cash-on-delivery`). When enabled, confirmed checkouts call `create_order` with `payment_method="COD"`. Important caveats:
  - COD delivery riders may not carry exact change. If that happens, the user must scan the rider's UPI QR code — which also requires UPI familiarity.
  - Quick-commerce platforms (including Zepto) sometimes temporarily disable COD. When disabled, the online UPI payment flow applies.
- **Diagnostic Guardrail**: Raw/diagnostic MCP tool calls in Developer Mode keep `order_confirmation_guardrail_enabled = True`, preventing accidental live order placement from test runs.

---

## 3. Persistence (SQLite Today, Neon PostgreSQL Planned)

- **Current Implementation**: Python `sqlite3` (`services/backend/src/core/visitors.py`) storing `visitors`, `mock_voice_turns`, and `cash_on_delivery_preferences` in `VISITOR_DB_PATH` (`var/visitors.sqlite3` locally, `/app/var/visitors.sqlite3` in Docker Compose's `visitor-data` volume).
- **Future Edge Deployment**: `DATABASE_URL` is reserved in `services/backend/src/core/config.py` for Neon Serverless PostgreSQL + Cloudflare Hyperdrive; `asyncpg` is not yet included in `services/backend/pyproject.toml`.
- **Payment Data**: No payment card numbers, CVVs, or UPI PINs are ever stored by Vaak.