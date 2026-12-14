"""Persist Midtrans Snap checkout session for idempotent retries.

Revision ID: 0005_midtrans_snap_session
Revises: 0004_payment_refunds
"""
from alembic import op
import sqlalchemy as sa


revision = "0005_midtrans_snap_session"
down_revision = "0004_payment_refunds"
branch_labels = None
depends_on = None


def upgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("pembayaran")}
    if "snap_token" not in columns:
        op.add_column("pembayaran", sa.Column("snap_token", sa.String(length=255), nullable=True))
    if "snap_redirect_url" not in columns:
        op.add_column("pembayaran", sa.Column("snap_redirect_url", sa.String(length=500), nullable=True))
    if "snap_session_status" not in columns:
        op.add_column("pembayaran", sa.Column("snap_session_status", sa.String(length=24), nullable=True))


def downgrade() -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("pembayaran")}
    if "snap_redirect_url" in columns:
        op.drop_column("pembayaran", "snap_redirect_url")
    if "snap_session_status" in columns:
        op.drop_column("pembayaran", "snap_session_status")
    if "snap_token" in columns:
        op.drop_column("pembayaran", "snap_token")
