from typing import Literal

from pydantic import BaseModel, Field

from src.models.risk import CropId


class ChatIn(BaseModel):
    province_id: str
    crop: CropId = "rice"
    question: str = Field(min_length=1, max_length=500)


class ChatOut(BaseModel):
    answer: str
    province_id: str
    crop: CropId
    risk_level: Literal["low", "medium", "high"]
    confidence: Literal["high", "medium", "low"]
    disclaimer: str
