"""Add predefined faculties and link users to them

Revision ID: c4a7d9e2f581
Revises: b8e3f6a1d245
Create Date: 2027-01-12 13:15:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "c4a7d9e2f581"
down_revision: Union[str, None] = "b8e3f6a1d245"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "academic_writing_schema"
DEFAULT_FACULTY = "FTN"


def upgrade() -> None:
    op.create_table(
        "faculty",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False, unique=True),
        sa.Column("short_name", sa.String(), nullable=False, unique=True),
        schema=SCHEMA,
    )
    op.create_table(
        "user_faculty",
        sa.Column(
            "user_id", sa.Integer(), sa.ForeignKey(f"{SCHEMA}.user.id"), primary_key=True
        ),
        sa.Column(
            "faculty_id",
            sa.Integer(),
            sa.ForeignKey(f"{SCHEMA}.faculty.id"),
            primary_key=True,
        ),
        schema=SCHEMA,
    )
    op.create_index(
        f"ix_{SCHEMA}_user_faculty_faculty_id",
        "user_faculty",
        ["faculty_id"],
        schema=SCHEMA,
    )
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.faculty (short_name, name)
        VALUES ('FTN', 'Fakultet tehničkih nauka'),
               ('PMF', 'Prirodno-matematički fakultet')
        """
    )
    # Students get the faculty their free-text value names, otherwise the default one.
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.user_faculty (user_id, faculty_id)
        SELECT u.id, COALESCE(
            (SELECT f.id FROM {SCHEMA}.faculty f
             WHERE LOWER(TRIM(u.faculty)) IN (LOWER(f.short_name), LOWER(f.name))),
            (SELECT f.id FROM {SCHEMA}.faculty f WHERE f.short_name = '{DEFAULT_FACULTY}')
        )
        FROM {SCHEMA}."user" u
        JOIN {SCHEMA}.role r ON r.id = u.role_id
        WHERE r.name = 'Student'
        """
    )
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.user_faculty (user_id, faculty_id)
        SELECT u.id, f.id
        FROM {SCHEMA}."user" u
        JOIN {SCHEMA}.role r ON r.id = u.role_id
        JOIN {SCHEMA}.faculty f ON f.short_name = '{DEFAULT_FACULTY}'
        WHERE r.name = 'Instructor'
        """
    )


def downgrade() -> None:
    op.drop_table("user_faculty", schema=SCHEMA)
    op.drop_table("faculty", schema=SCHEMA)
