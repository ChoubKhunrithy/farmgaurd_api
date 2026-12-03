"""Telegram alert bot (separate process).  Run from the repo root:  python -m telegram_bot.main

Commands: /start /help /province <name> /crop <name> /risk /stop
Alerts fire when risk RISES to medium or high since the last check (subscriptions live in MongoDB).
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Awaitable, Callable, Protocol

import httpx

from src.config.database import db
from src.config.settings import settings
from src.data.provinces import BY_ID, CROPS, PROVINCES, Province
from src.services.advice import CONF_KM, LEVEL_KM, advice_for, drought_text
from src.services.openmeteo import OpenMeteoClient, UpstreamError
from src.services.risk_service import RiskService, Snapshot

log = logging.getLogger("farmguard.bot")
RANK = {"low": 0, "medium": 1, "high": 2}
HELP = ("សួស្តី! ខ្ញុំជា FarmGuard KH ជូនដំណឹងជំនន់ជាភាសាខ្មែរ។\n"
        "/province ឈ្មោះខេត្ត - ជ្រើសខេត្ត (ឧ. /province កំពង់ចាម)\n"
        "/crop ឈ្មោះដំណាំ - ស្រូវ ពោត ដំឡូងមី បន្លែ\n"
        "/risk - មើលហានិភ័យបច្ចុប្បន្ន\n"
        "/stop - ឈប់ទទួលការជូនដំណឹង\n"
        "ការព្យាករណ៍ជាការប៉ាន់ស្មានតាមម៉ូដែល សូមស្តាប់ដំណឹងអាជ្ញាធរផងដែរ។")
FOOT = "ទិន្នន័យ៖ Open-Meteo.com (CC BY 4.0), GloFAS/Copernicus"


class SubStore(Protocol):
    def get(self, chat_id: int) -> dict | None: ...
    def set_province(self, chat_id: int, province_id: str) -> None: ...
    def set_crop(self, chat_id: int, crop: str) -> None: ...
    def set_last(self, chat_id: int, level: str) -> None: ...
    def delete(self, chat_id: int) -> None: ...
    def all(self) -> list[dict]: ...


class MongoSubStore:
    """Subscription store backed by the `telegram_subs` collection (via src.config.database.db)."""

    def get(self, chat_id: int) -> dict | None:
        return db.get_sub(chat_id)

    def set_province(self, chat_id: int, province_id: str) -> None:
        db.set_sub_province(chat_id, province_id)

    def set_crop(self, chat_id: int, crop: str) -> None:
        db.set_sub_crop(chat_id, crop)

    def set_last(self, chat_id: int, level: str) -> None:
        db.set_sub_last_level(chat_id, level)

    def delete(self, chat_id: int) -> None:
        db.delete_sub(chat_id)

    def all(self) -> list[dict]:
        return db.all_subs()


def find_province(text: str) -> Province | None:
    t = text.strip().lower()
    for p in PROVINCES:
        if t in (p.id, p.name_en.lower(), p.name_km):
            return p
    return None


def find_crop(text: str) -> str | None:
    t = text.strip().lower()
    for k, km in CROPS.items():
        if t in (k, km):
            return k
    return None


def risk_text(s: Snapshot, p: Province, crop: str) -> str:
    a = s.assessment
    km, _ = advice_for(a, p.name_km, p.name_en, CROPS[crop], crop)
    lines = [f"📍 {p.name_km} · {CROPS[crop]}",
             f"ហានិភ័យជំនន់៖ {LEVEL_KM[a.level]} (ទំនុកចិត្តទិន្នន័យ៖ {CONF_KM[a.confidence]})", km]
    if s.drought.level in ("medium", "high"):
        lines.append(drought_text(s.drought.level, s.drought.outlook_dry_days, p.name_km, p.name_en, CROPS[crop])[0])
    lines.append(FOOT)
    return "\n".join(lines)


async def handle_message(text: str, chat_id: int, store: SubStore, service: RiskService) -> str:
    cmd, _, arg = text.strip().partition(" ")
    cmd = cmd.split("@")[0].lower()
    if cmd in ("/start", "/help"):
        return HELP
    if cmd == "/province":
        p = find_province(arg)
        if p is None:
            return "សូមជ្រើសខេត្ត៖ " + ", ".join(x.name_km for x in PROVINCES) + "\nឧ. /province កំពង់ចាម"
        store.set_province(chat_id, p.id)
        crop = store.get(chat_id)["crop"]  # type: ignore[index]
        try:
            return "✅ បានចុះឈ្មោះទទួលការជូនដំណឹង។\n" + risk_text(await service.snapshot(p), p, crop)
        except UpstreamError:
            return "✅ បានចុះឈ្មោះ។ ឥឡូវមិនអាចទាញទិន្នន័យបាន សូមសាកល្បង /risk ពេលក្រោយ។"
    if cmd == "/crop":
        if not store.get(chat_id):
            return "សូមជ្រើសខេត្តសិន៖ /province កំពង់ចាម"
        c = find_crop(arg)
        if c is None:
            return "សូមជ្រើសដំណាំ៖ " + ", ".join(CROPS.values())
        store.set_crop(chat_id, c)
        return f"✅ ដំណាំ៖ {CROPS[c]}"
    if cmd == "/risk":
        sub = store.get(chat_id)
        if not sub:
            return "សូមជ្រើសខេត្តសិន៖ /province កំពង់ចាម"
        p = BY_ID[sub["province_id"]]
        try:
            return risk_text(await service.snapshot(p), p, sub["crop"])
        except UpstreamError:
            return "មិនអាចទាញទិន្នន័យបានឥឡូវនេះ សូមសាកល្បងម្តងទៀតពេលក្រោយ។"
    if cmd == "/stop":
        store.delete(chat_id)
        return "បានឈប់ទទួលការជូនដំណឹង។ ចុះឈ្មោះម្តងទៀតតាម /province"
    return "មិនយល់ពាក្យបញ្ជា។ សូមវាយ /help"


Send = Callable[[int, str], Awaitable[None]]


async def notify_changes(store: SubStore, service: RiskService, send: Send) -> int:
    """Send an alert when risk rises to medium/high since the last check. Returns number of alerts sent."""
    sent = 0
    for sub in store.all():
        p = BY_ID.get(sub["province_id"])
        if p is None:
            continue
        try:
            snap = await service.snapshot(p)
        except UpstreamError:
            continue
        level, prev = snap.assessment.level, sub["last_level"]
        if prev is not None and RANK[level] > RANK[prev] and RANK[level] >= 1:
            try:
                await send(sub["chat_id"], "⚠️ ហានិភ័យកើនឡើង!\n" + risk_text(snap, p, sub["crop"]))
                sent += 1
            except Exception:  # keep last_level so we retry next cycle
                log.exception("send failed")
                continue
        store.set_last(sub["chat_id"], level)
    return sent


class TelegramClient:
    def __init__(self, client: httpx.AsyncClient, token: str):
        self._c, self._base = client, f"https://api.telegram.org/bot{token}"

    async def _call(self, method: str, payload: dict) -> list | dict:
        try:
            r = await self._c.post(f"{self._base}/{method}", json=payload, timeout=40)
            data = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise UpstreamError(f"telegram {method}: {e!r}") from e
        if not data.get("ok"):
            raise UpstreamError(f"telegram {method}: {data.get('description')}")
        return data["result"]

    async def get_updates(self, offset: int | None, timeout: int = 25) -> list[dict]:
        payload: dict = {"timeout": timeout, "allowed_updates": ["message"]}
        if offset is not None:
            payload["offset"] = offset
        return await self._call("getUpdates", payload)  # type: ignore[return-value]

    async def send_message(self, chat_id: int, text: str) -> None:
        await self._call("sendMessage", {"chat_id": chat_id, "text": text})


async def run(token: str, interval: float | None = None) -> None:
    interval = interval or float(settings.CACHE_TTL_SECONDS)
    async with httpx.AsyncClient(timeout=10, headers={"User-Agent": "FarmGuardKH-bot/0.3"}) as http:
        bot, store = TelegramClient(http, token), MongoSubStore()
        service = RiskService(OpenMeteoClient(http), ttl_seconds=interval)
        offset, last_check = None, 0.0
        while True:
            try:
                for u in await bot.get_updates(offset):
                    offset = u["update_id"] + 1
                    m = u.get("message") or {}
                    if m.get("text") and m.get("chat"):
                        reply = await handle_message(m["text"], m["chat"]["id"], store, service)
                        await bot.send_message(m["chat"]["id"], reply)
                if time.monotonic() - last_check >= interval:
                    last_check = time.monotonic()
                    await notify_changes(store, service, bot.send_message)
            except UpstreamError as e:
                log.warning("bot loop: %s", e)
                await asyncio.sleep(5)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    if not settings.TELEGRAM_BOT_TOKEN:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN (create a bot with @BotFather)")
    asyncio.run(run(settings.TELEGRAM_BOT_TOKEN))
