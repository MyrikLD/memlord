"""add memories.updated_at and memories.updated_by

Revision ID: e7f8a9b0c1d2
Revises: d4e5f6a1b2c3
Create Date: 2026-12-13 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e7f8a9b0c1d2"
down_revision: Union[str, Sequence[str], None] = "d4e5f6a1b2c3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("memories", sa.Column("updated_at", sa.DateTime(), nullable=True))
    op.add_column("memories", sa.Column("updated_by", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_memories_updated_by_users"),
        "memories",
        "users",
        ["updated_by"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_memories_updated_by_users"), "memories", type_="foreignkey")
    op.drop_column("memories", "updated_by")
    op.drop_column("memories", "updated_at")
