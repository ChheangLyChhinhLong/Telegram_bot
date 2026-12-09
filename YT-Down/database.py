from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import aiosqlite


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    result = datetime.fromisoformat(value)
    return result if result.tzinfo else result.replace(tzinfo=timezone.utc)


class Database:
    def __init__(self, path: str) -> None:
        self.path = path

    async def initialize(self) -> None:
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        async with aiosqlite.connect(self.path) as db:
            await db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    language TEXT NOT NULL DEFAULT 'en',
                    premium_expiry TEXT,
                    last_skip_at TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS pending_downloads (
                    user_id INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                    url TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS download_grants (
                    user_id INTEGER PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
                    url TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS webapp_unlocks (
                    nonce TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(user_id),
                    issued_at INTEGER NOT NULL,
                    expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS transactions (
                    payment_id TEXT PRIMARY KEY,
                    user_id INTEGER NOT NULL REFERENCES users(user_id),
                    plan_days INTEGER NOT NULL,
                    gateway TEXT NOT NULL,
                    amount_usd REAL NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    paid_at TEXT,
                    invoice_chat_id INTEGER,
                    invoice_message_id INTEGER
                );
                CREATE INDEX IF NOT EXISTS idx_transactions_user ON transactions(user_id);
            """)
            await db.commit()

    async def ensure_user(self, user_id: int) -> dict[str, Any]:
        now = utc_now().isoformat()
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute(
                "INSERT OR IGNORE INTO users (user_id, created_at) VALUES (?, ?)",
                (user_id, now),
            )
            await db.commit()
            row = await (await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))).fetchone()
            return dict(row)

    async def set_language(self, user_id: int, language: str) -> None:
        await self.ensure_user(user_id)
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE users SET language = ? WHERE user_id = ?", (language, user_id))
            await db.commit()

    async def is_premium(self, user_id: int) -> bool:
        user = await self.ensure_user(user_id)
        expiry = parse_datetime(user["premium_expiry"])
        return expiry is not None and expiry > utc_now()

    async def set_pending_download(self, user_id: int, url: str) -> None:
        await self.ensure_user(user_id)
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO pending_downloads (user_id, url, updated_at) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET url=excluded.url, updated_at=excluded.updated_at",
                (user_id, url, utc_now().isoformat()),
            )
            await db.commit()

    async def get_pending_download(self, user_id: int) -> str | None:
        async with aiosqlite.connect(self.path) as db:
            row = await (await db.execute(
                "SELECT url FROM pending_downloads WHERE user_id = ?", (user_id,)
            )).fetchone()
            return row[0] if row else None

    async def grant_download(self, user_id: int, url: str, ttl_seconds: int = 600) -> None:
        await self.ensure_user(user_id)
        expires_at = (utc_now() + timedelta(seconds=ttl_seconds)).isoformat()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO download_grants (user_id, url, expires_at) VALUES (?, ?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET url=excluded.url, expires_at=excluded.expires_at",
                (user_id, url, expires_at),
            )
            await db.commit()

    async def consume_download_grant(self, user_id: int) -> str | None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("BEGIN IMMEDIATE")
            row = await (await db.execute(
                "SELECT url, expires_at FROM download_grants WHERE user_id = ?", (user_id,)
            )).fetchone()
            await db.execute("DELETE FROM download_grants WHERE user_id = ?", (user_id,))
            await db.commit()
        if not row or (parse_datetime(row[1]) or utc_now()) <= utc_now():
            return None
        return str(row[0])

    async def register_webapp_unlock(self, user_id: int, nonce: str, issued_at: int) -> None:
        expires_at = (utc_now() + timedelta(minutes=3)).isoformat()
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO webapp_unlocks (nonce, user_id, issued_at, expires_at) VALUES (?, ?, ?, ?)",
                (nonce, user_id, issued_at, expires_at),
            )
            await db.commit()

    async def consume_webapp_unlock(self, user_id: int, nonce: str, issued_at: int) -> bool:
        async with aiosqlite.connect(self.path) as db:
            await db.execute("BEGIN IMMEDIATE")
            row = await (await db.execute(
                "SELECT expires_at FROM webapp_unlocks "
                "WHERE nonce=? AND user_id=? AND issued_at=?",
                (nonce, user_id, issued_at),
            )).fetchone()
            await db.execute("DELETE FROM webapp_unlocks WHERE nonce=?", (nonce,))
            await db.commit()
        return bool(row and (parse_datetime(row[0]) or utc_now()) > utc_now())

    async def consume_skip(self, user_id: int) -> tuple[bool, timedelta | None]:
        await self.ensure_user(user_id)
        now = utc_now()
        async with aiosqlite.connect(self.path) as db:
            await db.execute("BEGIN IMMEDIATE")
            row = await (await db.execute("SELECT last_skip_at FROM users WHERE user_id = ?", (user_id,))).fetchone()
            last_skip = parse_datetime(row[0])
            if last_skip and now - last_skip < timedelta(hours=24):
                await db.rollback()
                return False, timedelta(hours=24) - (now - last_skip)
            await db.execute("UPDATE users SET last_skip_at = ? WHERE user_id = ?", (now.isoformat(), user_id))
            await db.commit()
            return True, None

    async def record_payment(
        self, payment_id: str, user_id: int, plan_days: int, gateway: str,
        amount_usd: float,
    ) -> None:
        await self.ensure_user(user_id)
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "INSERT INTO transactions "
                "(payment_id, user_id, plan_days, gateway, amount_usd, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, 'Pending', ?)",
                (payment_id, user_id, plan_days, gateway, amount_usd, utc_now().isoformat()),
            )
            await db.commit()

    async def set_invoice_message(self, payment_id: str, chat_id: int, message_id: int) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE transactions SET invoice_chat_id=?, invoice_message_id=? WHERE payment_id=?",
                (chat_id, message_id, payment_id),
            )
            await db.commit()

    async def get_transaction(self, payment_id: str) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            row = await (await db.execute(
                "SELECT * FROM transactions WHERE payment_id = ?", (payment_id,)
            )).fetchone()
            return dict(row) if row else None

    async def update_transaction_status(self, payment_id: str, status: str) -> None:
        async with aiosqlite.connect(self.path) as db:
            await db.execute(
                "UPDATE transactions SET status=? WHERE payment_id=? AND status='Pending'",
                (status, payment_id),
            )
            await db.commit()

    async def fulfill_payment(self, payment_id: str, amount_usd: float) -> dict[str, Any] | None:
        async with aiosqlite.connect(self.path) as db:
            db.row_factory = aiosqlite.Row
            await db.execute("BEGIN IMMEDIATE")
            txn = await (await db.execute(
                "SELECT * FROM transactions WHERE payment_id = ?", (payment_id,)
            )).fetchone()
            if not txn or txn["status"] == "Paid":
                await db.rollback()
                return None
            if txn["status"] != "Pending" or abs(float(txn["amount_usd"]) - amount_usd) > 0.001:
                await db.rollback()
                return None
            user = await (await db.execute(
                "SELECT premium_expiry FROM users WHERE user_id = ?", (txn["user_id"],)
            )).fetchone()
            now = utc_now()
            expiry = parse_datetime(user["premium_expiry"])
            start = expiry if expiry and expiry > now else now
            new_expiry = start + timedelta(days=int(txn["plan_days"]))
            await db.execute(
                "UPDATE users SET premium_expiry=? WHERE user_id=?",
                (new_expiry.isoformat(), txn["user_id"]),
            )
            await db.execute(
                "UPDATE transactions SET status='Paid', paid_at=? WHERE payment_id=?",
                (now.isoformat(), payment_id),
            )
            await db.commit()
            return {**dict(txn), "premium_expiry": new_expiry.isoformat()}

    async def user_id_for_payment(self, payment_id: str) -> int | None:
        txn = await self.get_transaction(payment_id)
        return int(txn["user_id"]) if txn else None
