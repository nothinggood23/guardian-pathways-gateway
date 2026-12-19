import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import accounts, case_records, enrollment, ledger, staff
from backup_restore_drill import snapshot


class CaseRecordsTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db = Path(self.folder.name) / "previous.sqlite"
        ledger.initialize(self.db)
        enrollment.initialize(self.db)
        accounts.initialize(self.db)
        staff.initialize(self.db)
        for user,role in (("admin","admin"),("worker","case_manager"),("billing","finance_officer")):
            staff.create(self.db,user,"fictional-test-password",role)
        self.case = enrollment.create(self.db,546129,"Active")
        enrollment.mark(self.db,self.case,"Orientation")
        accounts.provision(self.db,self.case,"fictional-participant-password")
        ledger.record(self.db,1,100,"test migration ledger entry")

    def actor(self,name):
        return name,staff.authenticate(self.db,name,"fictional-test-password")[1]

    def test_real_previous_schema_backup_upgrade_retry_and_rollback(self):
        restored=Path(self.folder.name)/"restored.sqlite"
        with sqlite3.connect(self.db) as old, sqlite3.connect(restored) as backup:
            baseline=snapshot(old)
            old.backup(backup)
        with patch.object(case_records,"SCHEMA",(case_records.SCHEMA[0],"INVALID SQL")):
            with self.assertRaises(sqlite3.OperationalError): case_records.initialize(self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(snapshot(c),baseline)
        case_records.initialize(self.db)
        case_records.save(self.db,self.case,*self.actor("admin"),0,"Demo check-in")
        with sqlite3.connect(self.db) as c:
            upgraded=snapshot(c)
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(),[])
            self.assertEqual(c.execute("PRAGMA integrity_check").fetchone(),("ok",))
            for table in baseline.keys()-{"audit"}:
                self.assertEqual(upgraded[table],baseline[table],table)
            self.assertIsNotNone(accounts.authenticate(self.db,self.case,"fictional-participant-password"))
        case_records.initialize(self.db)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(snapshot(c),upgraded)
        with sqlite3.connect(restored) as backup, sqlite3.connect(self.db) as c:
            backup.backup(c)
            self.assertEqual(snapshot(c),baseline)

    @unittest.skipUnless(os.name == "posix", "requires POSIX SIGKILL")
    def test_process_death_during_schema_upgrade_preserves_previous_state(self):
        with closing(sqlite3.connect(self.db)) as db:
            baseline = tuple(db.iterdump())
        child_program = """
from contextlib import contextmanager
import os
import signal
import sys
import case_records
import ledger

real_transaction = ledger.transaction

class InterruptAfterFirstStatement:
    def __init__(self, db):
        self.db = db
        self.applied = False

    def execute(self, sql):
        if self.applied:
            assert self.db.in_transaction
            exists = self.db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='case_profiles'"
            ).fetchone()
            assert exists is not None, "first schema change did not occur"
            print("Interrupted after first uncommitted schema statement", flush=True)
            os.kill(os.getpid(), signal.SIGKILL)
        result = self.db.execute(sql)
        self.applied = True
        return result

@contextmanager
def interrupted_transaction(path):
    with real_transaction(path) as db:
        yield InterruptAfterFirstStatement(db)

ledger.transaction = interrupted_transaction
case_records.initialize(sys.argv[1])
"""
        child = subprocess.run(
            [sys.executable, "-c", child_program, str(self.db)],
            cwd=Path(__file__).resolve().parent,
            capture_output=True, text=True, timeout=15, check=False,
        )
        self.assertEqual(child.returncode, -signal.SIGKILL, child.stderr)
        self.assertIn("Interrupted after first uncommitted schema statement", child.stdout)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(tuple(db.iterdump()), baseline)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertIsNotNone(accounts.authenticate(
            self.db, self.case, "fictional-participant-password"
        ))

        case_records.initialize(self.db)
        with closing(sqlite3.connect(self.db)) as db:
            upgraded = tuple(db.iterdump())
            self.assertNotEqual(upgraded, baseline)
            self.assertIsNotNone(db.execute(
                "SELECT 1 FROM sqlite_master WHERE name='case_profiles'"
            ).fetchone())
        case_records.initialize(self.db)
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(tuple(db.iterdump()), upgraded)
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone(), ("ok",))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
        self.assertIsNotNone(accounts.authenticate(
            self.db, self.case, "fictional-participant-password"
        ))

    def test_assignment_refresh_conflict_and_exact_audit(self):
        case_records.initialize(self.db)
        admin=self.actor("admin")
        worker=self.actor("worker")
        with self.assertRaises(PermissionError):
            case_records.save(self.db,self.case,*worker,0,"Unassigned")
        with self.assertRaises(PermissionError):
            case_records.read(self.db,self.case,*self.actor("billing"))
        with self.assertRaises(PermissionError): case_records.assign(self.db,self.case,*worker,"worker",True)
        with self.assertRaises(ValueError): case_records.assign(self.db,self.case,*admin,"billing",True)
        case_records.assign(self.db,self.case,*admin,"worker",True)
        case_records.assign(self.db,self.case,*admin,"worker",True)
        self.assertTrue(case_records.assignment_options(self.db,self.case,*admin)[0]["assigned"])
        label=case_records.read(self.db,self.case,*worker)
        self.assertEqual(label,{"editable":True,"version":0,"label":""})
        case_records.save(self.db,self.case,*admin,0,"First edit")
        with self.assertRaises(case_records.Conflict) as conflict:
            case_records.save(self.db,self.case,*worker,0,"Stale edit")
        self.assertEqual(conflict.exception.current["label"],"First edit")
        with self.assertRaises(PermissionError):
            case_records.save(self.db,1,*worker,0,"Other case")
        case_records.save(self.db,self.case,*worker,1,"Reviewed edit")
        case_records.save(self.db,self.case,*worker,2,"Reviewed edit")
        self.assertEqual(case_records.read(self.db,self.case,*admin)["version"],2)
        case_records.assign(self.db,self.case,*admin,"worker",False)
        with self.assertRaises(PermissionError):
            case_records.save(self.db,self.case,*worker,2,"Removed assignment")
        case_records.assign(self.db,self.case,*admin,"worker",True)
        with ledger.transaction(self.db) as c:
            c.execute("UPDATE staff_accounts SET disabled=1 WHERE username='worker'")
            self.assertEqual(c.execute("SELECT COUNT(*) FROM audit WHERE action='fictional case label updated'").fetchone()[0],2)
        with self.assertRaises(PermissionError):
            case_records.save(self.db,self.case,*worker,2,"Revoked")


    def test_private_drafts_expire_and_use_unique_generations(self):
        case_records.initialize(self.db)
        t=150000
        admin=self.actor("admin")
        worker=self.actor("worker")
        case_records.assign(self.db,self.case,*admin,"worker",True)
        case_records.update_draft(self.db,self.case,*admin,0,"Admin fictional draft","",now=t)
        initial=case_records.view(self.db,self.case,*admin,now=t)[1]
        self.assertEqual(initial["label"],"Admin fictional draft")
        self.assertIsNone(case_records.view(self.db,self.case,*worker,now=t)[1])
        self.assertIsNone(case_records.view(self.db,1,*admin,now=t)[1])
        case_records.update_draft(self.db,self.case,*worker,0,"Worker fictional draft","",now=t)
        worker_draft=case_records.view(self.db,self.case,*worker,now=t)[1]
        case_records.update_draft(self.db,self.case,*admin,0,"Updated draft",initial["token"],now=t+1)
        next_draft=case_records.view(self.db,self.case,*admin,now=t+1)[1]
        self.assertNotEqual(initial["token"],next_draft["token"])
        for op in (
            lambda: case_records.update_draft(self.db,self.case,*admin,0,"Stale",initial["token"],now=t+1),
            lambda: case_records.update_draft(self.db,self.case,*admin,0,"",initial["token"],discard=True,now=t+1),
            lambda: case_records.save(self.db,self.case,*admin,0,"Stale",initial["token"],now=t+1),
        ):
            with self.assertRaises(case_records.DraftConflict): op()
        self.assertEqual(case_records.view(self.db,self.case,*admin,now=t+1)[1],next_draft)
        case_records.save(self.db,self.case,*worker,0,"Worker reviewed",worker_draft["token"],now=t+2)
        self.assertIsNone(case_records.view(self.db,self.case,*worker,now=t+2)[1])
        with self.assertRaises(case_records.Conflict):
            case_records.save(self.db,self.case,*admin,0,"Old base",next_draft["token"],now=t+2)
        self.assertEqual(case_records.view(self.db,self.case,*admin,now=t+2)[1],next_draft)
        expiry=t+1+case_records.DRAFT_TTL
        self.assertIsNone(case_records.view(self.db,self.case,*admin,now=expiry)[1])
        with self.assertRaises(case_records.DraftConflict):
            case_records.save(self.db,self.case,*admin,1,"Expired",next_draft["token"],now=expiry)
        case_records.update_draft(self.db,self.case,*admin,1,"New after expiry","",now=expiry)
        new=case_records.view(self.db,self.case,*admin,now=expiry)[1]
        self.assertNotEqual(new["token"],next_draft["token"])
        case_records.update_draft(self.db,self.case,*admin,1,"",new["token"],discard=True,now=expiry)
        self.assertIsNone(case_records.view(self.db,self.case,*admin,now=expiry)[1])
        case_records.update_draft(self.db,self.case,*worker,1,"Removed assignment","",now=expiry)
        case_records.assign(self.db,self.case,*admin,"worker",False)
        case_records.assign(self.db,self.case,*admin,"worker",True)
        self.assertIsNone(case_records.view(self.db,self.case,*worker,now=expiry)[1])
        self.assertEqual(case_records.view(self.db,self.case,*admin,now=expiry)[0]["label"],"Worker reviewed")

    def test_directory_view_isolation_and_choice_validation(self):
        case_records.initialize(self.db)
        admin=self.actor("admin")
        worker=self.actor("worker")
        billing=self.actor("billing")
        case_records.change_directory_view(self.db,*admin,"Active","name",save=True)
        case_records.change_directory_view(self.db,*admin,"Active","name",save=True)
        self.assertEqual([tuple(r) for r in case_records.directory_views(self.db,*admin)],[("Active","name")])
        self.assertFalse(case_records.directory_views(self.db,*worker))
        case_records.change_directory_view(self.db,*worker,"Active","name",save=False)
        self.assertEqual(len(case_records.directory_views(self.db,*admin)),1)
        with self.assertRaises(PermissionError):
            case_records.change_directory_view(self.db,*billing,"Active","name",save=True)
        with self.assertRaises(ValueError):
            case_records.change_directory_view(self.db,*worker,"Active","unknown sort",save=True)
        with ledger.transaction(self.db) as c:
            self.assertEqual([x[1] for x in c.execute("PRAGMA table_info(directory_views)")],
                             ["username","status","sort"])
        case_records.change_directory_view(self.db,*admin,"Active","name",save=False)
        self.assertFalse(case_records.directory_views(self.db,*admin))

    def test_directory_filters_sort_only_eligible_rows_and_keep_ties_stable(self):
        rows=[{"id":3,"name":"Alpha","status":"Active","agreement":"DEMO-3"},
              {"id":5,"name":"Bravo","status":"Completed","agreement":"DEMO-5"},
              {"id":2,"name":"alpha","status":"Active","agreement":"DEMO-2"},
              {"id":4,"name":"Zulu","status":"Active","agreement":"DEMO-4"}]
        def ids(query,status,sort):
            return [p["id"] for p in case_records.directory_filter(rows,query,status,sort)]
        self.assertEqual(ids("","Active","name"),[2,3,4])
        self.assertEqual(ids("","Active","newest"),[4,3,2])
        self.assertEqual(ids("demo-3","Active","case"),[3])
        self.assertEqual(ids("alpha","Completed","case"),[])
