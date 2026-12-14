import os
from pathlib import Path
import subprocess
import sys

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.database import Base


BACKEND_DIR = Path(__file__).resolve().parents[1]


def run_migration_cli(database_url: str, data_dir: Path, action: str = "upgrade"):
    env = os.environ.copy()
    env["KV_DATABASE_URL"] = database_url
    env["KV_DATA_DIR"] = str(data_dir)
    return subprocess.run(
        [sys.executable, "-m", "app.migrate", action],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def test_migration_cli_upgrades_database(tmp_path):
    db_path = tmp_path / "cli.db"
    database_url = f"sqlite:///{db_path.as_posix()}"

    result = run_migration_cli(database_url, tmp_path)

    assert result.returncode == 0, result.stderr
    engine = create_engine(database_url)
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0006_refund_details"
    engine.dispose()


def test_migration_cli_propagates_migration_failure(tmp_path):
    db_path = tmp_path / "incompatible.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE unrelated (id INTEGER PRIMARY KEY)"))
    engine.dispose()

    result = run_migration_cli(database_url, tmp_path)

    assert result.returncode != 0
    assert "Existing database has tables" in result.stderr


def test_migration_cli_stamps_verified_existing_database(tmp_path):
    db_path = tmp_path / "legacy.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO pengguna (nama, nama_pengguna, kata_sandi_hash, peran, aktif, dibuat_pada) "
            "VALUES ('Admin Lama', 'admin_lama', 'hash', 'admin', 1, '2026-01-01 00:00:00')"
        ))
    engine.dispose()

    result = run_migration_cli(database_url, tmp_path, "stamp")

    assert result.returncode == 0, result.stderr
    engine = create_engine(database_url)
    with engine.connect() as connection:
        assert connection.execute(text(
            "SELECT nama_pengguna FROM pengguna WHERE nama_pengguna = 'admin_lama'"
        )).scalar_one() == "admin_lama"
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0001_baseline"
    engine.dispose()


def test_docker_migrates_before_starting_uvicorn():
    dockerfile = (BACKEND_DIR / "Dockerfile").read_text(encoding="utf-8")

    assert "COPY backend/migrations ./backend/migrations" in dockerfile
    assert "COPY backend/alembic.ini ./backend/alembic.ini" in dockerfile
    assert 'CMD ["sh", "-c", "python -m app.migrate upgrade && exec uvicorn ' in dockerfile


def test_compose_forwards_snap_expiry_only_to_backend():
    compose = (BACKEND_DIR.parent / "docker-compose.yml").read_text(encoding="utf-8")
    backend_service = compose.split("  backend:", 1)[1].split("  training-worker:", 1)[0]
    worker_service = compose.split("  training-worker:", 1)[1].split("  caddy:", 1)[0]

    assert "KV_MIDTRANS_SNAP_EXPIRY_MINUTES: ${KV_MIDTRANS_SNAP_EXPIRY_MINUTES:-15}" in backend_service
    assert "KV_MIDTRANS_SNAP_EXPIRY_MINUTES" not in worker_service


def alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["database_url"] = database_url
    return config


def test_upgrade_empty_database_creates_current_tables(tmp_path):
    db_path = tmp_path / "fresh.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    command.upgrade(alembic_config(database_url), "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert set(Base.metadata.tables).issubset(set(inspector.get_table_names()))

    expected_foreign_keys = {
        "transaksi": {
            ("kasir_id", "pengguna", "id"),
            ("dibatalkan_oleh", "pengguna", "id"),
        },
        "idempotensi_transaksi": {
            ("pengguna_id", "pengguna", "id"),
            ("transaksi_id", "transaksi", "id"),
        },
        "detail_transaksi": {
            ("transaksi_id", "transaksi", "id"),
            ("produk_id", "produk", "id"),
        },
        "riwayat_deteksi": {
            ("kasir_id", "pengguna", "id"),
            ("transaksi_id", "transaksi", "id"),
        },
        "sampel_latih": {
            ("produk_id", "produk", "id"),
        },
        "pergerakan_stok": {
            ("produk_id", "produk", "id"),
            ("pengguna_id", "pengguna", "id"),
        },
        "log_aktivitas": {
            ("pengguna_id", "pengguna", "id"),
        },
        "reservasi_stok": {
            ("produk_id", "produk", "id"),
            ("kasir_id", "pengguna", "id"),
            ("transaksi_id", "transaksi", "id"),
        },
        "pembayaran": {
            ("transaksi_id", "transaksi", "id"),
        },
        "refund": {
            ("pembayaran_id", "pembayaran", "id"),
            ("diproses_oleh", "pengguna", "id"),
        },
    }
    for table_name, expected in expected_foreign_keys.items():
        actual = {
            (constrained[0], referred_table, referred[0])
            for foreign_key in inspector.get_foreign_keys(table_name)
            for constrained in [foreign_key["constrained_columns"]]
            for referred in [foreign_key["referred_columns"]]
            for referred_table in [foreign_key["referred_table"]]
        }
        assert actual == expected
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() in (0, 1)
    engine.dispose()


def test_upgrade_rejects_non_empty_unversioned_database(tmp_path):
    db_path = tmp_path / "unrelated.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE data_lama (id INTEGER PRIMARY KEY)"))
    engine.dispose()

    with pytest.raises(RuntimeError, match="Existing application schema|Existing.*table|baseline upgrade"):
        command.upgrade(alembic_config(database_url), "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "data_lama" in inspector.get_table_names()
    with engine.connect() as connection:
        if "alembic_version" in inspector.get_table_names():
            assert connection.execute(text("SELECT COUNT(*) FROM alembic_version")).scalar() == 0
    engine.dispose()


def test_stamp_existing_database_preserves_rows(tmp_path):
    db_path = tmp_path / "existing.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO pengguna (nama, nama_pengguna, kata_sandi_hash, peran, aktif, dibuat_pada) "
            "VALUES ('Admin Lama', 'admin_lama', 'hash', 'admin', 1, '2026-01-01 00:00:00')"
        ))

    from migrations.env import stamp_verified_database

    stamp_verified_database(alembic_config(database_url), "0001_baseline")

    with engine.connect() as connection:
        row = connection.execute(text(
            "SELECT nama_pengguna FROM pengguna WHERE nama_pengguna = 'admin_lama'"
        )).scalar_one()
        version = connection.execute(text(
            "SELECT version_num FROM alembic_version"
        )).scalar_one()
    assert row == "admin_lama"
    assert version == "0001_baseline"
    engine.dispose()


def test_stamp_rejects_schema_mismatch(tmp_path):
    db_path = tmp_path / "mismatch.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE pengguna (id INTEGER PRIMARY KEY)"))
    engine.dispose()

    from migrations.env import stamp_verified_database

    with pytest.raises(RuntimeError, match="Schema mismatch"):
        stamp_verified_database(alembic_config(database_url), "0001_baseline")


def test_stamp_rejects_structurally_incompatible_pengguna_table(tmp_path):
    db_path = tmp_path / "structural-mismatch.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE pengguna"))
        connection.execute(text(
            "CREATE TABLE pengguna ("
            "id INTEGER, "
            "nama VARCHAR(101) NOT NULL, "
            "nama_pengguna VARCHAR(50) NOT NULL, "
            "kata_sandi_hash VARCHAR(100) NOT NULL, "
            "peran VARCHAR(10) NOT NULL, "
            "aktif BOOLEAN NOT NULL, "
            "dibuat_pada DATETIME NOT NULL"
            ")"
        ))
        connection.execute(text("CREATE INDEX extra_pengguna_index ON pengguna (nama)"))
    engine.dispose()

    from migrations.env import stamp_verified_database

    with pytest.raises(RuntimeError, match="Schema mismatch"):
        stamp_verified_database(alembic_config(database_url), "0001_baseline")


def test_upgrade_head_is_repeatable(tmp_path):
    db_path = tmp_path / "repeat.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    config = alembic_config(database_url)
    command.upgrade(config, "head")
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert set(Base.metadata.tables).issubset(set(inspector.get_table_names()))
    engine.dispose()


def test_midtrans_snap_migration_adds_session_columns_after_0004(tmp_path):
    db_path = tmp_path / "midtrans-snap-session.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    config = alembic_config(database_url)
    command.upgrade(config, "0004_payment_refunds")

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE pembayaran DROP COLUMN snap_redirect_url"))
        connection.execute(text("ALTER TABLE pembayaran DROP COLUMN snap_token"))
        connection.execute(text("ALTER TABLE pembayaran DROP COLUMN snap_session_status"))
    assert not {
        "snap_token",
        "snap_redirect_url",
        "snap_session_status",
    }.intersection(column["name"] for column in inspect(engine).get_columns("pembayaran"))
    engine.dispose()

    command.upgrade(config, "head")

    engine = create_engine(database_url)
    assert {"snap_token", "snap_redirect_url", "snap_session_status"}.issubset(
        {column["name"] for column in inspect(engine).get_columns("pembayaran")}
    )
    engine.dispose()


def test_upgrade_adds_training_samples_to_baseline_database(tmp_path):
    db_path = tmp_path / "baseline.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    config = alembic_config(database_url)
    engine = create_engine(database_url)
    Base.metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE sampel_latih"))
    engine.dispose()
    command.stamp(config, "0001_baseline")

    command.upgrade(config, "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert "sampel_latih" in inspector.get_table_names()
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0006_refund_details"
    engine.dispose()


def test_payment_refund_migration_adds_schema_to_0003_database(tmp_path):
    db_path = tmp_path / "payment-refunds.db"
    database_url = f"sqlite:///{db_path.as_posix()}"
    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text(
            "CREATE TABLE transaksi (id INTEGER PRIMARY KEY, status VARCHAR(10) NOT NULL)"
        ))
        connection.execute(text(
            "CREATE TABLE reservasi_stok ("
            "id INTEGER PRIMARY KEY, sesi VARCHAR(64) NOT NULL, produk_id INTEGER NOT NULL, "
            "jumlah INTEGER NOT NULL, kasir_id INTEGER NOT NULL, diperbarui DATETIME NOT NULL, "
            "CONSTRAINT uq_reservasi_sesi_produk UNIQUE (sesi, produk_id))"
        ))
    engine.dispose()

    config = alembic_config(database_url)
    command.stamp(config, "0003_training_jobs")
    command.upgrade(config, "head")

    engine = create_engine(database_url)
    inspector = inspect(engine)
    assert {"pembayaran", "refund"}.issubset(set(inspector.get_table_names()))
    assert {column["name"] for column in inspector.get_columns("reservasi_stok")} >= {"transaksi_id"}
    transaction_status = next(
        column for column in inspector.get_columns("transaksi") if column["name"] == "status"
    )
    assert transaction_status["type"].length == 24
    with engine.connect() as connection:
        assert connection.execute(text("SELECT version_num FROM alembic_version")).scalar_one() == "0006_refund_details"
    engine.dispose()
