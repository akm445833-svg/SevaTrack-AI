"""Unified facility search schemas."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SearchItem(BaseModel):
    id: int
    facility_name: str
    facility_type: str
    state: str
    district: str
    city: str
    data_origin: str
    verification_status: str
    service_domain: str | None = None
    match_reason: str


class SearchResponse(BaseModel):
    query: str
    total: int
    items: list[SearchItem] = Field(default_factory=list)


class GlobalSearchItem(BaseModel):
    kind: str
    id: int
    title: str
    subtitle: str | None = None
    city: str | None = None
    state: str | None = None
    data_origin: str | None = None
    verification_status: str | None = None
    service_domain: str | None = None
    match_reason: str
    href: str


class GlobalSearchGroup(BaseModel):
    kind: str
    label: str
    items: list[GlobalSearchItem] = Field(default_factory=list)


class GlobalSearchResponse(BaseModel):
    query: str
    total: int
    groups: list[GlobalSearchGroup] = Field(default_factory=list)
