from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash
import accounts
import case_records
import checkins
import enrollment
import ledger
import staff


class CheckinTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.db = root.name + "/case-fixtures.sqlite"
        with patch.dict("os.environ", dict(SECRET_KEY="checkin-test-secret", HTTPS="0", DATABASE=cls.db,
                ADMIN_PASSWORD_HASH=generate_password_hash("fake-admin-password"))):
            spec = spec_from_file_location("checkin_test_app", Path(__file__).with_name("app.py"))
            module = module_from_spec(spec)
            spec.loader.exec_module(module)
        cls.app = module.app
        cls.app.config["TESTING"] = True
        for user, role in (("admin","admin"),("caseworker","case_manager"),("finance","finance_officer")):
            staff.create(cls.db,user,f"fake-{user}-password",role)

    def setUp(self):
        self.admin = self.login(user="admin")
        with self.admin.session_transaction() as s:
            self.actor=(s["username"],s["staff_version"])

    def post(self, client, url, data, *, follow=False):
        with client.session_transaction() as s:
            csrf=s["csrf"]
        return client.post(url, data={"csrf":csrf,**data}, follow_redirects=follow)

    def login(self, user=None, cid=None):
        c=self.app.test_client()
        login="/login" if user else "/participant/login"
        self.assertEqual(c.get(login).status_code,200)
        payload={"username":user,"password":f"fake-{user}-password"} if user else {
            "case":cid,"password":"artificial-portal-password"}
        self.assertEqual(self.post(c,login,payload).status_code,302)
        return c

    def case(self, number, status="Active"):
        cid=enrollment.create(self.db,number,status)
        accounts.provision(self.db,cid,"artificial-portal-password")
        return cid,self.login(cid=cid)

    def action(self, client, url, action, version=0, key="orientation", *, follow=False):
        return self.post(client,url,{"milestone":key,"version":str(version),"action":action},follow=follow)

    def test_retry_transitions_and_stale_staff_review(self):
        cid,p=self.case(32101)
        worker=self.login(user="caseworker")
        case_records.assign(self.db,cid,*self.actor,"caseworker",True)
        own="/participant/checkins"
        staff_url=f"/case/{cid}/checkins"
        self.assertIn(b"Not submitted",p.get(own).data)
        accepted=self.action(p,own,"submit",follow=True)
        self.assertIn(b"Check-in updated.",accepted.data)
        self.assertIn(b"Awaiting staff review",accepted.data)
        self.assertEqual(self.action(p,own,"submit").status_code,303)
        self.assertEqual(self.action(worker,staff_url,"return",1).status_code,303)
        stale=self.action(self.admin,staff_url,"acknowledge",1)
        self.assertEqual(stale.status_code,409)
        self.assertIn(b"This check-in changed",stale.data)
        self.assertIn(b"Ready to retry",p.get(own).data)
        self.assertEqual(self.action(p,own,"submit",2).status_code,303)
        self.assertEqual(self.action(worker,staff_url,"acknowledge",3).status_code,303)
        self.assertEqual(self.action(worker,staff_url,"acknowledge",3).status_code,303)
        self.assertIn(b"Acknowledged",p.get(own).data)
        self.assertIn("Orientation — Pending",p.get("/participant").get_data(as_text=True))
        with ledger.transaction(self.db) as db:
            self.assertEqual(tuple(db.execute("SELECT state,version FROM fictional_checkins WHERE case_id=?",(cid,)).fetchone()),("acknowledged",4))
            self.assertEqual(db.execute("SELECT count(*) FROM audit WHERE target=? AND action LIKE 'fictional check-in%'",(cid,)).fetchone()[0],4)
            self.assertEqual(db.execute("SELECT sum(done) FROM requirements WHERE case_id=?",(cid,)).fetchone()[0],0)

    def test_assignment_revocation_participant_isolation_and_role_denials(self):
        one,p=self.case(32102)
        two,q=self.case(32103)
        worker=self.login(user="caseworker")
        finance=self.login(user="finance")
        url=f"/case/{one}/checkins"
        actor_url=f"/case/{two}/checkins"
        self.assertEqual(self.action(p,"/participant/checkins","submit").status_code,303)
        self.assertEqual(finance.get(url).status_code,403)
        self.assertEqual(q.get(url).status_code,403)
        self.assertIn(b"Not submitted",q.get("/participant/checkins").data)
        self.assertEqual(worker.get(url).status_code,403)
        self.assertEqual(self.action(worker,url,"acknowledge",1).status_code,403)
        case_records.assign(self.db,one,*self.actor,"caseworker",True)
        self.assertIn(b"Awaiting staff review",worker.get(url).data)
        self.assertEqual(worker.get(actor_url).status_code,403)
        case_records.assign(self.db,one,*self.actor,"caseworker",False)
        self.assertEqual(self.action(worker,url,"acknowledge",1).status_code,403)
        self.assertEqual(self.action(self.admin,url,"acknowledge",1).status_code,303)
        self.assertIn(b"Acknowledged",p.get("/participant/checkins").data)
        accounts.provision(self.db,one,"artificial-portal-replaced")
        self.assertEqual(p.get("/participant/checkins").status_code,403)

    def test_fixed_choices_csrf_and_pending_or_completed_states(self):
        cid,p=self.case(32104,"Pending")
        own="/participant/checkins"
        self.assertEqual(p.post(own,data={"wrong":"token"}).status_code,403)
        self.assertEqual(self.action(p,own,"submit",key="unknown").status_code,400)
        self.assertEqual(self.action(p,own,"acknowledge").status_code,400)
        self.assertEqual(self.post(p,own,{"action":"submit","milestone":"orientation","version":"0",
                                        "comment":"unaccepted text"}).status_code,400)
        self.assertEqual(self.action(p,own,"submit").status_code,409)
        self.assertNotIn(b"Submit orientation check-in",p.get(own).data)
        enrollment.update(self.db,cid,"Active")
        self.assertEqual(self.action(p,own,"submit").status_code,303)
        for requirement in enrollment.REQUIREMENTS:
            enrollment.mark(self.db,cid,requirement)
        enrollment.update(self.db,cid,"Completed")
        self.assertEqual(self.action(self.admin,f"/case/{cid}/checkins","return",1).status_code,409)
        with ledger.transaction(self.db) as db:
            self.assertEqual(db.execute("SELECT state FROM fictional_checkins WHERE case_id=?",(cid,)).fetchone()[0],"submitted")

    def test_additive_schema_exact_prior_and_repeat_start(self):
        path=self.db + "-prior"
        ledger.initialize(path)
        enrollment.initialize(path)
        old_id=enrollment.create(path,32105,"Active")
        old_rows=[]
        with ledger.transaction(path) as db:
            old_rows=list(db.iterdump())
        checkins.initialize(path)
        checkins.initialize(path)
        with ledger.transaction(path) as db:
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
            self.assertEqual([x for x in db.iterdump() if "fictional_checkins" not in x], old_rows)
            self.assertEqual(db.execute("SELECT status FROM cases WHERE id=?",(old_id,)).fetchone()[0],"Active")
