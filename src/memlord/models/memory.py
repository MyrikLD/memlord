import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

from .base import Base


class Memory(Base):
    __tablename__ = "memories"

    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    name = sa.Column(sa.Text, nullable=False)
    content = sa.Column(sa.Text, nullable=False)
    created_by = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    memory_type = sa.Column(sa.String(50), nullable=False)
    extra_data = sa.Column("metadata", JSONB, nullable=False, server_default="{}")
    created_at = sa.Column(
        sa.DateTime(timezone=False), server_default=sa.func.now(), nullable=False
    )
    updated_at = sa.Column(sa.DateTime(timezone=False), nullable=True)
    updated_by = sa.Column(
        sa.Integer, sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expires_at = sa.Column(sa.DateTime(timezone=False), nullable=True)
    workspace_id = sa.Column(
        sa.Integer,
        sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    embedding = sa.Column(Vector(384), nullable=True)
    search_vector = sa.Column(
        TSVECTOR,
        sa.Computed("to_tsvector('simple', content)", persisted=True),
        nullable=False,
    )

    __table_args__ = (
        sa.UniqueConstraint("content", "workspace_id", name="uq_memories_content_workspace"),
        sa.UniqueConstraint("name", "workspace_id", name="uq_memories_name_workspace"),
        sa.Index("ix_memories_search_vector", "search_vector", postgresql_using="gin"),
        sa.Index(
            "ix_memories_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )
