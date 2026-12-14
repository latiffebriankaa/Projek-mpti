"""Add labeled training samples.

Revision ID: 0002_training_samples
Revises: 0001_baseline
"""
from alembic import op
import sqlalchemy as sa


revision = "0002_training_samples"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "sampel_latih" in sa.inspect(op.get_bind()).get_table_names():
        return

    op.create_table(
        "sampel_latih",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("produk_id", sa.Integer(), sa.ForeignKey("produk.id"), nullable=False),
        sa.Column("foto_path", sa.String(length=255), nullable=False),
        sa.Column("capture_group", sa.String(length=64), nullable=False),
        sa.Column("kotak_x1", sa.Float(), nullable=False),
        sa.Column("kotak_y1", sa.Float(), nullable=False),
        sa.Column("kotak_x2", sa.Float(), nullable=False),
        sa.Column("kotak_y2", sa.Float(), nullable=False),
        sa.Column("split", sa.String(length=5), nullable=False),
        sa.Column("label_status", sa.String(length=10), nullable=False),
        sa.Column("dibuat_pada", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_sampel_latih_produk_id", "sampel_latih", ["produk_id"])
    op.create_index("ix_sampel_latih_produk_split", "sampel_latih", ["produk_id", "split"])
    op.create_index("ix_sampel_latih_produk_capture", "sampel_latih", ["produk_id", "capture_group"])


def downgrade() -> None:
    if "sampel_latih" not in sa.inspect(op.get_bind()).get_table_names():
        return
    op.drop_table("sampel_latih")
