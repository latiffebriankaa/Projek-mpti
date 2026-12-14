"""Add item condition, manual reference, and stock-processed flag to refund.

Revision ID: 0006_refund_details
Revises: 0005_midtrans_snap_session
"""
from alembic import op
import sqlalchemy as sa


revision = "0006_refund_details"
down_revision = "0005_midtrans_snap_session"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("refund")}
    with op.batch_alter_table("refund") as batch:
        if "kondisi_barang" not in columns:
            batch.add_column(sa.Column("kondisi_barang", sa.String(length=20), server_default="layak_jual", nullable=False))
        if "referensi_manual" not in columns:
            batch.add_column(sa.Column("referensi_manual", sa.String(length=100), nullable=True))
        if "stok_diproses" not in columns:
            batch.add_column(sa.Column("stok_diproses", sa.Boolean(), server_default=sa.false(), nullable=False))
        if "diproses_oleh" not in columns:
            batch.add_column(
                sa.Column(
                    "diproses_oleh",
                    sa.Integer(),
                    sa.ForeignKey("pengguna.id", name="fk_refund_diproses_oleh"),
                    nullable=True,
                )
            )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("refund")}
    with op.batch_alter_table("refund") as batch:
        if "diproses_oleh" in columns:
            batch.drop_constraint("fk_refund_diproses_oleh", type_="foreignkey")
            batch.drop_column("diproses_oleh")
        if "stok_diproses" in columns:
            batch.drop_column("stok_diproses")
        if "referensi_manual" in columns:
            batch.drop_column("referensi_manual")
        if "kondisi_barang" in columns:
            batch.drop_column("kondisi_barang")
