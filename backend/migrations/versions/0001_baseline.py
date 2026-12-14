"""KasirVision current schema baseline.

Revision ID: 0001_baseline
Revises:
"""
from alembic import op
from sqlalchemy import inspect

from app.database import Base
from app import models  # noqa: F401


revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    existing_tables = set(inspector.get_table_names()) - {"alembic_version"}

    if existing_tables:
        raise RuntimeError(
            "Existing database has tables; verify it and use "
            "'alembic stamp 0001_baseline' instead of baseline upgrade"
        )

    Base.metadata.create_all(bind)


def downgrade() -> None:
    Base.metadata.drop_all(op.get_bind())
