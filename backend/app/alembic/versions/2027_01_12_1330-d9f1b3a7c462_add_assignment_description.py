"""Add a description to assignments

Revision ID: d9f1b3a7c462
Revises: c4a7d9e2f581
Create Date: 2027-01-12 13:30:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d9f1b3a7c462"
down_revision: Union[str, None] = "c4a7d9e2f581"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "academic_writing_schema"


def upgrade() -> None:
    op.add_column(
        "assignment",
        sa.Column("description", sa.String(), nullable=True),
        schema=SCHEMA,
    )


def downgrade() -> None:
    op.drop_column("assignment", "description", schema=SCHEMA)
