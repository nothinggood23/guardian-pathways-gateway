from datetime import date, timedelta
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash

import accounts
import case_records
import document_workspace as docs
import enrollment
import ledger
import staff


class ParticipantWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.db = root.name + "/fixture.sqlite"
        with patch.dict("os.environ", dict(SECRET_KEY="fixture-secret",
             ADMIN_PASSWORD_HASH=generate_password_hash("fixture-admin-password"),
             DATABASE=cls.db, HTTPS="0")):
            spec = spec_from_file_location("workspace_fixture_app", Path(__file__).with_name("app.py"))
            module = module_from_spec(spec)
            spec.loader.exec_module(module)
        cls.app = module.app
        cls.app.config["TESTING"] = True
        for name, role in (("admin","admin"), ("staffone","case_manager"), ("finance","finance_officer")):
            staff.create(cls.db, name, f"fixture-{name}-password", role)

    def setUp(self):
        self.admin = self.login("admin")
        with self.admin.session_transaction() as s:
            self.admin_actor = (s["username"],s["staff_version"])
        self.today = date.today().isoformat()

    def login(self, staff_name=None, case=None):
        c = self.app.test_client()
        path = "/login" if case is None else "/participant/login"
        self.assertEqual(c.get(path).status_code,200)
        data = {"username":staff_name,"password":f"fixture-{staff_name}-password"} if case is None else {
            "case":case,"password":"fixture-participant-only"}
        self.assertEqual(self.post(c,path,data).status_code,302)
        return c

    def post(self,client,path,data=None,follow=False,**kwargs):
        with client.session_transaction() as s:
            token=s["csrf"]
        return client.post(path,data={"csrf":token,**(data or {})},follow_redirects=follow,**kwargs)

    def case(self,number):
        cid=enrollment.create(self.db,number,"Active")
        accounts.provision(self.db,cid,"fixture-participant-only")
        return cid,self.login(case=cid)

    def make(self,cid,kind="orientation-v1",due=None):
        path=f"/case/{cid}/documents"
        data={"kind":kind,"due_on":due or self.today}
        self.assertEqual(self.post(self.admin,path+"/request",data).status_code,303)
        with ledger.transaction(self.db) as db:
            request_id=next(r["id"] for r in docs.list_requests(db,cid) if r["kind"]==kind and r["due_on"]==data["due_on"])
        return path, request_id

    def test_staff_review_participant_receipt_and_download(self):
        cid,p=self.case(22101)
        self.assertIn(b'/participant/documents',p.get('/participant').data)
        root,req=self.make(cid)
        self.assertEqual(self.make(cid),(root,req))
        participant="/participant/documents"
        self.assertNotIn(b"Friendly reminder:",p.get(participant).data)
        self.assertEqual(p.get(f"{participant}/{req}/file").status_code,404)
        self.assertEqual(self.post(self.admin,f"{root}/{req}/review",{"action":"approve"}).status_code,303)
        self.assertIn(b"Friendly reminder:",p.get(participant).data)
        first=self.post(p,f"{participant}/{req}/sample",follow=True)
        self.assertEqual(first.status_code,200)
        self.assertIn(b"Fictional sample received.",first.data)
        self.assertNotIn(b"Friendly reminder:",first.data)
        self.assertIn(b"Cancelled",self.admin.get(root).data)
        self.assertEqual(self.post(p,f"{participant}/{req}/sample").status_code,303)
        downloaded=p.get(f"{participant}/{req}/file")
        self.assertEqual(downloaded.data,docs.SAMPLES["orientation-v1"][1])
        self.assertEqual(downloaded.mimetype,"application/octet-stream")
        self.assertIn("attachment; filename=fictional-sample.txt",downloaded.headers["Content-Disposition"])
        self.assertEqual(downloaded.headers["Cache-Control"],"no-store")
        self.assertEqual(downloaded.headers["X-Content-Type-Options"],"nosniff")
        self.assertEqual(self.post(self.admin,f"{root}/{req}/review",{"action":"approve"}).status_code,409)
        with ledger.transaction(self.db) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='demo sample received' AND target=?",(cid,)).fetchone()[0],1)
            self.assertEqual([x[1] for x in db.execute("PRAGMA table_info(demo_document_receipts)")],["request_id","created"])

    def test_scope_revocation_and_queue_counts(self):
        a,pa=self.case(22102)
        b,pb=self.case(22103)
        ra,req=self.make(a,"checklist-v1")
        rb,other=self.make(b,"acknowledgment-v1")
        mgr=self.login("staffone")
        fin=self.login("finance")
        self.assertEqual(self.app.test_client().get("/reminders").status_code,401)
        self.assertEqual(fin.get("/reminders").status_code,403)
        self.assertEqual(pa.get("/reminders").status_code,403)
        self.assertIn(b"Needs review (0)",mgr.get("/reminders").data)
        self.assertEqual(mgr.get(ra).status_code,403)
        self.assertEqual(self.post(mgr,f"{ra}/{req}/sample").status_code,403)
        case_records.assign(self.db,a,*self.admin_actor,"staffone",True)
        self.assertEqual(mgr.get(ra).status_code,200)
        self.assertIn(b"Needs review (1)",mgr.get("/reminders").data)
        self.assertIn(b"Sample program checklist",mgr.get("/reminders").data)
        self.assertNotIn(b"Sample acknowledgment",mgr.get("/reminders").data)
        self.assertEqual(mgr.get(rb).status_code,403)
        self.assertEqual(self.post(mgr,f"{rb}/{other}/review",{"action":"approve"}).status_code,403)
        self.assertEqual(self.post(mgr,f"{ra}/{req}/review",{"action":"approve","from_queue":"review","queue_page":"1"}).status_code,303)
        self.assertEqual(self.post(pb,f"/participant/documents/{req}/sample").status_code,404)
        self.assertEqual(self.post(pa,f"/participant/documents/{req}/sample").status_code,303)
        self.assertEqual(mgr.get(f"{ra}/{req}/file").status_code,200)
        case_records.assign(self.db,a,*self.admin_actor,"staffone",False)
        self.assertNotIn(b"Sample program checklist",mgr.get("/reminders?stage=closed").data)
        self.assertEqual(mgr.get(f"{ra}/{req}/file").status_code,403)
        self.assertEqual(pb.get(f"/participant/documents/{req}/file").status_code,404)
        self.assertEqual(pa.get(f"/participant/documents/{req}/file").status_code,200)
        accounts.provision(self.db,a,"fixture-participant-new")
        self.assertEqual(pa.get(f"/participant/documents/{req}/file").status_code,403)

    def test_no_arbitrary_files_or_text_and_request_cap(self):
        cid,p=self.case(22104)
        root,req=self.make(cid)
        record=f"/participant/documents/{req}/sample"
        self.assertEqual(self.post(p,record,{"document":(BytesIO(b"fixture"),"sample.txt")},
                                   content_type="multipart/form-data").status_code,415)
        self.assertEqual(self.post(p,record,{"comment":"Unaccepted example text"}).status_code,400)
        self.assertEqual(self.post(p,record,{"comment":"x"*4500}).status_code,413)
        self.assertEqual(p.post(record,data={"csrf":"unrelated"}).status_code,403)
        self.assertEqual(self.post(self.admin,root+"/request",{"title":"Not a template",
            "kind":"orientation-v1","due_on":self.today}).status_code,400)
        self.assertEqual(self.post(self.admin,root+"/request",
            {"kind":"unlisted","due_on":self.today}).status_code,400)
        self.assertEqual(p.get(f"/participant/documents/{req}/file").status_code,404)
        for delta in range(1,25):
            docs.create(self.db,cid,"orientation-v1",(date.today()+timedelta(days=delta)).isoformat(),actor=self.admin_actor)
        with self.assertRaises(docs.Conflict):
            docs.create(self.db,cid,"checklist-v1",self.today,actor=self.admin_actor)
        self.assertEqual(self.make(cid),(root,req))

    def test_future_reminder_withdrawal_completion_and_pagination(self):
        c,p=self.case(22105)
        tomorrow=(date.today()+timedelta(days=1)).isoformat()
        path,req=self.make(c,"acknowledgment-v1",tomorrow)
        self.assertEqual(self.post(self.admin,f"{path}/{req}/review",{"action":"approve"}).status_code,303)
        self.assertNotIn(b"Friendly reminder:",p.get("/participant/documents").data)
        self.assertEqual(self.post(self.admin,f"{path}/{req}/review",{"action":"dismiss"}).status_code,303)
        self.assertNotIn(b"Friendly reminder:",p.get("/participant/documents").data)
        for requirement in enrollment.REQUIREMENTS:
            enrollment.mark(self.db,c,requirement)
        enrollment.update(self.db,c,"Completed")
        self.assertEqual(self.post(p,f"/participant/documents/{req}/sample").status_code,409)
        self.assertEqual(self.admin.get("/reminders?stage=wrong").status_code,400)
        self.assertEqual(self.admin.get("/reminders?page=-1").status_code,400)
        ids=[]
        cases=[enrollment.create(self.db,n,"Active") for n in (22251,22252)]
        for k in range(26):
            x=docs.create(self.db,cases[k%2],"checklist-v1",(date.today()+timedelta(days=k)).isoformat(),actor=self.admin_actor)
            ids.append(x)
        with ledger.transaction(self.db) as db:
            one,counts,page,total=docs.reminder_queue(db,"review",1,actor=self.admin_actor)
            two,_,_,_=docs.reminder_queue(db,"review",2,actor=self.admin_actor)
        self.assertEqual(page,1)
        self.assertGreaterEqual(total,2)
        self.assertGreaterEqual(counts["review"],26)
        self.assertFalse({r["id"] for r in one}&{r["id"] for r in two})
        self.assertEqual(len(ids),26)
