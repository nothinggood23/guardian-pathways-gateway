from datetime import date, timedelta
import importlib.util
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from werkzeug.security import generate_password_hash

import accounts
import document_workspace as docs
import enrollment
import ledger
import staff


class ParticipantWorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.db = cls.tmp.name + '/workspace.db'
        with patch.dict('os.environ', dict(SECRET_KEY='workspace-test-secret',
                ADMIN_PASSWORD_HASH=generate_password_hash('fixture-admin-password'),
                DATABASE=cls.db, HTTPS='0')):
            spec = importlib.util.spec_from_file_location('workspace_app_test', Path(__file__).with_name('app.py'))
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        cls.app = module.app
        cls.app.config['TESTING'] = True
        staff.create(cls.db, 'admin', 'fixture-admin-password', 'admin')
        staff.create(cls.db, 'caseworker', 'fixture-worker-password', 'case_manager')
        staff.create(cls.db, 'finance', 'fixture-finance-password', 'finance_officer')

    def setUp(self):
        self.admin = self.login('admin', 'fixture-admin-password')
        self.today = date.today().isoformat()

    def login(self, name, password, case=None):
        c = self.app.test_client()
        path = '/login' if case is None else '/participant/login'
        self.assertEqual(c.get(path).status_code, 200)
        data = {'username': name} if case is None else {'case': case}
        self.assertEqual(self.post(c, path, dict(data, password=password)).status_code, 302)
        return c

    def post(self, client, path, data=None, follow=False):
        with client.session_transaction() as s:
            token = s['csrf']
        return client.post(path, data=dict(data or {}, csrf=token), follow_redirects=follow)

    def case(self, number):
        i = enrollment.create(self.db, number, 'Active')
        accounts.provision(self.db, i, 'fixture-participant-password')
        return i, self.login(None, 'fixture-participant-password', case=i)

    def request(self, case, title, due=None, kind='Program form'):
        root = f'/case/{case}/documents'
        r = self.post(self.admin, root + '/request',
                      {'title': title, 'kind': kind, 'due_on': due or self.today})
        self.assertEqual(r.status_code, 303)
        with ledger.transaction(self.db) as c:
            key = next(r['id'] for r in docs.list_requests(c, case) if r['title'] == title)
        return root, key

    def file(self, path, client, name='sample.txt', payload=b'Fictional sample only\n', follow=False):
        return self.post(client, path, {'document': (BytesIO(payload), name)}, follow)

    def test_review_upload_download_and_cancel_in_portal(self):
        case, p = self.case(21001)
        p0 = p.get('/participant').data
        self.assertIn(b'/participant/documents', p0)
        self.assertIn(b'Documents and reminders', self.admin.get(f'/case/{case}').data)
        root, req = self.request(case, 'Sample orientation')
        self.assertIn(b'Needs review', self.admin.get(root).data)
        self.assertNotIn(b'Friendly reminder:', p.get('/participant/documents').data)
        self.assertEqual(self.post(self.admin, f'{root}/{req}/review', {'action':'approve'}).status_code, 303)
        self.assertIn(b'Friendly reminder:', p.get('/participant/documents').data)
        r = self.file(f'/participant/documents/{req}/upload', p, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn(b'Fictional document received.', r.data)
        self.assertNotIn(b'Friendly reminder:', r.data)
        self.assertIn(b'Cancelled', self.admin.get(root).data)
        self.assertEqual(self.post(self.admin, f'{root}/{req}/review', {'action':'approve'}).status_code, 409)
        download = p.get(f'/participant/documents/{req}/file')
        self.assertEqual(download.data, b'Fictional sample only\n')
        self.assertIn('attachment', download.headers['Content-Disposition'])
        self.assertEqual(download.mimetype, 'application/octet-stream')
        self.assertEqual(download.headers['Cache-Control'], 'no-store')
        self.assertEqual(download.headers['X-Content-Type-Options'], 'nosniff')
        self.assertEqual(self.file(f'/participant/documents/{req}/upload', p).status_code, 303)
        self.assertEqual(self.file(f'/participant/documents/{req}/upload', p, payload=b'new data').status_code, 409)

    def test_cross_participant_finance_expired_session_and_csrf(self):
        a, pa = self.case(21002)
        b, pb = self.case(21003)
        root, req = self.request(a, 'Case A fixture')
        self.assertEqual(self.file(f'{root}/{req}/upload', self.admin).status_code, 303)
        finance = self.login('finance', 'fixture-finance-password')
        worker = self.login('caseworker', 'fixture-worker-password')
        self.assertEqual(finance.get(root).status_code, 403)
        self.assertEqual(finance.get(f'{root}/{req}/file').status_code, 403)
        self.assertEqual(self.file(f'{root}/{req}/upload',finance).status_code, 403)
        self.assertEqual(worker.get(root).status_code, 200)
        self.assertEqual(pb.get(f'/participant/documents/{req}/file').status_code, 404)
        self.assertEqual(self.file(f'/participant/documents/{req}/upload', pb).status_code, 404)
        self.assertNotIn(b'Case A fixture', pb.get('/participant/documents').data)
        self.assertEqual(pa.get(root).status_code, 403)
        self.assertEqual(self.admin.get(f'/case/{b}/documents/{req}/file').status_code, 404)
        self.assertEqual(pa.post(f'/participant/documents/{req}/upload',
                                data={'document':(BytesIO(b'x'),'x.txt')}).status_code, 403)
        accounts.provision(self.db, a, 'fixture-reset-password')
        self.assertEqual(pa.get(f'/participant/documents/{req}/file').status_code, 403)

    def test_future_reminder_withdrawal_and_upload_limits(self):
        case, p = self.case(21004)
        due = (date.today()+timedelta(days=2)).isoformat()
        root, req = self.request(case, 'Fictional invoice Q1', due=due, kind='Test invoice')
        self.assertIn(b'Nothing to pay.', p.get('/participant/documents').data)
        self.assertEqual(self.post(self.admin, f'{root}/{req}/review', {'action':'approve'}).status_code, 303)
        self.assertNotIn(b'Friendly reminder:', p.get('/participant/documents').data)
        self.assertEqual(self.post(self.admin, f'{root}/{req}/review', {'action':'dismiss'}).status_code, 303)
        self.assertIn(b'Dismissed', self.admin.get(root).data)
        self.assertEqual(self.file(f'{root}/{req}/upload', self.admin, 'fake.pdf', b'invalid').status_code, 400)
        self.assertEqual(self.file(f'{root}/{req}/upload', self.admin, payload=b'Z'*(580*1024)).status_code, 413)
        self.assertEqual(self.admin.get(f'{root}/{req}/file').status_code, 404)
        self.assertIn(b'Waiting for file', p.get('/participant/documents').data)

    def test_fictional_pdf_round_trip_and_safe_filename(self):
        case, p = self.case(21006)
        root, req = self.request(case, 'Fake invoice', kind='Test invoice')
        pdf = b'%PDF-1.7\n% synthetic PDF file signature fixture\n%%EOF\n'
        self.assertEqual(self.file(f'{root}/{req}/upload', self.admin, '../../fixture.pdf', pdf).status_code, 303)
        d = p.get(f'/participant/documents/{req}/file')
        self.assertEqual(d.data, pdf)
        self.assertIn(f'fictional-document-{req}.pdf', d.headers['Content-Disposition'])
        self.assertNotIn('fixture.pdf', d.headers['Content-Disposition'])

    def test_staff_queue_state_changes_and_authorization(self):
        a, participant = self.case(22001)
        b, _ = self.case(22002)
        root, req_a = self.request(a, "Queue orientation fixture")
        _, req_b = self.request(b, "Queue supporting fixture")
        c = self.login("caseworker", "fixture-worker-password")
        r = c.get("/reminders")
        self.assertIn(b"Queue orientation fixture", r.data)
        self.assertIn(b"Queue supporting fixture", r.data)
        self.assertEqual(self.app.test_client().get("/reminders").status_code, 401)
        self.assertEqual(participant.get("/reminders").status_code, 403)
        finance = self.login("finance", "fixture-finance-password")
        self.assertEqual(finance.get("/reminders").status_code, 403)
        review = f"{root}/{req_a}/review"
        self.assertEqual(c.post(review,data={"action":"approve","from_queue":"review"}).status_code,403)
        self.assertEqual(self.post(finance,review,{"action":"approve","from_queue":"review"}).status_code,403)
        self.assertEqual(c.get("/reminders?stage=abc").status_code,400)
        self.assertEqual(c.get("/reminders?page=-1").status_code,400)
        self.assertEqual(self.post(c, review, {"action":"approve","from_queue":"review","queue_page":"x"}).status_code,400)
        r = self.post(c, review, {"action":"approve","from_queue":"review","queue_page":"1"})
        self.assertEqual(r.status_code,303)
        self.assertTrue(r.headers["Location"].startswith("/reminders?stage=review"))
        r = c.get("/reminders?stage=approved")
        self.assertIn(b"Queue orientation fixture", r.data)
        self.assertNotIn(b"Queue supporting fixture", r.data)
        self.assertEqual(self.file(f"/participant/documents/{req_a}/upload",participant).status_code,303)
        r=c.get("/reminders?stage=closed")
        self.assertIn(b"Cancelled",r.data)
        self.assertIn(b"Queue orientation fixture",r.data)
        self.assertNotIn(b"Queue orientation fixture",c.get("/reminders?stage=approved").data)
        with ledger.transaction(self.db) as conn:
            conn.execute("UPDATE cases SET status='Completed' WHERE id=?",(b,))
        self.assertNotIn(b"Queue supporting fixture",c.get("/reminders").data)
        self.assertIn(b"Participant completed",c.get("/reminders?stage=closed").data)
        self.assertEqual(self.post(c,f"/case/{b}/documents/{req_b}/review",{"action":"approve"}).status_code,409)

    def test_staff_queue_paginates_without_duplicate_rows(self):
        path=self.tmp.name+"/queue-pages.db"
        ledger.initialize(path)
        enrollment.initialize(path)
        docs.initialize(path)
        a=enrollment.create(path,22003,"Active")
        b=enrollment.create(path,22004,"Active")
        for k in range(26):
            docs.create(path, a if k<24 else b, "Program form",f"Page fixture {k}",self.today)
        with ledger.transaction(path) as c:
            p1, counts, x, pages = docs.reminder_queue(c, "review", 1)
            p2, _, y, _ = docs.reminder_queue(c, "review", 2)
        self.assertEqual((len(p1),len(p2)),(25,1))
        self.assertEqual((x,y),(1,2))
        self.assertEqual(counts["review"],26)
        self.assertEqual(pages,2)
        self.assertFalse({r["id"] for r in p1}&{r["id"] for r in p2})

    def test_additive_schema_preserves_original_records(self):
        path = self.tmp.name + '/pre-workspace.db'
        ledger.initialize(path)
        enrollment.initialize(path)
        accounts.initialize(path)
        i = enrollment.create(path, 21005, 'Active')
        accounts.provision(path, i, 'fixture-participant-password')
        ledger.record(path, 1, 2550, 'fictional-baseline')
        with ledger.transaction(path) as c:
            before = '\n'.join(c.iterdump())
        docs.initialize(path)
        docs.initialize(path)
        with ledger.transaction(path) as c:
            after = '\n'.join(line for line in c.iterdump() if 'demo_document_' not in line)
            self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(), [])
        self.assertEqual(after, before)
