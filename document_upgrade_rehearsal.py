"""Check document integration upgrade and rollback with a pinned fictional checkout."""
from contextlib import closing
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from m4_upgrade_acceptance import LEGACY_FIXTURE, ROOT, compare_old
from backup_restore_drill import snapshot

DOC_TABLES = ("demo_document_requests", "demo_document_receipts", "fictional_checkins")


def rehearsal(previous):
    with TemporaryDirectory(prefix="fictional-docs-upgrade-") as tmp:
        import os
        db, backup = (Path(tmp) / name for name in ("fixture.sqlite", "before.sqlite"))
        env = dict(os.environ, DATABASE=str(db), SECRET_KEY=secrets.token_hex(32),
                   ADMIN_PASSWORD_HASH="not-used-fictional-fixture", HTTPS="0")

        def run(code, source=ROOT):
            subprocess.run([sys.executable, "-c", code], cwd=source, env=env,
                           check=True, timeout=25)

        run(LEGACY_FIXTURE, previous)
        with closing(sqlite3.connect(db)) as old, closing(sqlite3.connect(backup)) as saved:
            baseline = snapshot(old)
            old.backup(saved)

        for _ in range(2):
            run("from app import app; assert app.test_client().get('/health').status_code == 200")
            compare_old(db, baseline, DOC_TABLES)

        run("""
from datetime import date
from app import DB
import document_workspace, staff, accounts
_, version = staff.authenticate(DB, "admin", "fictional-admin-password")
actor = ("admin", version)
case = 2
proof = accounts.authenticate(DB, case, "fictional-participant-password")
assert proof
req = document_workspace.create(DB, case, "orientation-v1",
                                date.today().isoformat(), actor=actor)
document_workspace.review(DB, case, req, "approve", actor=actor)
document_workspace.record_sample(DB, case, req, proof=proof, participant=True)
""")
        with closing(sqlite3.connect(db)) as current:
            assert current.execute("SELECT reminder FROM demo_document_requests").fetchone() == ("cancelled",)
            assert current.execute("SELECT request_id FROM demo_document_receipts").fetchone() == (1,)
            assert current.execute("PRAGMA foreign_key_check").fetchall() == []

        with closing(sqlite3.connect(backup)) as saved, closing(sqlite3.connect(db)) as target:
            saved.backup(target)
        run("from app import app; assert app.test_client().get('/health').status_code == 200", previous)
        compare_old(db, baseline)
    print("PASS: all pre-integration rows survived two boots and exact SQLite rollback")


if __name__ == "__main__":
    rehearsal(Path(sys.argv[1]).resolve())
