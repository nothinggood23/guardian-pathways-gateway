import sqlite3
import tempfile
import unittest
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
