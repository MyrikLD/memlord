from datetime import UTC, datetime
from typing import Any

from pydantic import (
    NaiveDatetime,
    SerializerFunctionWrapHandler,
    field_serializer,
    model_serializer,
)

from .base import Schema


class MemoryAudit(Schema):
    """Who created / last changed a memory, and when. Names, not user ids."""

    created_at: NaiveDatetime
    created_by: str | None = None
    updated_at: NaiveDatetime | None = None
    updated_by: str | None = None
    is_personal: bool

    def mcp_fields(self) -> dict[str, Any]:
        """Audit fields for compact MCP list/search items.

        updated_at is always included; author names only for shared workspaces,
        where the author is not simply the caller.
        """
        fields: dict[str, Any] = {"updated_at": self.updated_at}
        if not self.is_personal:
            fields["created_by"] = self.created_by
            fields["updated_by"] = self.updated_by
        return fields


_AUDIT_KEYS = ("updated_at", "created_by", "updated_by")


class CompactAuditFields(Schema):
    """Optional audit fields for MCP list/search items, omitted from output when unset.

    Every key repeats on every row of an agent's context, so a never-updated memory
    or one in a personal workspace carries no null placeholders.
    """

    updated_at: NaiveDatetime | None = None
    created_by: str | None = None
    updated_by: str | None = None

    @field_serializer("updated_at")
    def _serialize_updated_at(self, v: datetime | None) -> str | None:
        return v.replace(tzinfo=UTC).isoformat() if v else None

    # No return annotation on purpose: annotating it (e.g. dict[str, Any]) replaces the
    # model's serialization JSON schema with a bare dict, and FastMCP derives tool
    # output schemas from it.
    @model_serializer(mode="wrap")
    def _drop_unset_audit(self, handler: SerializerFunctionWrapHandler):
        data = handler(self)
        for key in _AUDIT_KEYS:
            if data.get(key) is None:
                data.pop(key, None)
        return data
