"""Add the academic writing competencies

Revision ID: e2f6a9c3b715
Revises: c5e8b2d7f094
Create Date: 2027-01-12 15:00:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "e2f6a9c3b715"
down_revision: Union[str, None] = "c5e8b2d7f094"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "academic_writing_schema"


def upgrade() -> None:
    competency = op.create_table(
        "competency",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(), nullable=False, unique=True),
        sa.Column("name", sa.String(), nullable=False),
        schema=SCHEMA,
    )
    op.bulk_insert(
        competency,
        [
            {"code": "CON", "name": "Content"},
            {"code": "ORG", "name": "Organisation"},
            {"code": "MCH", "name": "Mechanics"},
            {"code": "GRM", "name": "Grammar"},
            {"code": "VOC", "name": "Vocabulary"},
        ],
    )


def downgrade() -> None:
    op.drop_table("competency", schema=SCHEMA)
