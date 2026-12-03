from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

KINDS = ("flood", "dry_spell", "crop_damage")
STATUSES = ("pending", "verified", "rejected")


class ReportIn(BaseModel):
    province_id: str
    kind: Literal["flood", "dry_spell", "crop_damage"]
    severity: int = Field(ge=1, le=3)
    note: str = Field(min_length=1, max_length=280)
    lat: float | None = None
    lon: float | None = None

    @field_validator("note")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("note must not be empty")
        return v

    @model_validator(mode="after")
    def _coords(self) -> "ReportIn":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("lat and lon must be given together")
        if self.lat is not None:
            if not (10.0 <= self.lat <= 15.0 and 102.0 <= self.lon <= 108.0):  # type: ignore[operator]
                raise ValueError("coordinates outside Cambodia")
            self.lat, self.lon = round(self.lat, 2), round(self.lon, 2)  # ~1 km: protects farmer privacy
        return self


class ReportOut(BaseModel):
    id: str
    created_at: str
    province_id: str
    kind: str
    severity: int
    note: str
    lat: float | None
    lon: float | None
    status: Literal["pending", "verified", "rejected"]
