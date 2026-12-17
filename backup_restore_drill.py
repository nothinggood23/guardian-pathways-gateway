"""Disposable SQLite backup/restore acceptance drill; never copies real records."""
import argparse
import sqlite3
import tempfile
from pathlib import Path

def snapshot(db):
    db.row_factory = None
    tables = [r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
    result = {}
    for name in tables:
        safe = '"' + name.replace('"', '""') + '"'
        result[name] = sorted((repr(row) for row in db.execute("SELECT * FROM " + safe)))
    return result

def drill(source):
    if not source.is_file():
        raise SystemExit("Source SQLite database does not exist")
    with tempfile.TemporaryDirectory() as folder:
        backup_path = Path(folder) / "backup.sqlite"
        restored_path = Path(folder) / "restored.sqlite"
        with sqlite3.connect(f"file:{source.resolve()}?mode=ro", uri=True) as original:
            assert original.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            baseline = snapshot(original)
            assert baseline, "Source database has no application tables"
            with sqlite3.connect(backup_path) as backup:
                original.backup(backup)
        with sqlite3.connect(backup_path) as backup, sqlite3.connect(restored_path) as restored:
            assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            backup.backup(restored)
        with sqlite3.connect(restored_path) as restored:
            assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert snapshot(restored) == baseline, "Restored records differ from original"
        print(f"PASS: SQLite backup/restore integrity; {len(baseline)} application tables compared")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    drill(parser.parse_args().source)
