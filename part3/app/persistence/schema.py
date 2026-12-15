"""Prepare development tables while retaining unmapped Task 7 rows."""
from sqlalchemy import inspect

from app.extensions import db


def prepare_schema():
    """Prepare and upgrade development SQLite tables atomically."""
    engine = db.engine
    if engine.dialect.name != "sqlite":
        db.create_all()
        return
    with engine.connect() as connection:
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            schema = inspect(connection)
            tables = set(schema.get_table_names())
            common = {"id", "created_at", "updated_at"}
            previous = {
                "places": common | {"title", "description", "price", "latitude", "longitude"},
                "reviews": common | {"text", "rating"},
            }
            legacy = []
            for name, old_columns in previous.items():
                if name not in tables:
                    continue
                columns = {c["name"] for c in schema.get_columns(name)}
                if columns == old_columns:
                    legacy.append(name)
                elif not set(db.metadata.tables[name].columns.keys()) <= columns:
                    raise RuntimeError(f"Unexpected schema for {name}. Migration stopped.")
            if legacy:
                if (set(legacy) != set(previous) or "place_amenity" in tables or
                        {"task7_places", "task7_reviews"} & tables):
                    raise RuntimeError("Mixed schema detected. Migration stopped.")
                for name in legacy:
                    connection.exec_driver_sql(
                        f'ALTER TABLE "{name}" RENAME TO "task7_{name}"')
            db.metadata.create_all(connection)
            if "amenities" in tables:
                _ensure_unique_amenities(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise


def _ensure_unique_amenities(connection):
    """Upgrade existing SQLite tables without rewriting any records."""
    unique = connection.exec_driver_sql("""
        SELECT 1 FROM pragma_index_list('amenities') AS idx
        WHERE idx."unique" = 1 AND idx.partial = 0
          AND (SELECT count(*) FROM pragma_index_info(idx.name)) = 1
          AND (SELECT name FROM pragma_index_info(idx.name)) = 'name'
    """).scalar()
    if unique:
        return
    duplicate = connection.exec_driver_sql("""
        SELECT 1 FROM amenities GROUP BY name HAVING count(*) > 1 LIMIT 1
    """).scalar()
    if duplicate:
        raise RuntimeError(
            "Duplicate amenity names. Resolve duplicates before restarting. "
            "No rows were changed."
        )
    connection.exec_driver_sql(
        "CREATE UNIQUE INDEX uq_amenities_name ON amenities(name)"
    )
