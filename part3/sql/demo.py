"""Build a separate SQLite practice database using only the standard library."""
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

SQL = Path(__file__).resolve().parent
TARGET = SQL.parent / "instance" / "task9-demo.sqlite"


def main():
    TARGET.parent.mkdir(exist_ok=True)
    if TARGET.exists():
        print("Demo already exists. Kept unchanged:", TARGET)
        return
    with TemporaryDirectory(dir=TARGET.parent) as folder:
        temp = Path(folder) / "new.sqlite"
        with closing(sqlite3.connect(temp)) as connection:
            for script in ("schema.sql", "seed.sql", "test_crud.sql"):
                connection.executescript((SQL / script).read_text(encoding="utf8"))
            if connection.execute("PRAGMA foreign_key_check").fetchall():
                raise RuntimeError("Foreign key check failed")
            if connection.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise RuntimeError("Database integrity check failed")
        TARGET.hardlink_to(temp)
    print("Demo ready:", TARGET)


if __name__ == "__main__":
    main()
