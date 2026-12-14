from datetime import datetime

from pydantic import NaiveDatetime, field_serializer

from ..base import Schema
from .memory_response import _iso_utc


class SearchItem(Schema):
    id: int
    content: str
    memory_type: str | None
    created_at: NaiveDatetime
    created_by: str | None = None
    updated_at: NaiveDatetime | None = None
    updated_by: str | None = None
    workspace_id: int | None
    workspace_name: str | None
    tags: list[str]
    rrf_score: float

    @field_serializer("created_at", "updated_at")
    def _serialize_ts(self, v: datetime | None) -> str | None:
        return _iso_utc(v)


class SearchResponse(Schema):
    results: list[SearchItem]
    query: str
