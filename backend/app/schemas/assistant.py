"""Request and response contracts for the grounded Smart Citizen Assistant."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.core.constants import DATA_ORIGINS, VERIFICATION_STATUSES

AssistantLanguage = Literal["auto", "en", "hi"]
AssistantState = Literal[
    "answered",
    "needs_location",
    "needs_auth",
    "needs_reference",
    "needs_entity",
    "no_results",
    "unsupported",
]
AssistantCardType = Literal[
    "facility",
    "prediction",
    "hospital",
    "doctor",
    "route",
    "stop",
    "station",
    "train",
    "complaint",
]


class AssistantLocation(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    label: str | None = Field(default=None, max_length=160)
    radius_km: float = Field(default=25, gt=0, le=100)

    @field_validator("label")
    @classmethod
    def _clean_label(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(value.split())
        return cleaned[:160] or None


class AssistantQuery(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    language: AssistantLanguage = "auto"
    location: AssistantLocation | None = None

    @field_validator("message")
    @classmethod
    def _clean_message(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("message cannot be blank")
        return cleaned


class AssistantFact(BaseModel):
    label: str = Field(min_length=1, max_length=100)
    value: str = Field(max_length=1000)


class AssistantCard(BaseModel):
    type: AssistantCardType
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=240)
    subtitle: str | None = Field(default=None, max_length=400)
    href: str = Field(min_length=1, max_length=500)
    facts: list[AssistantFact] = Field(default_factory=list, max_length=12)
    source_name: str | None = Field(default=None, max_length=240)
    source_url: str | None = Field(default=None, max_length=500)
    data_origin: Literal[*DATA_ORIGINS] | None = None
    verification_status: Literal[*VERIFICATION_STATUSES] | None = None
    distance_km: float | None = Field(default=None, ge=0)
    disclaimer: str | None = Field(default=None, max_length=800)


class AssistantResponse(BaseModel):
    state: AssistantState
    language: Literal["en", "hi"]
    intent: str = Field(max_length=60)
    answer: str = Field(min_length=1, max_length=2000)
    cards: list[AssistantCard] = Field(default_factory=list, max_length=8)
    suggestions: list[str] = Field(default_factory=list, max_length=6)
    disclaimer: str | None = Field(default=None, max_length=1000)
