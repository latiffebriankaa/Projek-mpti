import argparse
from pathlib import Path

from alembic import command
from alembic.config import Config

from .config import DATABASE_URL


BACKEND_DIR = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description="Manage KasirVision database migrations")
    parser.add_argument("action", choices=("upgrade", "stamp"))
    action = parser.parse_args().action

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["database_url"] = DATABASE_URL
    if action == "upgrade":
        command.upgrade(config, "head")
    else:
        from migrations.env import stamp_verified_database

        stamp_verified_database(config)


if __name__ == "__main__":
    main()
