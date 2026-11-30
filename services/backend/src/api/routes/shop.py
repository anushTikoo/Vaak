from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.core.config import settings
from src.core.visitors import cash_on_delivery_enabled, mock_voice_turn, select_shop, set_cash_on_delivery, visitor_shop
from src.services.sarvam.client import DEMO_VOICE_PHRASES, sarvam_client

router = APIRouter(prefix="/api/v1/shop", tags=["Shop"])


class ShopChoice(BaseModel):
    shop: Literal["demo", "live"]


class CashOnDeliveryPreference(BaseModel):
    enabled: bool


@router.get("")
async def shop_status():
    shop, access_token, _ = visitor_shop()
    configured = sarvam_client.is_configured
    return {
        "sarvam_configured": configured,
        "shop": shop if configured else "demo",
        "zepto_available": configured and bool(settings.ZEPTO_CLIENT_ID),
        "zepto_connected": configured and bool(access_token),
        "cash_on_delivery_enabled": configured and shop == "live" and cash_on_delivery_enabled(),
        **({"next_demo_phrase": DEMO_VOICE_PHRASES[mock_voice_turn() % len(DEMO_VOICE_PHRASES)]}
           if not configured else {}),
    }


@router.post("")
async def choose_shop(choice: ShopChoice):
    if not sarvam_client.is_configured:
        if choice.shop == "live":
            raise HTTPException(409, "Zepto sign-in is unavailable in demo mode.")
        return await shop_status()

    _, access_token, _ = visitor_shop()
    if choice.shop == "live" and not access_token:
        raise HTTPException(409, "Connect your Zepto account first.")
    select_shop(choice.shop)
    return await shop_status()


@router.put("/cash-on-delivery")
async def change_cash_on_delivery(preference: CashOnDeliveryPreference):
    if not sarvam_client.is_configured or not set_cash_on_delivery(preference.enabled):
        raise HTTPException(409, "Connect to Zepto and open the live shop to change payment settings.")
    return await shop_status()
