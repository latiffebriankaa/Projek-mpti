from sqlalchemy import create_engine, inspect, UniqueConstraint
from alembic import command
from alembic import context

from app import models  # noqa: F401
from app.config import DATABASE_URL
from app.database import Base


def migration_database_url(config):
    return (
        config.attributes.get("database_url")
        or context.config.get_main_option("sqlalchemy.url")
        or DATABASE_URL
    )


def get_bind(config=None):
    url = migration_database_url(config) if config is not None else DATABASE_URL
    return create_engine(url)


def schema_mismatches(connection):
    inspector = inspect(connection)
    table_names = set(inspector.get_table_names())
    mismatches = []

    extra_tables = sorted(table_names - set(Base.metadata.tables) - {"alembic_version"})
    if extra_tables:
        mismatches.append(f"unexpected tables: {extra_tables}")

    for table_name, table in Base.metadata.tables.items():
        if table_name not in table_names:
            mismatches.append(f"missing table: {table_name}")
            continue

        actual_columns = {column["name"]: column for column in inspector.get_columns(table_name)}
        column_names = set(actual_columns)
        expected_columns = set(table.columns.keys())
        if column_names != expected_columns:
            missing = sorted(expected_columns - column_names)
            extra = sorted(column_names - expected_columns)
            if missing:
                mismatches.append(f"{table_name}: missing columns {missing}")
            if extra:
                mismatches.append(f"{table_name}: unexpected columns {extra}")

        for column_name, expected_column in table.columns.items():
            actual_column = actual_columns.get(column_name)
            if actual_column is None:
                continue

            actual_type = actual_column["type"]
            try:
                actual_type = actual_type.as_generic()
            except (AttributeError, NotImplementedError):
                pass
            expected_type = expected_column.type
            try:
                expected_type = expected_type.as_generic()
            except (AttributeError, NotImplementedError):
                pass

            actual_type_signature = (
                type(actual_type).__name__,
                getattr(actual_type, "length", None),
                getattr(actual_type, "precision", None),
                getattr(actual_type, "scale", None),
            )
            expected_type_signature = (
                type(expected_type).__name__,
                getattr(expected_type, "length", None),
                getattr(expected_type, "precision", None),
                getattr(expected_type, "scale", None),
            )
            if actual_type_signature != expected_type_signature:
                mismatches.append(
                    f"{table_name}.{column_name}: type does not match baseline "
                    f"(expected {expected_type_signature}, found {actual_type_signature})"
                )

            if bool(actual_column.get("nullable")) != bool(expected_column.nullable):
                mismatches.append(f"{table_name}.{column_name}: nullability does not match baseline")
            if bool(actual_column.get("primary_key", False)) != bool(expected_column.primary_key):
                mismatches.append(f"{table_name}.{column_name}: primary key does not match baseline")

            actual_default = actual_column.get("default")
            expected_default = None
            if expected_column.server_default is not None:
                expected_default = str(expected_column.server_default.arg)
            if actual_default is not None:
                actual_default = str(actual_default).strip().strip("'\"")
            if expected_default is not None:
                expected_default = str(expected_default).strip().strip("'\"")
            if actual_default != expected_default:
                mismatches.append(f"{table_name}.{column_name}: default does not match baseline")

        foreign_keys = {
            (
                tuple(foreign_key["constrained_columns"]),
                foreign_key["referred_table"],
                tuple(foreign_key["referred_columns"]),
            )
            for foreign_key in inspector.get_foreign_keys(table_name)
        }
        expected_foreign_keys = {
            (
                (foreign_key.parent.name,),
                foreign_key.column.table.name,
                (foreign_key.column.name,),
            )
            for foreign_key in table.foreign_keys
        }
        if foreign_keys != expected_foreign_keys:
            mismatches.append(f"{table_name}: foreign keys do not match baseline")

        actual_indexes = {
            (tuple(index["column_names"]), bool(index.get("unique")))
            for index in inspector.get_indexes(table_name)
        }
        actual_indexes.update(
            (tuple(constraint["column_names"]), True)
            for constraint in inspector.get_unique_constraints(table_name)
        )

        expected_indexes = set()
        for index in table.indexes:
            expected_indexes.add((tuple(index.columns.keys()), bool(index.unique)))
        for column in table.columns:
            if column.index:
                expected_indexes.add((tuple([column.name]), bool(column.unique)))
            if column.unique:
                expected_indexes.add((tuple([column.name]), True))
        for constraint in table.constraints:
            if isinstance(constraint, UniqueConstraint):
                expected_indexes.add((tuple(column.name for column in constraint.columns), True))

        if actual_indexes != expected_indexes:
            mismatches.append(f"{table_name}: indexes do not match baseline")

    return mismatches


def verify_baseline_schema(connection):
    mismatches = schema_mismatches(connection)
    if mismatches:
        raise RuntimeError("Schema mismatch: " + "; ".join(mismatches))


def stamp_verified_database(config, revision="0001_baseline"):
    database_url = migration_database_url(config)
    config.set_main_option("sqlalchemy.url", database_url)
    engine = create_engine(database_url)
    try:
        with engine.connect() as connection:
            verify_baseline_schema(connection)
        command.stamp(config, revision)
    finally:
        engine.dispose()


def run_migrations_offline() -> None:
    url = migration_database_url(context.config)
    context.configure(
        url=url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = migration_database_url(context.config)
    connectable = create_engine(url)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


try:
    offline_mode = context.is_offline_mode()
except (AttributeError, NameError):
    # env.py is importable outside an Alembic context for stamp verification.
    pass
else:
    if offline_mode:
        run_migrations_offline()
    else:
        run_migrations_online()
