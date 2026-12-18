"""End-to-end release rehearsal against disposable fictional records only.

Run from the current checkout with the path to an archived pre-M4 checkout.
Needs Playwright with Chromium, or CHROMIUM_EXECUTABLE set to a test binary.
"""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import secrets
import selectors
import sqlite3
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright
from backup_restore_drill import snapshot

ROOT = Path(__file__).resolve().parent
LEGACY_FIXTURE = """
import os,accounts,enrollment,ledger,staff
from app import DB
staff.create(DB,'admin','fictional-admin-password','admin')
staff.create(DB,'demo_worker','fictional-worker-password','case_manager')
i=enrollment.create(DB,431208,'Active')
assert i==2
enrollment.mark(DB,i,'Orientation')
accounts.provision(DB,i,'fictional-participant-password')
"""
SERVE = """
from werkzeug.serving import make_server
from app import app
import sys
server=make_server('127.0.0.1',int(sys.argv[1]),app)
print(server.server_port,flush=True)
server.serve_forever()
"""


@contextmanager
def serve(source, env, port=0):
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen([sys.executable,"-u","-c",SERVE,str(port)],cwd=source,
                                   env=env,stdout=subprocess.PIPE,stderr=log,text=True)
        try:

            with selectors.DefaultSelector() as ready:
                ready.register(process.stdout,selectors.EVENT_READ)
                if not ready.select(timeout=15):
                    raise RuntimeError("Timed out starting isolated fixture server")
            started=process.stdout.readline().strip()
            if not started.isdecimal():
                log.seek(0)
                raise RuntimeError(log.read().decode(errors="replace"))
            yield f"http://127.0.0.1:{started}",int(started)
        finally:
            process.terminate()
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(5)
            process.stdout.close()


def login(page, base, user, password):
    page.goto(base+"/login")
    page.get_by_label("Username").fill(user)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button",name="Sign in").click()
    page.wait_for_url(base+"/")


def compare_old(path, baseline, allowed_new=()):
    with sqlite3.connect(path) as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()==("ok",)
        assert conn.execute("PRAGMA foreign_key_check").fetchall()==[]
        rows=snapshot(conn)
    assert set(rows)==set(baseline)|set(allowed_new),sorted(rows)
    assert all(rows[name]==old for name,old in baseline.items())
    assert all(not rows[name] for name in allowed_new)


def test(previous):
    with tempfile.TemporaryDirectory(prefix="guardian-fictional-m4-") as temp, sync_playwright() as pw:
        db=Path(temp)/"fixture.sqlite"
        backup=Path(temp)/"pre-m4.sqlite"
        env=dict(os.environ,DATABASE=str(db),SECRET_KEY=secrets.token_hex(32),
                 ADMIN_PASSWORD_HASH="not-used-by-preprovisioned-rehearsal",HTTPS="0")
        subprocess.run([sys.executable,"-c",LEGACY_FIXTURE],cwd=previous,env=env,check=True,
                       timeout=20)
        browser=pw.chromium.launch(executable_path=os.getenv("CHROMIUM_EXECUTABLE") or None)
        admin=browser.new_page(viewport={"width":1440,"height":900},java_script_enabled=False)
        worker=browser.new_page(viewport={"width":320,"height":760},java_script_enabled=False)
        participant=browser.new_page(viewport={"width":390,"height":760},java_script_enabled=False)
        for page in (admin,worker,participant):
            page.set_default_timeout(8000)
        with serve(previous,env) as (base,port):
            login(admin,base,"admin","fictional-admin-password")
            login(worker,base,"demo_worker","fictional-worker-password")
            participant.goto(base+"/participant/login")
            participant.locator("input[name=case]").fill("2")
            participant.get_by_label("Password").fill("fictional-participant-password")
            participant.get_by_role("button",name="Sign in").click()
            participant.get_by_role("heading",name="Fictional Participant 431208").wait_for()
            assert participant.get_by_text("Orientation — Complete").is_visible()
        with sqlite3.connect(db) as old, sqlite3.connect(backup) as saved:
            baseline=snapshot(old)
            old.backup(saved)

        with serve(ROOT,env,port) as (base,_):
            compare_old(db,baseline,("case_profiles","case_assignments","case_label_drafts","directory_views",
                                     "demo_document_requests","demo_document_receipts","fictional_checkins"))
            # Cookies and proof for old synthetic accounts remain usable after the upgrade.
            participant.goto(base+"/participant")
            assert participant.get_by_role("heading",name="Fictional Participant 431208").is_visible()
            assert participant.get_by_text("Orientation — Complete").is_visible()
            assert participant.goto(base+"/case/2").status==403
            participant.goto(base+"/participant/login")
            participant.get_by_label("Case number",exact=True).fill("2")
            participant.get_by_label("Password",exact=True).fill("fictional-participant-password")
            participant.get_by_role("button",name="Sign in").press("Enter")
            assert participant.get_by_role("heading",name="Fictional Participant 431208").is_visible()
            case=base+"/case/2"
            worker.goto(case)
            assert not worker.get_by_label("Display label",exact=True).count()
            admin.goto(case)
            admin.get_by_role("button",name="Assign demo_worker",exact=True).click()
            worker.goto(case)
            worker.get_by_label("Display label",exact=True).fill("Fictional worker draft")
            worker.get_by_role("button",name="Save private draft").press("Enter")
            assert worker.get_by_text("Private saved draft:",exact=False).is_visible()
            admin.goto(case)
            assert not admin.get_by_text("Private saved draft:",exact=False).count()
            admin.get_by_label("Display label",exact=True).fill("Fictional admin label")
            admin.get_by_role("button",name="Save display label").click()

        with serve(ROOT,env,port) as (base,_):
            case=base+"/case/2"
            worker.goto(case)
            assert worker.get_by_role("alert").get_by_text("draft predates",exact=False).is_visible()
            assert worker.get_by_label("Display label",exact=True).input_value()=="Fictional worker draft"
            assert worker.get_by_text("Current label: Fictional admin label").is_visible()
            worker.get_by_role("button",name="Save reviewed label").press("Enter")
            assert worker.get_by_text("Current label: Fictional worker draft").is_visible()
            assert not worker.get_by_text("Private saved draft:",exact=False).count()
            admin.goto(case)
            admin.get_by_role("button",name="Remove assignment for demo_worker").click()
            worker.goto(case)
            assert not worker.get_by_label("Display label",exact=True).count()
            worker.goto(base+"/")
            worker.get_by_role("combobox",name="Status filter").select_option("Active")
            worker.get_by_role("button",name="Search",exact=True).press("Enter")
            worker.get_by_role("button",name="Save current filters").press("Enter")
            assert worker.get_by_role("link",name="Active · Case order").is_visible()
            admin.goto(base+"/")
            assert not admin.get_by_role("link",name="Active · Case order").count()
            participant.goto(base+"/participant")
            assert "Fictional worker draft" not in participant.locator("body").inner_text()
            assert participant.get_by_text("Orientation — Complete").is_visible()

        # Restore the pre-upgrade backup only after the rehearsal server is stopped.
        with sqlite3.connect(backup) as saved, sqlite3.connect(db) as target:
            saved.backup(target)
        compare_old(db,baseline)
        with serve(previous,env,port) as (base,_):
            participant.goto(base+"/participant")
            assert participant.get_by_role("heading",name="Fictional Participant 431208").is_visible()
            assert participant.get_by_text("Orientation — Complete").is_visible()
        browser.close()
    print("PASS: prior checkout, full legacy row comparison, existing sessions, assigned editing,"
          " private cross-restart draft recovery, preset isolation, and real backup rollback")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("previous",type=Path)
    args=parser.parse_args()
    test(args.previous.resolve())
