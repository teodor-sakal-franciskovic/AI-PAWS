"""Evaluative prompt: no text for grade 2, and restore "examples on other topics"

The backend writes the text of a fulfilled rule itself. Revision e1c8a4f7b305
also rewrote the whole system prompt from a copy that predated b19c4f7e2d80, so
that revision's instruction is put back here.

Revision ID: b4c8f0a26d93
Revises: f2a9c5d81b60
Create Date: 2027-01-12 14:15:00.000000

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "b4c8f0a26d93"
down_revision: Union[str, None] = "f2a9c5d81b60"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


REPLACEMENTS = [
    (
        "- Grade 2: exactly one sentence saying what in the paper satisfies the rule.",
        "- Grade 2: an empty string.",
    ),
    (
        "Say why the grade was reduced, citing a quote or saying the element is absent, what is missing, and one concrete example of what would fix it.",
        "Say why the grade was reduced, citing a quote or saying the element is absent, and what is missing. Then show the fix with one concrete example on an unrelated topic, never rewriting the student's own text or supplying what their paper should say.",
    ),
]

REPLACE_INSTRUCTION = sa.text(
    """
    UPDATE academic_writing_schema.prompt_template
    SET system_text = REPLACE(system_text, :old_text, :new_text)
    WHERE purpose = 'Evaluative'
    """
)


def upgrade() -> None:
    for old_text, new_text in REPLACEMENTS:
        op.get_bind().execute(
            REPLACE_INSTRUCTION, {"old_text": old_text, "new_text": new_text}
        )


def downgrade() -> None:
    for old_text, new_text in REPLACEMENTS:
        op.get_bind().execute(
            REPLACE_INSTRUCTION, {"old_text": new_text, "new_text": old_text}
        )
