"""Add competencies to rules, and initial text and a competency order to assignments

Revision ID: c5e8b2d7f094
Revises: a7d3e9f14c82
Create Date: 2027-01-12 14:45:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB


# revision identifiers, used by Alembic.
revision: str = "c5e8b2d7f094"
down_revision: Union[str, None] = "a7d3e9f14c82"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "academic_writing_schema"
COMPETENCY_COLUMNS = [
    ("rule", "competencies"),
    ("assignment", "competency_order"),
    ("interactive_check", "competency_order"),
]


def upgrade() -> None:
    for table, column in COMPETENCY_COLUMNS:
        op.add_column(
            table,
            sa.Column(column, JSONB(), nullable=False, server_default="[]"),
            schema=SCHEMA,
        )
    op.add_column(
        "assignment", sa.Column("initial_text", sa.String(), nullable=True), schema=SCHEMA
    )


def downgrade() -> None:
    op.drop_column("assignment", "initial_text", schema=SCHEMA)
    for table, column in COMPETENCY_COLUMNS:
        op.drop_column(table, column, schema=SCHEMA)
