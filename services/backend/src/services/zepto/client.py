import asyncio
import contextlib
import json
import time
from collections import OrderedDict
from contextvars import ContextVar
from typing import Any

import httpx

from src.core.config import settings
from src.core.logging import logger
from src.core.visitors import cash_on_delivery_enabled, refresh_zepto, sandbox_cart, visitor_id, visitor_shop
from src.schemas.cart import Cart, CartItem
from src.services.sarvam.client import sarvam_client

CART_UPDATE_TOOLS = frozenset({"update_cart", "add_to_cart", "remove_from_cart"})


def product_variant_id(product: dict[str, Any]) -> str:
    return str(
        product.get("productVariantId") or product.get("variantId") or product.get("product_variant_id")
        or product.get("product_id") or product.get("id") or ""
    )


def store_product_id(product: dict[str, Any]) -> str:
    return str(product.get("storeProductId") or product.get("store_product_id") or "")


def _is_truthy(val: Any) -> bool:
    """Safely check if a value is truthy, correctly parsing strings like 'false', '0', etc."""
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val != 0
    if isinstance(val, str):
        return val.strip().lower() in ("true", "1", "yes", "y", "t")
    return bool(val)





# Universal Commerce Protocol (UCP) / Official Zepto MCP Tool Definitions
ZEPTO_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "search_products",
        "category": "Catalog & Search",
        "description": "Search for ONE concrete purchasable product in the Zepto dark store catalog.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search keyword (e.g. 'Amul Milk', 'Bread')"},
                "pageNumber": {"type": "integer", "description": "Page number (default: 1)", "default": 1},
            },
            "required": ["query"],
        },
        "default_input": {"query": "Amul Milk"},
    },
    {
        "name": "search_multiple_products",
        "category": "Catalog & Search",
        "description": "Search for multiple different products simultaneously (e.g. ['diet coke', 'chips']).",
        "parameters": {
            "type": "object",
            "properties": {
                "queries": {
                    "type": "array",
                    "description": "Array of product search queries",
                    "items": {"type": "string"},
                },
                "pageNumber": {"type": "integer", "description": "Page number (default: 1)", "default": 1},
            },
            "required": ["queries"],
        },
        "default_input": {"queries": ["Amul Milk", "Brown Bread"]},
    },
    {
        "name": "get_past_order_items",
        "category": "Catalog & Search",
        "description": "Retrieve unique products ordered in the user's last 30+ orders, sorted by frequency.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
        "default_input": {},
    },
    {
        "name": "get_product_details",
        "category": "Catalog & Search",
        "description": "Fetch live metadata, pricing, inventory, and nutrition for a specific product SKU / variant.",
        "parameters": {
            "type": "object",
            "properties": {
                "product_variant_id": {"type": "string", "description": "Unique product variant UUID"},
            },
            "required": ["product_variant_id"],
        },
        "default_input": {"product_variant_id": "23037033-b0ab-4109-82b6-30f3a2a2cf84"},
    },
    {
        "name": "list_saved_addresses",
        "category": "Location & Store",
        "description": "List all saved customer delivery addresses for the authenticated user.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
        "default_input": {},
    },
    {
        "name": "select_saved_address",
        "category": "Location & Store",
        "description": "Select a delivery address and automatically bind the serving dark store ID for this session.",
        "parameters": {
            "type": "object",
            "properties": {
                "addressId": {"type": "string", "description": "Saved address ID UUID"},
            },
            "required": ["addressId"],
        },
        "default_input": {"addressId": "542e3f92-a25d-4092-96fb-6ce406534a56"},
    },
    {
        "name": "get_location_serviceability",
        "category": "Location & Store",
        "description": "Check if Zepto services a location and retrieve nearest dark store details.",
        "parameters": {
            "type": "object",
            "properties": {
                "latitude": {"type": "number", "description": "Latitude coordinate", "default": 19.0191},
                "longitude": {"type": "number", "description": "Longitude coordinate", "default": 72.8552},
            },
            "required": ["latitude", "longitude"],
        },
        "default_input": {"latitude": 19.0191, "longitude": 72.8552},
    },
    {
        "name": "select_store",
        "category": "Location & Store",
        "description": "Select a specific dark store ID for the current shopping session.",
        "parameters": {
            "type": "object",
            "properties": {
                "storeId": {"type": "string", "description": "Dark store UUID"},
                "latitude": {"type": "number", "description": "Latitude coordinate (optional)"},
                "longitude": {"type": "number", "description": "Longitude coordinate (optional)"},
            },
            "required": ["storeId"],
        },
        "default_input": {"storeId": "a3fa87d4-5821-486e-8c3b-0fafa5a71405"},
    },
    {
        "name": "get_user_details",
        "category": "Account & Profile",
        "description": "Fetch authenticated user's profile details including name, verification, and status.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
        "default_input": {},
    },
    {
        "name": "view_cart",
        "category": "Cart Management",
        "description": "View current user cart contents, item breakdown, savings, and delivery fees.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
        "default_input": {},
    },
    {
        "name": "update_cart",
        "category": "Cart Management",
        "description": "Add, modify quantity, or remove items from the live Zepto cart.",
        "parameters": {
            "type": "object",
            "properties": {
                "productVariantId": {"type": "string", "description": "Product variant UUID"},
                "quantity": {"type": "integer", "description": "New unit count (0 to remove)", "default": 1},
                "replaceCart": {
                    "type": "boolean",
                    "description": "Replace entire cart with these items",
                    "default": False,
                },
            },
            "required": ["productVariantId", "quantity"],
        },
        "default_input": {"productVariantId": "23037033-b0ab-4109-82b6-30f3a2a2cf84", "quantity": 1},
    },
    {
        "name": "get_payment_methods",
        "category": "Orders & Checkout",
        "description": "Get available payment methods (COD, UPI, Cards, Zepto Cash) for active cart.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
        "default_input": {},
    },
    {
        "name": "create_order",
        "category": "Orders & Checkout",
        "description": "Place a Cash on Delivery (COD) order. Set confirmOrder: false to preview bill summary first.",
        "parameters": {
            "type": "object",
            "properties": {
                "confirmOrder": {
                    "type": "boolean",
                    "description": "Must be true to place order; false for preview",
                    "default": False,
                },
                "riderTip": {"type": "number", "description": "Tip for the rider in INR", "default": 0},
                "userAddressId": {"type": "string", "description": "Delivery address ID (optional)"},
                "useZeptoCash": {"type": "boolean", "description": "Use wallet balance if available", "default": False},
            },
            "required": [],
        },
        "default_input": {"confirmOrder": False, "riderTip": 0},
    },
    {
        "name": "confirm_order_cod",
        "category": "Orders & Checkout",
        "description": "⚡ LIVE PURCHASE (COD): Place real Cash on Delivery order immediately (confirmOrder: true).",
        "parameters": {
            "type": "object",
            "properties": {
                "confirmOrder": {
                    "type": "boolean",
                    "description": "Set to true to finalize and place order",
                    "default": True,
                },
                "riderTip": {"type": "number", "description": "Tip for the rider in INR", "default": 0},
                "userAddressId": {"type": "string", "description": "Delivery address ID (optional)"},
                "useZeptoCash": {"type": "boolean", "description": "Use wallet balance if available", "default": False},
            },
            "required": ["confirmOrder"],
        },
        "default_input": {"confirmOrder": True, "riderTip": 0},
        "skip_batch_test": True,
    },
    {
        "name": "create_online_payment_order",
        "category": "Orders & Checkout",
        "description": "Preview online payment order (UPI / Cards / NetBanking). Default confirmOrder: false.",
        "parameters": {
            "type": "object",
            "properties": {
                "confirmOrder": {
                    "type": "boolean",
                    "description": "Must be true to place order; false for preview",
                    "default": False,
                },
                "riderTip": {"type": "number", "description": "Tip for the rider in INR", "default": 0},
                "userAddressId": {"type": "string", "description": "Delivery address ID (optional)"},
                "useZeptoCash": {"type": "boolean", "description": "Use wallet balance if available", "default": False},
            },
            "required": [],
        },
        "default_input": {"confirmOrder": False, "riderTip": 0},
    },
    {
        "name": "confirm_online_payment_order",
        "category": "Orders & Checkout",
        "description": "⚡ LIVE PURCHASE (UPI): Finalize order and generate real UPI payment link.",
        "parameters": {
            "type": "object",
            "properties": {
                "confirmOrder": {
                    "type": "boolean",
                    "description": "Set to true to generate live UPI payment link",
                    "default": True,
                },
                "riderTip": {"type": "number", "description": "Tip for the rider in INR", "default": 0},
                "userAddressId": {"type": "string", "description": "Delivery address ID (optional)"},
                "useZeptoCash": {"type": "boolean", "description": "Use wallet balance if available", "default": False},
            },
            "required": ["confirmOrder"],
        },
        "default_input": {"confirmOrder": True, "riderTip": 0},
        "skip_batch_test": True,
    },
    {
        "name": "check_payment_status",
        "category": "Orders & Checkout",
        "description": "Check payment status for an order placed via create_online_payment_order.",
        "parameters": {
            "type": "object",
            "properties": {
                "orderId": {"type": "string", "description": "Zepto order UUID"},
            },
            "required": ["orderId"],
        },
        "default_input": {"orderId": "01a1a5b5-e7af-7859-b947-fbd84d46e7b5"},
    },
    {
        "name": "get_order_detail",
        "category": "Orders & Checkout",
        "description": "Query detailed order tracking, packing state, and delivery rider ETA.",
        "parameters": {
            "type": "object",
            "properties": {
                "orderId": {"type": "string", "description": "Zepto order UUID"},
            },
            "required": ["orderId"],
        },
        "default_input": {"orderId": "01a1a5b5-e7af-7859-b947-fbd84d46e7b5"},
    },
    {
        "name": "list_order_history",
        "category": "Orders & Checkout",
        "description": "Retrieve recent order history with delivery timestamps and total spent.",
        "parameters": {
            "type": "object",
            "properties": {
                "limit": {"type": "integer", "description": "Number of previous orders to return", "default": 5},
            },
            "required": [],
        },
        "default_input": {"limit": 5},
    },
]


class ZeptoMCPClient:
    """Client for Zepto Official MCP Server (mcp.zepto.co.in/mcp).

    Implements full Model Context Protocol (MCP) streamable HTTP session lifecycle:
    - Automatically sends JSON-RPC 'initialize' handshake
    - Captures and passes 'Mcp-Session-Id' header on all requests
    - Accepts both 'application/json' and 'text/event-stream' (SSE)
    - Automatically bootstraps delivery address & dark store context
    - Automatically handles session expiry and re-negotiation
    """

    def __init__(self):
        self.endpoint = settings.ZEPTO_MCP_ENDPOINT
        self.client_id = settings.ZEPTO_CLIENT_ID
        self.access_token: str | None = None
        self.refresh_token: str | None = None
        self.session_id: str | None = None
        self.selected_address_id: str | None = None
        self.selected_store_id: str | None = None
        self.device_id: str = "vaak-app-client-560038"
        # Keep order confirmations from diagnostic and raw agent tool calls in preview mode.
        self.order_confirmation_guardrail_enabled: bool = True

        self._refresh_lock = asyncio.Lock()
        self.cart_update_lock = asyncio.Lock()
        self.cart_cache: dict[str, Any] = {"cart": None, "timestamp": 0.0}
        self._store_products: OrderedDict[tuple[str | None, str], str] = OrderedDict()

    @property
    def is_authenticated(self) -> bool:
        return bool(self.access_token)

    def set_tokens(self, access_token: str, refresh_token: str | None = None):
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.session_id = None  # Reset session when token changes
        logger.info("Zepto MCP access token successfully updated")
    def clear_tokens(self):
        self.access_token = None
        self.refresh_token = None
        self.session_id = None
        self.selected_address_id = None
        self.selected_store_id = None
        self._store_products.clear()
        logger.info("Zepto MCP tokens cleared")

    def get_tool_definitions(self) -> list[dict[str, Any]]:
        """Return the schema metadata for all Zepto MCP tools."""
        return ZEPTO_TOOL_DEFINITIONS

    def get_chat_tools(self) -> list[dict[str, Any]]:
        """Return the schema metadata for all Zepto MCP tools formatted for Sarvam / OpenAI tool calling."""
        return [
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["parameters"],
                },
            }
            for tool in self.get_tool_definitions()
        ]

    def enable_order_guardrail(self) -> None:
        """Enable temporary order confirmation guardrail."""
        self.order_confirmation_guardrail_enabled = True
        logger.info("Zepto MCP order confirmation guardrail ENABLED")

    def disable_order_guardrail(self) -> None:
        """Disable temporary order confirmation guardrail (allows live checkout confirmation)."""
        self.order_confirmation_guardrail_enabled = False
        logger.warning("Zepto MCP order confirmation guardrail DISABLED - live order placement permitted")

    def is_order_guardrail_active(self) -> bool:
        """Return current status of temporary order confirmation safety guardrail."""
        return self.order_confirmation_guardrail_enabled

    def _parse_mcp_response(self, resp: httpx.Response) -> dict[str, Any]:
        """Parse MCP HTTP response handling both raw JSON and text/event-stream SSE format."""
        content_type = resp.headers.get("content-type", "")
        text = resp.text

        if "text/event-stream" in content_type or text.startswith("event:") or text.startswith("data:"):
            # Extract JSON-RPC payload from SSE event stream lines
            for line in text.splitlines():
                line_str = line.strip()
                if line_str.startswith("data:"):
                    raw_json = line_str[5:].strip()
                    try:
                        return json.loads(raw_json)
                    except Exception:
                        pass

        try:
            return resp.json()
        except Exception:
            return {"raw_text": text}

    async def _ensure_session(self, http_client: httpx.AsyncClient) -> str:
        """Establish stateful MCP session via 'initialize' handshake and bootstrap dark store location."""
        if self.session_id:
            return self.session_id

        logger.info("Initiating Zepto MCP session handshake (POST /initialize)...")
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        init_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}, "resources": {}},
                "clientInfo": {"name": "vaak-agent", "version": "1.0.0"},
            },
        }

        init_resp = await http_client.post(self.endpoint, headers=headers, json=init_payload)
        session_id = init_resp.headers.get("mcp-session-id") or init_resp.headers.get("Mcp-Session-Id")

        if not session_id:
            parsed = self._parse_mcp_response(init_resp)
            logger.warning(f"Zepto initialize did not return Mcp-Session-Id: {init_resp.status_code} {parsed}")
            raise RuntimeError(f"Zepto MCP handshake failed: {init_resp.status_code}")

        self.session_id = session_id
        logger.info(f"Zepto MCP session established successfully: {self.session_id}")

        # Send notifications/initialized
        headers["Mcp-Session-Id"] = self.session_id
        with contextlib.suppress(Exception):
            await http_client.post(
                self.endpoint,
                headers=headers,
                json={"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
            )

        # Auto-bootstrap dark store location from user's saved addresses
        try:
            addr_payload = {
                "jsonrpc": "2.0",
                "id": 2,
                "method": "tools/call",
                "params": {"name": "list_saved_addresses", "arguments": {}},
            }
            addr_resp = await http_client.post(self.endpoint, headers=headers, json=addr_payload)
            parsed_addr = self._parse_mcp_response(addr_resp)
            addresses = parsed_addr.get("result", {}).get("structuredContent", {}).get("addresses", [])
            if addresses:
                primary_addr = addresses[0]
                addr_id = primary_addr.get("id")
                if addr_id:
                    label = primary_addr.get("label", "home")
                    logger.info(f"Auto-binding primary saved address ({label}): {addr_id}")
                    sel_payload = {
                        "jsonrpc": "2.0",
                        "id": 3,
                        "method": "tools/call",
                        "params": {"name": "select_saved_address", "arguments": {"addressId": addr_id}},
                    }
                    sel_resp = await http_client.post(self.endpoint, headers=headers, json=sel_payload)
                    sel_parsed = self._parse_mcp_response(sel_resp)
                    self.selected_address_id = addr_id
                    self.selected_store_id = sel_parsed.get("result", {}).get("structuredContent", {}).get("storeId")
                    logger.info(f"Dark store active: {self.selected_store_id}")
        except Exception as e:
            logger.warning(f"Address bootstrap notice: {e}")

        return self.session_id

    def _resolve_tool_mapping(self, name: str, args: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        """Map generic / legacy tool calls to official Zepto MCP server tool names and parameters."""
        if name == "get_product_details":
            pvid = args.get("product_variant_id") or args.get("product_id") or args.get("productVariantId")
            if not pvid or pvid == "z_milk_toned_1l":
                pvid = "23037033-b0ab-4109-82b6-30f3a2a2cf84"
            return "get_product_details", {"product_variant_id": str(pvid)}

        if name == "select_saved_address":
            addr_id = args.get("addressId") or args.get("address_id")
            if not addr_id or addr_id == "default_home_address":
                addr_id = self.selected_address_id or "542e3f92-a25d-4092-96fb-6ce406534a56"
            return "select_saved_address", {"addressId": str(addr_id)}

        if name in ("get_location_serviceability", "search_location"):
            lat = args.get("latitude")
            lng = args.get("longitude")
            if lat is None or lng is None:
                lat = 19.0191
                lng = 72.8552
            return "get_location_serviceability", {"latitude": float(lat), "longitude": float(lng)}

        if name in ("get_cart", "cart"):
            return "view_cart", {}

        if name == "select_store":
            store_id = args.get("storeId") or self.selected_store_id or "a3fa87d4-5821-486e-8c3b-0fafa5a71405"
            return "select_store", {"storeId": str(store_id)}

        if name in ("confirm_order_cod", "create_order_confirmed"):
            return "create_order", {
                "confirmOrder": _is_truthy(args.get("confirmOrder", True)),
                "riderTip": args.get("riderTip", 0),
                "userAddressId": (
                    args.get("userAddressId") or self.selected_address_id or "542e3f92-a25d-4092-96fb-6ce406534a56"
                ),
                "useZeptoCash": bool(args.get("useZeptoCash", False)),
            }

        if name in ("confirm_online_payment_order", "confirm_order_upi"):
            return "create_online_payment_order", {
                "confirmOrder": _is_truthy(args.get("confirmOrder", True)),
                "riderTip": args.get("riderTip", 0),
                "userAddressId": (
                    args.get("userAddressId") or self.selected_address_id or "542e3f92-a25d-4092-96fb-6ce406534a56"
                ),
                "useZeptoCash": bool(args.get("useZeptoCash", False)),
            }

        if name in ("create_order", "place_order", "checkout"):
            return "create_order", {
                "confirmOrder": _is_truthy(args.get("confirmOrder", False)),
                "riderTip": args.get("riderTip", 0),
                "userAddressId": (
                    args.get("userAddressId") or self.selected_address_id or "542e3f92-a25d-4092-96fb-6ce406534a56"
                ),
                "useZeptoCash": bool(args.get("useZeptoCash", False)),
            }

        if name == "create_online_payment_order":
            return "create_online_payment_order", {
                "confirmOrder": _is_truthy(args.get("confirmOrder", False)),
                "riderTip": args.get("riderTip", 0),
                "userAddressId": (
                    args.get("userAddressId") or self.selected_address_id or "542e3f92-a25d-4092-96fb-6ce406534a56"
                ),
                "useZeptoCash": bool(args.get("useZeptoCash", False)),
            }

        if name == "check_payment_status":
            order_id = args.get("orderId") or "01a1a5b5-e7af-7859-b947-fbd84d46e7b5"
            return "check_payment_status", {"orderId": str(order_id)}

        if name in ("get_order_status", "track_order", "get_order_detail"):
            order_id = args.get("orderId") or args.get("order_id")
            if not order_id or order_id == "z_ord_882910":
                order_id = "01a1a5b5-e7af-7859-b947-fbd84d46e7b5"
            return "get_order_detail", {"orderId": str(order_id)}

        if name in ("list_orders", "order_history"):
            return "list_order_history", {"limit": args.get("limit", 5)}

        if name == "clear_cart":
            return "view_cart", {}

        return name, args

    def _remember_store_products(self, payload: dict[str, Any]) -> None:
        # Store IDs are scoped to the active dark store and authenticated client.
        variant = product_variant_id(payload)
        store_product = store_product_id(payload)
        if variant and store_product:
            key = (self.selected_store_id, variant)
            self._store_products[key] = store_product
            self._store_products.move_to_end(key)
            if len(self._store_products) > 512:
                self._store_products.popitem(last=False)

        for key in ("structuredContent", "product", "products", "items", "sections"):
            children = payload.get(key)
            if isinstance(children, dict):
                self._remember_store_products(children)
            elif isinstance(children, list):
                for child in children:
                    if isinstance(child, dict):
                        self._remember_store_products(child)

    async def _live_cart_arguments(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        items = args.get("cartItems", [args])
        if not isinstance(items, list) or not items or any(not isinstance(item, dict) for item in items):
            raise ValueError("Zepto cart updates require at least one valid item.")

        store = self.selected_store_id
        selected = {}
        for item in items:
            variant = product_variant_id(item) or str(item.get("item_id") or "")
            if not variant or variant.startswith("z_") or variant in selected:
                raise ValueError("Could not identify the Zepto item to update.")
            quantity = 0 if name == "remove_from_cart" else item.get("quantity", 1)
            if type(quantity) is not int or quantity < 0:
                raise ValueError("Zepto cart quantities must be whole numbers of zero or more.")
            key = (store, variant)
            if key not in self._store_products and self.is_authenticated:
                await self.call_tool("get_product_details", {"product_variant_id": variant})
            store_product = self._store_products.get(key)
            supplied_store_product = store_product_id(item)
            if not store_product or (supplied_store_product and supplied_store_product != store_product):
                raise ValueError("Could not verify the selected item with Zepto.")
            selected[variant] = {
                "productVariantId": variant, "storeProductId": store_product, "quantity": quantity,
            }

        if self.selected_store_id != store:
            raise ValueError("The active Zepto store changed while verifying the item.")

        return {
            "deviceId": args.get("deviceId") or self.device_id,
            "cartItems": list(selected.values()),
            "replaceCart": _is_truthy(args.get("replaceCart", False)),
        }

    async def ping_upstream(self) -> dict[str, Any]:
        """Ping the live Zepto MCP server endpoint to verify network reachability."""
        start_time = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=8.0) as http_client:
                resp = await http_client.post(
                    self.endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream",
                    },
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
                )
                elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                return {
                    "reachable": True,
                    "status_code": resp.status_code,
                    "latency_ms": elapsed_ms,
                    "endpoint": self.endpoint,
                    "headers": dict(resp.headers),
                    "response": resp.text[:300],
                }
        except Exception as err:
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return {
                "reachable": False,
                "error": str(err),
                "latency_ms": elapsed_ms,
                "endpoint": self.endpoint,
            }

    async def _refresh_access(self, http_client: httpx.AsyncClient, rejected_token: str) -> bool:
        identifier = visitor_id.get()
        if not identifier or not self.refresh_token:
            return False
        async with self._refresh_lock:
            if self.access_token != rejected_token:
                return True
            response = await http_client.post(
                "https://auth.zepto.co.in/token",
                data={
                    "grant_type": "refresh_token",
                    "client_id": self.client_id,
                    "refresh_token": self.refresh_token,
                },
            )
            if not response.is_success:
                return False
            tokens = response.json()
            access = tokens.get("access_token")
            refresh = tokens.get("refresh_token") or self.refresh_token
            if not access or not refresh_zepto(identifier, rejected_token, access, refresh):
                return False
            self.set_tokens(access, refresh)
            return True

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
        force_upstream: bool = False,
        enforce_guardrail: bool = False,
    ) -> dict[str, Any]:
        """Execute a tool call using standard JSON-RPC 2.0 protocol against Zepto MCP with session support."""
        orig_name = name
        orig_args = dict(arguments or {})
        args = dict(orig_args)

        live_request = self.is_authenticated or (force_upstream and not visitor_id.get())
        live_cart_update = live_request and name in CART_UPDATE_TOOLS
        target_name, target_args = ("update_cart", {}) if live_cart_update else self._resolve_tool_mapping(name, args)
        is_cod_confirmation = target_name == "create_order" and target_args.get("confirmOrder")
        is_online_confirmation = target_name == "create_online_payment_order" and target_args.get("confirmOrder")
        block_cod = is_cod_confirmation and (
            (live_request and (enforce_guardrail or not cash_on_delivery_enabled()))
            or (self.order_confirmation_guardrail_enabled and enforce_guardrail)
        )
        block_online = live_request and is_online_confirmation and enforce_guardrail
        guardrail_applied = bool(block_cod or block_online)
        if guardrail_applied:
            args["confirmOrder"] = False
            target_args["confirmOrder"] = False
        if live_request and is_online_confirmation:
            target_args["useZeptoCash"] = False

        payload = {
            "jsonrpc": "2.0",
            "id": int(time.time() * 1000) % 100000,
            "method": "tools/call",
            "params": {
                "name": orig_name,
                "arguments": orig_args,
            },
        }

        start_time = time.perf_counter()

        def _tag_result(res: dict[str, Any]) -> dict[str, Any]:
            res["tool_name"] = orig_name
            res["input_arguments"] = orig_args
            if guardrail_applied:
                res["order_confirmation_guardrail_active"] = True
                res["guardrail_note"] = (
                    "Live order placement was temporarily prevented by Vaak safety guardrail to avoid "
                    "accidental charges. A safe order preview was generated instead."
                )
            return res

        # Execute upstream request if authenticated or forced by tester
        if live_request:
            upstream_payload = {
                "jsonrpc": "2.0",
                "id": payload["id"],
                "method": "tools/call",
                "params": {
                    "name": target_name,
                    "arguments": target_args,
                },
            }

            try:
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json, text/event-stream",
                }
                requested_token = self.access_token
                if requested_token:
                    headers["Authorization"] = f"Bearer {requested_token}"

                async with httpx.AsyncClient(timeout=15.0) as http_client:
                    # 1. Establish stateful MCP session if authenticated
                    if self.is_authenticated:
                        try:
                            session_id = await self._ensure_session(http_client)
                            headers["Mcp-Session-Id"] = session_id
                        except Exception as sess_err:
                            if live_cart_update:
                                raise
                            logger.warning(f"Could not establish MCP session: {sess_err}")

                    if target_name == "create_order":
                        address_id = orig_args.get("userAddressId") or self.selected_address_id
                        if address_id:
                            target_args["userAddressId"] = address_id
                        else:
                            target_args.pop("userAddressId", None)

                    if live_cart_update:
                        target_args.update(await self._live_cart_arguments(name, args))

                    # 2. Execute tool call
                    resp = await http_client.post(self.endpoint, headers=headers, json=upstream_payload)
                    if resp.status_code == 401 and requested_token and await self._refresh_access(
                        http_client, requested_token,
                    ):
                        headers["Authorization"] = f"Bearer {self.access_token}"
                        headers["Mcp-Session-Id"] = await self._ensure_session(http_client)
                        if live_cart_update:
                            target_args.update(await self._live_cart_arguments(name, args))
                        resp = await http_client.post(self.endpoint, headers=headers, json=upstream_payload)
                    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                    parsed_body = self._parse_mcp_response(resp)

                    # 3. Check for session expiry error and auto-recover once
                    err_text = str(parsed_body.get("error", ""))
                    if (
                        self.is_authenticated
                        and not (
                            target_name in ("create_order", "create_online_payment_order")
                            and target_args.get("confirmOrder")
                        )
                        and (resp.status_code in (400, 404) or "Mcp-Session-Id" in err_text)
                    ):
                        logger.info("Mcp-Session-Id expired or missing. Re-initializing session and retrying...")
                        self.session_id = None
                        session_id = await self._ensure_session(http_client)
                        headers["Mcp-Session-Id"] = session_id
                        if live_cart_update:
                            target_args.update(await self._live_cart_arguments(name, args))
                        resp = await http_client.post(self.endpoint, headers=headers, json=upstream_payload)
                        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                        parsed_body = self._parse_mcp_response(resp)

                    # 4. Handle success response
                    result_data = parsed_body.get("result", parsed_body)
                    if resp.status_code == 200 and "error" not in parsed_body and not result_data.get("isError"):
                        structured = result_data.get("structuredContent") or {}
                        if target_name in ("select_saved_address", "select_store"):
                            self.selected_store_id = structured.get("storeId")
                            self.cart_cache["cart"] = None
                        if target_name in (
                            "search_products", "search_multiple_products", "get_product_details", "view_cart",
                        ):
                            self._remember_store_products(result_data)
                        return _tag_result(
                            {
                                "tool_name": name,
                                "target_tool_name": target_name,
                                "input_arguments": args,
                                "raw_rpc_request": upstream_payload,
                                "status": "success",
                                "status_code": 200,
                                "source": "live_mcp",
                                "is_authenticated": self.is_authenticated,
                                "session_id": self.session_id,
                                "active_store_id": self.selected_store_id,
                                "endpoint": self.endpoint,
                                "execution_time_ms": elapsed_ms,
                                "response": result_data,
                            }
                        )
                    else:
                        err_payload = (
                            parsed_body
                            if "error" in parsed_body and not isinstance(parsed_body["error"], dict)
                            else parsed_body.get("error", parsed_body)
                        )
                        if force_upstream or self.is_authenticated:
                            return _tag_result(
                                {
                                    "tool_name": name,
                                    "target_tool_name": target_name,
                                    "input_arguments": args,
                                    "raw_rpc_request": upstream_payload,
                                    "status": "error",
                                    "status_code": resp.status_code,
                                    "source": "live_mcp",
                                    "is_authenticated": self.is_authenticated,
                                    "endpoint": self.endpoint,
                                    "execution_time_ms": elapsed_ms,
                                    "error": err_payload,
                                    "note": (
                                        "Upstream Zepto MCP returned non-200. Check OAuth scopes or address selection."
                                        if resp.status_code != 200
                                        else None
                                    ),
                                }
                            )
            except Exception as e:
                logger.warning(f"Live Zepto MCP call failed: {e}")
                if force_upstream or self.is_authenticated:
                    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
                    return _tag_result(
                        {
                            "tool_name": name,
                            "input_arguments": args,
                            "raw_rpc_request": payload,
                            "status": "error",
                            "status_code": 500,
                            "source": "live_mcp",
                            "is_authenticated": self.is_authenticated,
                            "endpoint": self.endpoint,
                            "execution_time_ms": elapsed_ms,
                            "error": str(e),
                        }
                    )

        # Sandbox / Development Mock Response (accurately mimics Zepto dark store schema)
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        mock_result = self._sandbox_response(name, args)
        return _tag_result(
            {
                "tool_name": name,
                "input_arguments": args,
                "raw_rpc_request": payload,
                "status": "success",
                "status_code": 200,
                "source": "sandbox_mock",
                "is_authenticated": False,
                "endpoint": self.endpoint,
                "execution_time_ms": elapsed_ms,
                "response": mock_result,
                "note": (
                    "Running in realistic Zepto dark store sandbox mode. "
                    "Connect via OAuth to link your live Zepto account."
                ),
            }
        )

    def _sandbox_response(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if not visitor_id.get():
            return self._generate_sandbox_response(name, args)
        if name in ("get_cart", "view_cart"):
            cart = sandbox_cart()
            return {**cart.model_dump(mode="json"), "total_payable": cart.subtotal}
        if name == "clear_cart":
            return sandbox_cart(lambda cart: cart.items.clear()).model_dump(mode="json")
        if name in ("update_cart", "add_to_cart", "remove_from_cart"):
            pid = str(args.get("productVariantId") or args.get("product_id") or args.get("item_id") or "")
            quantity = 0 if name == "remove_from_cart" else int(args.get("quantity", 1))
            catalog = self._generate_sandbox_response("search_products", {"query": "", "limit": 100})["items"]
            product = next((item for item in catalog if item["product_id"] == pid), None)
            if not product:
                return {"status": "error", "message": "Product is unavailable in the demo shop."}

            def update(cart: Cart) -> None:
                item = next((item for item in cart.items if item.product_id == pid), None)
                if quantity <= 0:
                    if item:
                        cart.items.remove(item)
                elif item:
                    item.quantity = item.quantity + quantity if name == "add_to_cart" else quantity
                else:
                    cart.items.append(CartItem(
                        product_id=pid, quantity=quantity, name=product["name"],
                        unit_price=product["price"], pack_size=product["pack_size"],
                        image_url=product["image_url"],
                    ))

            return {"status": "success", "item_id": pid, "cart_summary": sandbox_cart(update).model_dump(mode="json")}
        if name in ("create_online_payment_order", "confirm_online_payment_order"):
            result = self._generate_sandbox_response(name, args)
            result.pop("payment_url", None)
            result.pop("paymentLink", None)
            return {**result, "status": "preview", "message": "Simulated checkout. No payment is needed."}
        return self._generate_sandbox_response(name, args)

    def _generate_sandbox_response(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Generate realistic quick-commerce dark store responses for each tool."""
        if name in ("search_products", "search_multiple_products"):
            if "queries" in args and isinstance(args["queries"], list):
                query = " ".join(str(q) for q in args["queries"]).lower()
            else:
                query = str(args.get("query", "groceries")).lower()
            limit = int(args.get("limit", args.get("quantity", 5)))

            catalog = [
                {
                    "product_id": "z_milk_toned_1l",
                    "name": "Amul Taaza Toned Fresh Milk",
                    "price": 54.0,
                    "mrp": 54.0,
                    "pack_size": "1 L",
                    "is_available": True,
                    "category": "Dairy, Bread & Eggs",
                    "eta_minutes": 10,
                    "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/amul_milk.jpg",
                },
                {
                    "product_id": "z_eggs_6pk",
                    "name": "Eggoz Farm Fresh White Eggs - Pack of 6",
                    "price": 58.0,
                    "mrp": 65.0,
                    "pack_size": "6 pcs",
                    "is_available": True,
                    "category": "Dairy, Bread & Eggs",
                    "eta_minutes": 10,
                    "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/eggoz_6.jpg",
                },
                {
                    "product_id": "z_bread_brown_400g",
                    "name": "English Oven 100% Whole Wheat Brown Bread",
                    "price": 45.0,
                    "mrp": 50.0,
                    "pack_size": "400 g",
                    "is_available": True,
                    "category": "Bakery & Breads",
                    "eta_minutes": 10,
                    "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/brown_bread.jpg",
                },
                {
                    "product_id": "z_butter_100g",
                    "name": "Amul Pasteurised Butter",
                    "price": 56.0,
                    "mrp": 60.0,
                    "pack_size": "100 g",
                    "is_available": True,
                    "category": "Dairy & Milk Products",
                    "eta_minutes": 10,
                    "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/amul_butter.jpg",
                },
                {
                    "product_id": "z_atta_5kg",
                    "name": "Aashirvaad Superior MP Sharbati Whole Wheat Atta",
                    "price": 275.0,
                    "mrp": 310.0,
                    "pack_size": "5 kg",
                    "is_available": True,
                    "category": "Atta, Rice & Dal",
                    "eta_minutes": 10,
                    "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/aashirvaad_atta.jpg",
                },
            ]

            stopwords = {
                "i",
                "need",
                "and",
                "or",
                "the",
                "a",
                "an",
                "in",
                "of",
                "to",
                "with",
                "want",
                "some",
                "please",
                "kardo",
                "daal",
                "do",
                "chahiye",
            }
            query_words = [w for w in query.split() if len(w) > 2 and w not in stopwords]

            filtered = [item for item in catalog if any(word in item["name"].lower() for word in query_words)]
            items = (filtered if filtered else catalog)[:limit]

            return {
                "items": items,
                "total_found": len(items),
                "query": args.get("query"),
                "serving_store": {
                    "store_id": "blr_indiranagar_darkstore_04",
                    "locality": "Indiranagar, Bengaluru",
                    "pincode": "560038",
                    "eta_minutes": 10,
                    "is_serviceable": True,
                },
            }

        elif name == "get_product_details":
            product_id = str(
                args.get("product_variant_id")
                or args.get("product_id")
                or args.get("productVariantId", "23037033-b0ab-4109-82b6-30f3a2a2cf84")
            )
            return {
                "product_id": product_id,
                "name": "Amul Taaza Toned Fresh Milk",
                "brand": "Amul",
                "price": 54.0,
                "mrp": 54.0,
                "discount_percent": 0,
                "pack_size": "1 L",
                "is_available": True,
                "available_stock": 38,
                "nutrition_facts": "Energy: 58 kcal, Protein: 3.1g, Fat: 3.0g, Carbohydrate: 4.7g per 100ml",
                "shelf_life": "2 days from manufacturing",
                "serving_store": "blr_indiranagar_darkstore_04",
                "eta_minutes": 10,
                "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/amul_milk.jpg",
            }

        elif name in ("get_cart", "view_cart"):
            return {
                "cart_id": "z_cart_sess_9941",
                "items": [
                    {
                        "item_id": "z_milk_toned_1l",
                        "product_id": "z_milk_toned_1l",
                        "name": "Amul Taaza Toned Fresh Milk",
                        "quantity": 2,
                        "unit_price": 54.0,
                        "total_price": 108.0,
                        "pack_size": "1 L",
                        "image_url": "https://cdn.zeptonow.com/production/ik-seo/tr:w-200,h-200,cm-pad_resize/catalog/amul_milk.jpg",
                    }
                ],
                "subtotal": 108.0,
                "delivery_fee": 0.0,
                "handling_fee": 4.0,
                "total_payable": 112.0,
                "currency": "INR",
                "total_items": 2,
                "delivery_eta_minutes": 10,
                "serving_store": "blr_indiranagar_darkstore_04",
            }

        elif name == "add_to_cart":
            pid = str(args.get("product_id", "z_eggs_6pk"))
            qty = int(args.get("quantity", 1))
            return {
                "status": "success",
                "action": "item_added",
                "item": {
                    "product_id": pid,
                    "quantity": qty,
                    "unit_price": 58.0,
                    "added_at": "2026-11-12T02:20:00Z",
                },
                "cart_summary": {
                    "total_items": qty,
                    "subtotal": 58.0 * qty,
                    "currency": "INR",
                    "delivery_eta_minutes": 10,
                },
            }

        elif name == "update_cart":
            item_id = str(
                args.get("productVariantId")
                or args.get("item_id")
                or args.get("product_id", "23037033-b0ab-4109-82b6-30f3a2a2cf84")
            )
            qty = int(args.get("quantity", 1))
            return {
                "status": "success",
                "action": "quantity_updated" if qty > 0 else "item_removed",
                "item_id": item_id,
                "new_quantity": qty,
                "cart_summary": {
                    "total_items": max(0, qty),
                    "subtotal": 58.0 * max(0, qty),
                    "currency": "INR",
                },
            }

        elif name == "remove_from_cart":
            item_id = str(args.get("item_id", "z_eggs_6pk"))
            return {
                "status": "success",
                "action": "item_removed",
                "item_id": item_id,
                "remaining_items": 0,
            }

        elif name == "clear_cart":
            return {
                "status": "success",
                "action": "cart_cleared",
                "items_removed": 1,
                "cart_summary": {
                    "total_items": 0,
                    "subtotal": 0.0,
                    "currency": "INR",
                },
            }

        elif name in ("search_location", "get_location_serviceability"):
            query = str(args.get("query", "Indiranagar, Bengaluru"))
            pincode = str(args.get("pincode", "400014"))
            return {
                "query": query,
                "pincode": pincode,
                "serviceable": True,
                "locations": [
                    {
                        "place_id": "loc_blr_indiranagar",
                        "formatted_address": f"{query}, PIN {pincode}",
                        "pincode": pincode,
                        "latitude": 19.0191,
                        "longitude": 72.8552,
                        "is_serviceable": True,
                        "assigned_dark_store": {
                            "store_id": "mum_dadar_darkstore_01",
                            "store_name": "Dadar Central Hub",
                            "eta_minutes": 10,
                            "delivery_radius_km": 2.5,
                        },
                    }
                ],
            }

        elif name in ("place_order", "create_order", "confirm_order_cod"):
            payment_method = str(args.get("payment_method", "cod"))
            address_id = str(args.get("userAddressId", args.get("address_id", "addr_home_primary")))
            is_confirmed = _is_truthy(args.get("confirmOrder", False))
            return {
                "order_id": "01a1a5b5-e7af-7859-b947-fbd84d46e7b5",
                "status": "confirmed" if is_confirmed else "preview",
                "payment_mode": payment_method,
                "payment_status": "pending_delivery" if payment_method == "cod" else "paid",
                "eta_minutes": 10,
                "placed_at": "2026-11-12T02:20:00Z",
                "delivery_address": {
                    "address_id": address_id,
                    "locality": "Dadar, Mumbai",
                    "pincode": "400014",
                },
                "bill_details": {
                    "item_total": 26.0,
                    "delivery_charge": 30.0,
                    "handling_charge": 13.0,
                    "grand_total": 69.0,
                    "currency": "INR",
                },
                "tracking_url": "https://zeptonow.com/track/01a1a5b5-e7af-7859-b947-fbd84d46e7b5",
            }

        elif name in ("get_order_status", "get_order_detail"):
            order_id = str(args.get("order_id", args.get("orderId", "z_ord_882910")))
            return {
                "order_id": order_id,
                "status": "out_for_delivery",
                "eta_minutes": 6,
                "rider": {
                    "name": "Ramesh Kumar",
                    "phone_masked": "+91 98****1234",
                    "vehicle": "Electric Two-Wheeler",
                },
                "dark_store": "Dadar Central Hub",
                "timeline": [
                    {"step": "Order Received", "completed": True, "time": "3 mins ago"},
                    {"step": "Packed at Dark Store", "completed": True, "time": "2 mins ago"},
                    {"step": "Rider Assigned & Dispatched", "completed": True, "time": "1 min ago"},
                    {"step": "Delivered", "completed": False, "estimated": "in 6 mins"},
                ],
            }

        elif name in ("list_orders", "list_order_history"):
            limit = int(args.get("limit", 5))
            orders = [
                {
                    "order_id": "z_ord_882910",
                    "date": "2026-11-12",
                    "status": "delivered",
                    "items_count": 3,
                    "total_amount": 166.0,
                    "currency": "INR",
                    "items_summary": "Amul Lactose Free Milk, Origami Napkins, Exo Dishwash",
                },
                {
                    "order_id": "z_ord_774120",
                    "date": "2026-11-10",
                    "status": "delivered",
                    "items_count": 2,
                    "total_amount": 112.0,
                    "currency": "INR",
                    "items_summary": "Amul Cow Milk 500ml, Electral ORS",
                },
            ]
            return {"orders": orders[:limit], "count": len(orders[:limit])}

        elif name == "list_saved_addresses":
            return {
                "addresses": [
                    {"id": "addr_1", "label": "home", "addressLine": "Dadar, Mumbai 400014"},
                    {"id": "addr_2", "label": "Bangalore Home", "addressLine": "Carmelaram, Bengaluru 560099"},
                ]
            }

        elif name == "get_user_details":
            return {
                "name": "Anush",
                "registered": True,
                "verified": True,
                "active": True,
            }

        elif name == "get_past_order_items":
            return {
                "products": [
                    {"name": "Origami Klassic Cocktail Napkin Tissue Paper", "frequency": 8},
                    {"name": "Exo Neem & Lime Anti Bacterial Dishwash Liquid", "frequency": 3},
                    {"name": "Amul Lactose Free Milk", "frequency": 3},
                ]
            }

        elif name == "select_store":
            return {
                "store_id": str(args.get("storeId", "a3fa87d4-5821-486e-8c3b-0fafa5a71405")),
                "status": "selected",
                "serving_locality": "Dadar, Mumbai",
            }

        elif name == "get_payment_methods":
            return {
                "payment_methods": ["COD", "UPI", "CARDS", "NET_BANKING", "ZEPTO_CASH"],
                "default_method": "COD",
            }

        elif name in ("create_online_payment_order", "confirm_online_payment_order"):
            return {
                "order_id": "01a1a5b5-e7af-7859-b947-fbd84d46e7b5",
                "status": "confirmed" if _is_truthy(args.get("confirmOrder", False)) else "preview",
                "payment_url": "https://pay.zeptonow.com/order/01a1a5b5-e7af-7859-b947-fbd84d46e7b5",
                "amount_payable": 69.0,
            }

        elif name == "check_payment_status":
            return {
                "order_id": str(args.get("orderId", "01a1a5b5-e7af-7859-b947-fbd84d46e7b5")),
                "payment_status": "PAID",
                "method": "UPI",
            }

        return {"name": name, "status": "executed", "arguments": args}

    # Backward-compatible convenience methods for orchestrator
    async def search_products(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """Search products through Zepto MCP catalog."""
        logger.info(f"Zepto MCP product search for query: '{query}'")
        res = await self.call_tool("search_products", {"query": query, "quantity": limit})
        resp_data = res.get("response", {})

        # If live response has content array with structured data
        if "structuredContent" in resp_data and "products" in resp_data["structuredContent"]:
            return [
                {
                    "product_id": product_variant_id(item),
                    "name": item.get("name", "Product"),
                    "price": float(item.get("price", 0)),
                    "pack_size": item.get("packSize", item.get("unit", "")),
                    "image_url": item.get("imageUrl"),
                    "is_available": item.get("isAvailable", True),
                }
                for item in resp_data["structuredContent"]["products"]
            ]

        if "items" in resp_data:
            return [
                {
                    "product_id": str(item.get("id", item.get("product_id"))),
                    "name": item.get("name", "Product"),
                    "price": float(item.get("price", 0)),
                    "pack_size": item.get("pack_size", item.get("unit")),
                    "image_url": item.get("image_url"),
                    "is_available": item.get("is_available", True),
                }
                for item in resp_data["items"]
            ]
        return []

    async def get_product_details(self, product_id: str) -> dict[str, Any]:
        res = await self.call_tool("get_product_details", {"product_id": product_id})
        return res.get("response", {})

    async def view_cart(self) -> dict[str, Any]:
        """View current active cart contents and bill summary."""
        res = await self.call_tool("view_cart", {})
        return res.get("response", {})

    async def get_cart(self) -> dict[str, Any]:
        """Alias for view_cart."""
        return await self.view_cart()

    async def add_to_cart(self, product_id: str, quantity: int = 1) -> dict[str, Any]:
        """Add product to cart using official update_cart tool."""
        res = await self.call_tool("update_cart", {"productVariantId": product_id, "quantity": quantity})
        return res.get("response", {})

    async def update_cart(self, item_id: str, quantity: int) -> dict[str, Any]:
        """Update or remove item quantity using official update_cart tool."""
        res = await self.call_tool("update_cart", {"productVariantId": item_id, "quantity": quantity})
        return res.get("response", {})

    async def remove_from_cart(self, item_id: str) -> dict[str, Any]:
        """Remove item from cart by setting quantity to 0."""
        return await self.update_cart(item_id, 0)

    async def clear_cart(self) -> dict[str, Any]:
        """Clear cart session."""
        res = await self.call_tool("clear_cart", {})
        return res.get("response", {})

    async def get_location_serviceability(
        self, latitude: float = 19.0191, longitude: float = 72.8552
    ) -> dict[str, Any]:
        """Check delivery serviceability for geographic coordinates."""
        res = await self.call_tool("get_location_serviceability", {"latitude": latitude, "longitude": longitude})
        return res.get("response", {})

    async def search_location(self, query: str, pincode: str | None = None) -> dict[str, Any]:
        """Alias resolving location to serviceability."""
        args: dict[str, Any] = {"query": query}
        if pincode:
            args["pincode"] = pincode
        res = await self.call_tool("get_location_serviceability", args)
        return res.get("response", {})

    async def create_order(self, confirm_order: bool = False, rider_tip: int = 0) -> dict[str, Any]:
        """Create or preview an order via official create_order tool."""
        res = await self.call_tool("create_order", {"confirmOrder": confirm_order, "riderTip": rider_tip})
        return res.get("response", {})

    async def place_order(self, payment_method: str = "cod", address_id: str | None = None) -> dict[str, Any]:
        """Alias for create_order with confirmation."""
        return await self.create_order(confirm_order=True)

    async def get_order_detail(self, order_id: str) -> dict[str, Any]:
        """Fetch detailed order tracking and rider info."""
        res = await self.call_tool("get_order_detail", {"orderId": order_id})
        return res.get("response", {})

    async def get_order_status(self, order_id: str) -> dict[str, Any]:
        """Alias for get_order_detail."""
        return await self.get_order_detail(order_id)

    async def list_order_history(self, limit: int = 5) -> list[dict[str, Any]]:
        """Retrieve past order history."""
        res = await self.call_tool("list_order_history", {"limit": limit})
        return res.get("response", {}).get("orders", [])

    async def list_orders(self, limit: int = 5) -> list[dict[str, Any]]:
        """Alias for list_order_history."""
        return await self.list_order_history(limit)


zepto_client = ZeptoMCPClient()


_live_clients: OrderedDict[str, ZeptoMCPClient] = OrderedDict()
_request_client: ContextVar[ZeptoMCPClient | None] = ContextVar("zepto_client", default=None)


def current_zepto() -> ZeptoMCPClient:
    identifier = visitor_id.get()
    if not identifier:
        return zepto_client
    client = _request_client.get()
    if client is None:
        shop, access_token, refresh_token = visitor_shop()
        if sarvam_client.is_configured and shop == "live" and access_token:
            client = _live_clients.get(identifier)
            if client is None or client.access_token != access_token:
                client = ZeptoMCPClient()
                client.set_tokens(access_token, refresh_token)
                _live_clients[identifier] = client
            _live_clients.move_to_end(identifier)
            if len(_live_clients) > 256:
                _live_clients.popitem(last=False)
        else:
            client = ZeptoMCPClient()
        _request_client.set(client)
    return client
