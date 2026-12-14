"""Add training jobs and versioned model artifacts.

Revision ID: 0003_training_jobs
Revises: 0002_training_samples
"""
from alembic import op
import sqlalchemy as sa


revision = "0003_training_jobs"
down_revision = "0002_training_samples"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "training_jobs" not in tables:
        op.create_table(
            "training_jobs",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("progress", sa.Integer(), nullable=False),
            sa.Column("error", sa.Text(), nullable=True),
            sa.Column("metrics", sa.JSON(), nullable=True),
            sa.Column("artifact_path", sa.String(length=255), nullable=True),
            sa.Column("claimed_by", sa.String(length=64), nullable=True),
            sa.Column("dibuat_pada", sa.DateTime(), nullable=False),
            sa.Column("dimulai_pada", sa.DateTime(), nullable=True),
            sa.Column("selesai_pada", sa.DateTime(), nullable=True),
        )
        op.create_index("ix_training_jobs_status", "training_jobs", ["status"])

    if "model_versions" not in tables:
        op.create_table(
            "model_versions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("training_job_id", sa.Integer(), sa.ForeignKey("training_jobs.id"), nullable=True),
            sa.Column("versi", sa.String(length=32), nullable=False),
            sa.Column("artifact_path", sa.String(length=255), nullable=False),
            sa.Column("aktif", sa.Boolean(), nullable=False),
            sa.Column("metrics", sa.JSON(), nullable=True),
            sa.Column("known_classes", sa.JSON(), nullable=True),
            sa.Column("dibuat_pada", sa.DateTime(), nullable=False),
            sa.UniqueConstraint("versi", name="uq_model_versions_versi"),
        )
        op.create_index("ix_model_versions_training_job_id", "model_versions", ["training_job_id"])
        op.create_index("ix_model_versions_active", "model_versions", ["aktif"])
    else:
        model_columns = {column["name"] for column in inspector.get_columns("model_versions")}
        if "known_classes" not in model_columns:
            op.add_column("model_versions", sa.Column("known_classes", sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())
    if "model_versions" in tables:
        op.drop_table("model_versions")
    if "training_jobs" in tables:
        op.drop_table("training_jobs")
