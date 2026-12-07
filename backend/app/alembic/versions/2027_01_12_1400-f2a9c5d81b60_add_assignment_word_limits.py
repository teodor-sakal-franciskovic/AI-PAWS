"""Add word limits and "builds on previous assignments" to the assignment

Revision ID: f2a9c5d81b60
Revises: e1c8a4f7b305
Create Date: 2027-01-12 14:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "f2a9c5d81b60"
down_revision: Union[str, None] = "e1c8a4f7b305"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "academic_writing_schema"


def upgrade() -> None:
    op.add_column(
        "assignment", sa.Column("min_words", sa.Integer(), nullable=True), schema=SCHEMA
    )
    op.add_column(
        "assignment", sa.Column("max_words", sa.Integer(), nullable=True), schema=SCHEMA
    )
    op.add_column(
        "assignment",
        sa.Column(
            "builds_on_previous",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_column("assignment", "builds_on_previous", schema=SCHEMA)
    op.drop_column("assignment", "max_words", schema=SCHEMA)
    op.drop_column("assignment", "min_words", schema=SCHEMA)
