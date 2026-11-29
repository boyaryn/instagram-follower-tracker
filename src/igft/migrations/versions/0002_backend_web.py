"""Rename the stored backend value `instaloader` to `web`.

The library of that name is no longer used. Existing rows in `scans` and `session_checks` are rewritten, and the
check constraints that list the allowed values are replaced. Nothing else is touched: tags and marks on persons are
not involved.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

# Frozen copies: a migration must not change when the application enums do.
OLD_BACKENDS = ("instaloader",)
NEW_BACKENDS = ("web",)
TABLES = (("scans", "ck_scans_backend"), ("session_checks", "ck_session_checks_backend"))


def _one_of(column, values):
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _swap(old_value: str, new_value: str, allowed) -> None:
    for table, constraint in TABLES:
        # The old constraint only allows the old value, so it has to go before the rows can change.
        op.drop_constraint(op.f(constraint), table, type_="check")
        op.execute(sa.text(f"UPDATE {table} SET backend = :new WHERE backend = :old").bindparams(new=new_value, old=old_value))
        op.create_check_constraint(op.f(constraint), table, _one_of("backend", allowed))


def upgrade() -> None:
    _swap(OLD_BACKENDS[0], NEW_BACKENDS[0], NEW_BACKENDS)


def downgrade() -> None:
    _swap(NEW_BACKENDS[0], OLD_BACKENDS[0], OLD_BACKENDS)
