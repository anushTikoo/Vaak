import secrets
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from src.core.config import settings
from src.schemas.cart import Cart

visitor_id: ContextVar[str | None] = ContextVar("visitor_id", default=None)
COOKIE = "vaak_visitor"


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    path = Path(settings.VISITOR_DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(mode=0o600, exist_ok=True)
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS visitors (
                    id TEXT PRIMARY KEY,
                    shop TEXT,
                    cart TEXT NOT NULL DEFAULT '{}',
                    access_token TEXT,
                    refresh_token TEXT
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS mock_voice_turns (
                    visitor TEXT PRIMARY KEY,
                    turns INTEGER NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS cash_on_delivery_preferences (
                    visitor TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL CHECK (enabled IN (0, 1))
                )
            """)
            yield db
    finally:
        db.close()


def find_or_create_visitor(candidate: str | None) -> tuple[str, bool]:
    with database() as db:
        if candidate and db.execute("SELECT 1 FROM visitors WHERE id = ?", (candidate,)).fetchone():
            return candidate, False
        identifier = secrets.token_urlsafe(32)
        db.execute("INSERT INTO visitors (id) VALUES (?)", (identifier,))
        return identifier, True


def visitor_shop() -> tuple[str | None, str | None, str | None]:
    with database() as db:
        row = db.execute(
            "SELECT shop, access_token, refresh_token FROM visitors WHERE id = ?", (visitor_id.get(),)
        ).fetchone()
    return tuple(row) if row else (None, None, None)


def select_shop(shop: str) -> None:
    with database() as db:
        db.execute("UPDATE visitors SET shop = ? WHERE id = ?", (shop, visitor_id.get()))


def cash_on_delivery_enabled() -> bool:
    identifier = visitor_id.get()
    if identifier is None:
        return False
    with database() as db:
        row = db.execute("""
            SELECT preference.enabled FROM cash_on_delivery_preferences AS preference
            JOIN visitors ON visitors.id = preference.visitor
            WHERE visitors.id = ? AND visitors.shop = 'live' AND visitors.access_token IS NOT NULL
        """, (identifier,)).fetchone()
    return bool(row and row[0])


def set_cash_on_delivery(enabled: bool) -> bool:
    with database() as db:
        result = db.execute("""
            INSERT INTO cash_on_delivery_preferences (visitor, enabled)
            SELECT id, ? FROM visitors
            WHERE id = ? AND shop = 'live' AND access_token IS NOT NULL
            ON CONFLICT (visitor) DO UPDATE SET enabled = excluded.enabled
        """, (enabled, visitor_id.get()))
        return result.rowcount == 1


def connect_zepto(identifier: str, access_token: str, refresh_token: str | None) -> None:
    with database() as db:
        db.execute(
            "UPDATE visitors SET shop = 'live', access_token = ?, refresh_token = ? WHERE id = ?",
            (access_token, refresh_token, identifier),
        )
        db.execute("DELETE FROM cash_on_delivery_preferences WHERE visitor = ?", (identifier,))


def refresh_zepto(identifier: str, previous_token: str, access_token: str, refresh_token: str) -> bool:
    with database() as db:
        result = db.execute(
            "UPDATE visitors SET access_token = ?, refresh_token = ? WHERE id = ? AND access_token = ?",
            (access_token, refresh_token, identifier, previous_token),
        )
        return result.rowcount == 1


def sandbox_cart(update: Callable[[Cart], None] | None = None) -> Cart:
    with database() as db:
        if update:
            db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT cart FROM visitors WHERE id = ?", (visitor_id.get(),)).fetchone()
        cart = Cart.model_validate_json(row[0]) if row else Cart()
        if update:
            update(cart)
            db.execute(
                "UPDATE visitors SET cart = ? WHERE id = ?",
                (cart.model_dump_json(exclude={"subtotal", "total_items"}), visitor_id.get()),
            )
        return cart


def next_mock_voice_turn(identifier: str) -> int:
    with database() as db:
        turns, = db.execute(
            """
            INSERT INTO mock_voice_turns (visitor, turns) VALUES (?, 1)
            ON CONFLICT(visitor) DO UPDATE SET turns = turns + 1
            RETURNING turns
            """,
            (identifier,),
        ).fetchone()
    return turns - 1


def mock_voice_turn() -> int:
    with database() as db:
        row = db.execute(
            "SELECT turns FROM mock_voice_turns WHERE visitor = ?", (visitor_id.get(),)
        ).fetchone()
    return row[0] if row else 0
