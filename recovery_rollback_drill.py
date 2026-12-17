"""Disposable-only SQLite rollback rehearsal. Never run against real records."""
import sqlite3
import sys
import tempfile
from pathlib import Path

def run(path):
    with tempfile.TemporaryDirectory() as tmp:
        backup = Path(tmp) / "before.sqlite"
        with sqlite3.connect(path) as live, sqlite3.connect(backup) as saved:
            assert live.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            original = live.execute("SELECT status FROM cases WHERE agreement='DEMO-987654'").fetchone()
            assert original == ("Active",), "Expected disposable fixture missing"
            live.backup(saved)
        with sqlite3.connect(path) as live:
            live.execute("UPDATE cases SET status='Pending' WHERE agreement='DEMO-987654'")
            assert live.execute("SELECT status FROM cases WHERE agreement='DEMO-987654'").fetchone() == ("Pending",)
        with sqlite3.connect(backup) as saved, sqlite3.connect(path) as live:
            saved.backup(live)
        with sqlite3.connect(path) as live:
            assert live.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert live.execute("SELECT status FROM cases WHERE agreement='DEMO-987654'").fetchone() == original
            assert live.execute("SELECT count(*) FROM requirements WHERE case_id=(SELECT id FROM cases WHERE agreement='DEMO-987654')").fetchone()[0] == 3
            assert live.execute("SELECT count(*) FROM audit WHERE action='demo enrollment'").fetchone()[0] >= 1
        print("PASS: disposable SQLite backup, mutation, rollback and record integrity")

if __name__ == "__main__":
    run(Path(sys.argv[1]))
