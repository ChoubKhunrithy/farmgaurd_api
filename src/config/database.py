"""Persistence (MongoDB). Collections: reports, telegram_subs. Sync pymongo; call via run_in_threadpool from async code."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from src.config.mongo import collections


class Database:
    # ---------------------------------------------------------------- helpers
    @staticmethod
    def new_id() -> str:
        return uuid.uuid4().hex

    @staticmethod
    def now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    @staticmethod
    def _out(doc: dict | None) -> dict | None:
        if doc is None:
            return None
        d = dict(doc)
        d["id"] = d.pop("_id")
        return d

    def ensure_indexes(self) -> None:
        collections("reports").create_index([("status", 1), ("created_at", -1)])
        collections("reports").create_index([("province_id", 1), ("created_at", -1)])

    # ---------------------------------------------------------------- reports
    def create_report(self, province_id: str, kind: str, severity: int, note: str,
                      lat: float | None, lon: float | None) -> str:
        rid = self.new_id()
        collections("reports").insert_one({
            "_id": rid, "created_at": self.now(), "province_id": province_id, "kind": kind,
            "severity": severity, "note": note, "lat": lat, "lon": lon, "status": "pending"})
        return rid

    def list_reports(self, status: str | None, province_id: str | None, limit: int = 100) -> list[dict]:
        q: dict[str, Any] = {}
        if status:
            q["status"] = status
        if province_id:
            q["province_id"] = province_id
        cur = collections("reports").find(q).sort("created_at", -1).limit(max(1, min(limit, 500)))
        return [self._out(d) for d in cur]  # type: ignore[misc]

    def set_report_status(self, report_id: str, status: str) -> bool:
        return collections("reports").update_one({"_id": report_id}, {"$set": {"status": status}}).matched_count == 1

    def count_reports_by_status(self) -> dict[str, int]:
        out = {"pending": 0, "verified": 0, "rejected": 0}
        for r in collections("reports").aggregate([{"$group": {"_id": "$status", "n": {"$sum": 1}}}]):
            out[r["_id"]] = r["n"]
        return out

    # ---------------------------------------------------------------- telegram subscriptions
    def get_sub(self, chat_id: int) -> dict | None:
        d = collections("telegram_subs").find_one({"_id": chat_id})
        return None if d is None else {"chat_id": d["_id"], "province_id": d.get("province_id"),
                                       "crop": d.get("crop", "rice"), "last_level": d.get("last_level")}

    def set_sub_province(self, chat_id: int, province_id: str) -> None:
        collections("telegram_subs").update_one(
            {"_id": chat_id}, {"$set": {"province_id": province_id, "last_level": None}, "$setOnInsert": {"crop": "rice"}}, upsert=True)

    def set_sub_crop(self, chat_id: int, crop: str) -> None:
        collections("telegram_subs").update_one({"_id": chat_id}, {"$set": {"crop": crop}})

    def set_sub_last_level(self, chat_id: int, level: str) -> None:
        collections("telegram_subs").update_one({"_id": chat_id}, {"$set": {"last_level": level}})

    def delete_sub(self, chat_id: int) -> None:
        collections("telegram_subs").delete_one({"_id": chat_id})

    def all_subs(self) -> list[dict]:
        return [{"chat_id": d["_id"], "province_id": d.get("province_id"), "crop": d.get("crop", "rice"),
                 "last_level": d.get("last_level")}
                for d in collections("telegram_subs").find({"province_id": {"$ne": None}})]

    def count_subs(self) -> int:
        return collections("telegram_subs").count_documents({})


db = Database()
