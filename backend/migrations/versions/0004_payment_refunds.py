"""Add pending payments, refunds, and payment-owned stock holds.

Revision ID: 0004_payment_refunds
Revises: 0003_training_jobs
"""
from alembic import op
import sqlalchemy as sa


revision = "0004_payment_refunds"
down_revision = "0003_training_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "pembayaran" not in tables:
        op.create_table(
            "pembayaran",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("transaksi_id", sa.Integer(), sa.ForeignKey("transaksi.id"), nullable=False),
            sa.Column("provider_order_id", sa.String(length=64), nullable=False),
            sa.Column("jumlah", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("kedaluwarsa_pada", sa.DateTime(), nullable=False),
            sa.Column("jenis_pembayaran", sa.String(length=50), nullable=True),
            sa.Column("provider_transaksi_id", sa.String(length=100), nullable=True),
            sa.Column("dibuat_pada", sa.DateTime(), nullable=False),
            sa.Column("diperbarui_pada", sa.DateTime(), nullable=False),
            sa.Column("berhasil_pada", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("transaksi_id", name="uq_pembayaran_transaksi_id"),
            sa.UniqueConstraint("provider_order_id", name="uq_pembayaran_provider_order_id"),
        )

    if "refund" not in tables:
        op.create_table(
            "refund",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("pembayaran_id", sa.Integer(), sa.ForeignKey("pembayaran.id"), nullable=False),
            sa.Column("provider_refund_id", sa.String(length=100), nullable=True),
            sa.Column("jumlah", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False),
            sa.Column("alasan", sa.String(length=200), nullable=True),
            sa.Column("dibuat_pada", sa.DateTime(), nullable=False),
            sa.Column("diperbarui_pada", sa.DateTime(), nullable=False),
            sa.Column("selesai_pada", sa.DateTime(), nullable=True),
            sa.UniqueConstraint("pembayaran_id", name="uq_refund_pembayaran"),
            sa.UniqueConstraint("provider_refund_id", name="uq_refund_provider_refund_id"),
        )

    inspector = sa.inspect(bind)
    reservation_columns = {column["name"] for column in inspector.get_columns("reservasi_stok")}
    if "transaksi_id" not in reservation_columns:
        with op.batch_alter_table("reservasi_stok") as batch:
            batch.add_column(
                sa.Column(
                    "transaksi_id",
                    sa.Integer(),
                    sa.ForeignKey("transaksi.id", name="fk_reservasi_stok_transaksi_id"),
                    nullable=True,
                )
            )
    reservation_indexes = {index["name"] for index in sa.inspect(bind).get_indexes("reservasi_stok")}
    if "ix_reservasi_stok_transaksi_id" not in reservation_indexes:
        op.create_index("ix_reservasi_stok_transaksi_id", "reservasi_stok", ["transaksi_id"])

    status_column = next(
        column for column in sa.inspect(bind).get_columns("transaksi") if column["name"] == "status"
    )
    if getattr(status_column["type"], "length", None) != 24:
        with op.batch_alter_table("transaksi") as batch:
            batch.alter_column(
                "status",
                existing_type=sa.String(length=status_column["type"].length),
                type_=sa.String(length=24),
                existing_nullable=False,
            )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "refund" in tables:
        op.drop_table("refund")
    if "pembayaran" in tables:
        op.drop_table("pembayaran")

    inspector = sa.inspect(bind)
    if "reservasi_stok" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("reservasi_stok")}
        if "transaksi_id" in columns:
            indexes = {index["name"] for index in inspector.get_indexes("reservasi_stok")}
            if "ix_reservasi_stok_transaksi_id" in indexes:
                op.drop_index("ix_reservasi_stok_transaksi_id", table_name="reservasi_stok")
            with op.batch_alter_table("reservasi_stok") as batch:
                batch.drop_column("transaksi_id")

    if "transaksi" in inspector.get_table_names():
        status_column = next(
            column for column in inspector.get_columns("transaksi") if column["name"] == "status"
        )
        if getattr(status_column["type"], "length", None) != 10:
            with op.batch_alter_table("transaksi") as batch:
                batch.alter_column(
                    "status",
                    existing_type=sa.String(length=status_column["type"].length),
                    type_=sa.String(length=10),
                    existing_nullable=False,
                )
