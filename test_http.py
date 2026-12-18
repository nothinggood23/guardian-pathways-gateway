import os,re,tempfile,unittest
from unittest.mock import patch
from werkzeug.security import generate_password_hash

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ.update(SECRET_KEY='test-only-secret', ADMIN_PASSWORD_HASH=generate_password_hash('demo-test-password'), DATABASE=cls.tmp.name+'/test.db', HTTPS='0')
        from app import app
        cls.app=app
        import staff
        staff.create(os.environ['DATABASE'],'admin','demo-test-password','admin')
        app.config['TESTING']=True
    def test_role_boundaries(self):
        import staff
        staff.create(os.environ['DATABASE'],'caseworker','caseworker-password','case_manager')
        staff.create(os.environ['DATABASE'],'financeuser','finance-user-password','finance_officer')
        for username,password,allowed,denied in [
            ('caseworker','caseworker-password','/case/1','/finance'),
            ('financeuser','finance-user-password','/finance','/case/1')
        ]:
            c=self.app.test_client()
            csrf=self.csrf(c,'/login')
            self.assertEqual(c.post('/login',data={'csrf':csrf,'username':username,'password':password}).status_code,302)
            self.assertEqual(c.get(allowed).status_code,200)
            if username=='caseworker':
                self.assertNotIn(b'Financial operations',c.get('/').data)
                self.assertNotIn(b'Obligations',c.get('/').data)
            else:
                self.assertEqual(c.get('/').status_code,302)
                self.assertIn(b'action=/simulate',c.get('/finance').data)
                self.assertIn(b'Add a test payment',c.get('/finance').data)
                with c.session_transaction() as sess: finance_csrf=sess['csrf']
                for route in ('/enroll/review','/enroll','/directory/view'):
                    self.assertEqual(c.post(route,data={'csrf':finance_csrf,'number':'700123','status':'Active'}).status_code,403)
            self.assertEqual(c.get(denied).status_code,403)
            self.assertEqual(c.get('/staff').status_code,403)
        admin=self.app.test_client(); csrf=self.csrf(admin,'/login')
        self.assertEqual(admin.post('/login',data={'csrf':csrf,'username':'admin','password':'demo-test-password'}).status_code,302)
        self.assertEqual(admin.get('/staff').status_code,200)
        with admin.session_transaction() as sess: csrf=sess['csrf']
        self.assertEqual(admin.post('/staff/disable',data={'csrf':csrf,'username':'caseworker'}).status_code,302)
        worker=self.app.test_client(); csrf=self.csrf(worker,'/login')
        self.assertEqual(worker.post('/login',data={'csrf':csrf,'username':'caseworker','password':'caseworker-password'}).status_code,403)
    def test_staff_login_lockout(self):
        import staff
        staff.create(os.environ['DATABASE'],'lockeduser','lockeduser-password','case_manager')
        client=self.app.test_client()
        token=self.csrf(client,'/login')
        for _ in range(5):
            self.assertEqual(client.post('/login',data={'csrf':token,'username':'lockeduser','password':'wrong-password'}).status_code,403)
        self.assertEqual(client.post('/login',data={'csrf':token,'username':'lockeduser','password':'lockeduser-password'}).status_code,403)
    def test_password_change_and_admin_reset(self):
        import staff
        staff.create(os.environ['DATABASE'],'passworduser','passworduser-old','case_manager')
        client=self.app.test_client()
        csrf=self.csrf(client,'/login')
        self.assertEqual(client.post('/login',data={'csrf':csrf,'username':'passworduser','password':'passworduser-old'}).status_code,302)
        self.assertEqual(client.get('/staff/password').status_code,200)
        with client.session_transaction() as sess: csrf=sess['csrf']
        self.assertEqual(client.post('/staff/password',data={'csrf':csrf,'old_password':'passworduser-old','new_password':'passworduser-new'}).status_code,302)
        self.assertEqual(client.get('/').status_code,401)
        csrf=self.csrf(client,'/login')
        self.assertEqual(client.post('/login',data={'csrf':csrf,'username':'passworduser','password':'passworduser-new'}).status_code,302)
        admin=self.app.test_client(); csrf=self.csrf(admin,'/login')
        self.assertEqual(admin.post('/login',data={'csrf':csrf,'username':'admin','password':'demo-test-password'}).status_code,302)
        with admin.session_transaction() as sess: csrf=sess['csrf']
        self.assertEqual(admin.post('/staff/reset',data={'csrf':csrf,'username':'passworduser','password':'passworduser-reset'}).status_code,302)
        self.assertEqual(client.get('/').status_code,401)
        csrf=self.csrf(client,'/login')
        self.assertEqual(client.post('/login',data={'csrf':csrf,'username':'passworduser','password':'passworduser-new'}).status_code,403)
        self.assertEqual(client.post('/login',data={'csrf':csrf,'username':'passworduser','password':'passworduser-reset'}).status_code,302)
    def test_staff_mfa_challenge(self):
        import staff,totp
        staff.create(os.environ['DATABASE'],'mfauser','mfauser-password','case_manager')
        c=self.app.test_client()
        csrf=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':csrf,'username':'mfauser','password':'mfauser-password'}).status_code,302)
        self.assertEqual(c.get('/staff/mfa').status_code,200)
        with c.session_transaction() as sess:
            nonce=sess['mfa_enrollment']
            csrf=sess['csrf']
        secret=staff.pending_mfa_enrollment(os.environ['DATABASE'],'mfauser',nonce)
        self.assertEqual(len(secret),32)
        self.assertNotEqual(secret,nonce)
        self.assertEqual(c.post('/staff/mfa',data={'csrf':csrf,'code':totp.code(secret)}).status_code,302)
        self.assertEqual(c.get('/').status_code,401)
        csrf=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':csrf,'username':'mfauser','password':'mfauser-password'}).status_code,302)
        self.assertEqual(c.get('/').status_code,401)
        self.assertEqual(c.get('/login/mfa').status_code,200)
        with c.session_transaction() as sess: csrf=sess['csrf']
        self.assertEqual(c.post('/login/mfa',data={'csrf':csrf,'code':totp.code(secret)}).status_code,302)
        self.assertEqual(c.get('/').status_code,200)
        second=self.app.test_client()
        second_csrf=self.csrf(second,'/login')
        self.assertEqual(second.post('/login',data={'csrf':second_csrf,'username':'mfauser','password':'mfauser-password'}).status_code,302)
        with second.session_transaction() as pending: second_csrf=pending['csrf']
        self.assertEqual(second.post('/login/mfa',data={'csrf':second_csrf,'code':totp.code(secret)}).status_code,403)
        self.assertEqual(second.get('/').status_code,401)
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def csrf(self,c,path):
        self.assertEqual(c.get(path).status_code,200)
        with c.session_transaction() as s: return s['csrf']
    def test_health_and_security_headers(self):
        c=self.app.test_client()
        r=c.get('/health')
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json['status'],'ok')
        self.assertEqual(r.headers['Referrer-Policy'],'no-referrer')
        self.assertEqual(r.headers['X-Frame-Options'],'DENY')
        self.assertEqual(r.headers['Cache-Control'],'no-store')
    def test_unauthorized_writes_and_csrf(self):
        import staff
        c=self.app.test_client()
        for path,data in [
            ('/simulate',{'obligation':'1','cents':'100','token':'unauthorized'}),
            ('/reverse',{'entry':'1','token':'unauthorized'}),
            ('/enroll',{'number':'999','status':'Pending'}),
            ('/enroll/review',{'number':'999','status':'Pending'}),
            ('/directory/view',{'operation':'save','status':'Active','sort':'name'}),
            ('/staff/disable',{'username':'admin'}),
        ]:
            self.assertEqual(c.post(path,data=data).status_code,403)
        csrf=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':csrf,'username':'admin','password':'demo-test-password'}).status_code,302)
        self.assertEqual(c.post('/enroll',data={'number':'999','status':'Pending'}).status_code,403)
        self.assertEqual(c.post('/staff/disable',data={'username':'admin'}).status_code,403)
        with c.session_transaction() as sess: token=sess['csrf']
        self.assertEqual(c.post('/enroll',data={'csrf':token,'number':'998','status':'Pending'}).status_code,400)
        review=c.post('/enroll/review',data={'csrf':token,'number':'998','status':'Pending'})
        self.assertEqual(review.status_code,200)
        ticket=re.search(rb'name=review value="([^"]+)"',review.data)[1].decode()
        self.assertEqual(c.post('/enroll',data={'csrf':token,'operation':'confirm','review':ticket}).status_code,302)
    def test_enrollment_errors_are_recoverable_and_safe(self):
        import ledger,staff
        staff.create(os.environ['DATABASE'],'enrollmentworker','enrollment-worker-password','case_manager')
        c=self.app.test_client()
        csrf=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':csrf,'username':'enrollmentworker','password':'enrollment-worker-password'}).status_code,302)
        with c.session_transaction() as sess: csrf=sess['csrf']
        path=os.environ['DATABASE']
        def post(number,status):
            return c.post('/enroll/review',data={'csrf':csrf,'number':number,'status':status})
        def commit(review,operation='confirm',client=c,token=csrf):
            return client.post('/enroll',data={'csrf':token,'operation':operation,'review':review})
        def counts():
            with ledger.transaction(path) as db:
                return [db.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]
                        for table in ('cases','requirements','case_history','audit')]
        before=counts()
        bad=post('<script>never echoed</script>','Active')
        self.assertEqual(bad.status_code,400)
        self.assertIn(b'Enter a whole test case number',bad.data)
        self.assertNotIn(b'never echoed',bad.data)
        self.assertIn(b'aria-invalid="true" autofocus',bad.data)
        bad_status=post('773313','Completed')
        self.assertEqual(bad_status.status_code,400)
        self.assertIn(b'Choose Pending or Active',bad_status.data)
        self.assertEqual(counts(),before)
        preview=post('773313','Active')
        self.assertEqual(preview.status_code,200)
        self.assertIn(b'No record has been created yet.',preview.data)
        self.assertIn(b'DEMO-773313',preview.data)
        ticket=re.search(rb'name=review value="([^"]+)"',preview.data)[1].decode()
        changed=commit(ticket[:-1]+('.' if ticket[-1]!='.' else '!'))
        self.assertEqual(changed.status_code,400)
        edit=commit(ticket,'edit')
        self.assertEqual(edit.status_code,200)
        self.assertIn(b'value="773313"',edit.data)
        self.assertIn(b'<option selected>Active</option>',edit.data)
        second=self.app.test_client()
        csrf2=self.csrf(second,'/login')
        self.assertEqual(second.post('/login',data={'csrf':csrf2,'username':'enrollmentworker','password':'enrollment-worker-password'}).status_code,302)
        with second.session_transaction() as sess: csrf2=sess['csrf']
        other=commit(ticket,client=second,token=csrf2)
        self.assertEqual(other.status_code,400)
        self.assertNotIn(b'773313',other.data)
        with patch('app.ENROLL_REVIEW_TTL',-1):
            expired=commit(ticket)
            self.assertEqual(expired.status_code,409)
            self.assertIn(b'The review expired',expired.data)
            self.assertIn(b'value="773313"',expired.data)
        self.assertEqual(counts(),before)
        saved=commit(ticket)
        self.assertEqual(saved.status_code,302)
        self.assertEqual(saved.headers['Location'],'/#participants-panel')
        after=counts()
        self.assertEqual(after,[before[0]+1,before[1]+3,before[2]+1,before[3]+1])
        self.assertEqual(commit(ticket).status_code,409)
        duplicate=post('773313','Active')
        self.assertEqual(duplicate.status_code,409)
        self.assertIn(b'That fictional case number already exists',duplicate.data)
        self.assertIn(b'value="773313"',duplicate.data)
        self.assertIn(b'<option selected>Active</option>',duplicate.data)
        self.assertEqual(duplicate.headers['Cache-Control'],'no-store')
        self.assertEqual(counts(),after)

    def test_profile_label_requires_csrf_and_live_assignment(self):
        import staff
        staff.create(os.environ['DATABASE'],'labelworker','label-worker-password','case_manager')
        def login(username,password):
            c=self.app.test_client()
            csrf=self.csrf(c,'/login')
            self.assertEqual(c.post('/login',data={'csrf':csrf,'username':username,'password':password}).status_code,302)
            with c.session_transaction() as sess: return c,sess['csrf']
        worker,wtoken=login('labelworker','label-worker-password')
        admin,atoken=login('admin','demo-test-password')
        assignment='/case/1/assignment'
        label='/case/1/label'
        data={'manager':'labelworker','operation':'grant'}
        self.assertEqual(worker.post(assignment,data=dict(data,csrf=wtoken)).status_code,403)
        self.assertEqual(admin.post(assignment,data=data).status_code,403)
        self.assertEqual(worker.post(label,data={'csrf':wtoken,'version':'0','label':'Not assigned'}).status_code,403)
        self.assertEqual(admin.post(assignment,data=dict(data,csrf=atoken)).status_code,302)
        self.assertEqual(worker.post(label,data={'csrf':wtoken,'version':'0','label':'Assigned fiction'}).status_code,302)
        self.assertEqual(admin.post(assignment,data=dict(data,csrf=atoken,operation='remove')).status_code,302)
        self.assertEqual(worker.post(label,data={'csrf':wtoken,'version':'1','label':'No longer assigned'}).status_code,403)
        self.assertIn(b'Current label: Assigned fiction',admin.get('/case/1').data)

    def test_case_status_requires_fresh_state_and_all_requirements(self):
        import enrollment,ledger
        path=os.environ['DATABASE']
        cid=enrollment.create(path,772814,'Pending')
        c=self.app.test_client()
        token=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':token,'username':'admin','password':'demo-test-password'}).status_code,302)
        with c.session_transaction() as sess: token=sess['csrf']
        route=f'/case/{cid}'
        def change(expected,next_status):
            return c.post(route,data={'csrf':token,'expected':expected,'status':next_status})
        self.assertEqual(change('Pending','Completed').status_code,400)
        self.assertEqual(change('Pending','Active').status_code,302)
        old=change('Pending','Active')
        self.assertEqual(old.status_code,409)
        self.assertIn(b'Another session changed this case status',old.data)
        self.assertIn(b'<option selected>Active</option>',old.data)
        self.assertEqual(change('Active','Completed').status_code,400)
        for requirement in enrollment.REQUIREMENTS:
            self.assertEqual(c.post(route,data={'csrf':token,'kind':requirement}).status_code,302)
        self.assertEqual(change('Active','Completed').status_code,302)
        self.assertEqual(change('Completed','Pending').status_code,400)
        with ledger.transaction(path) as db:
            self.assertEqual([r[0] for r in db.execute('SELECT status FROM case_history WHERE case_id=? ORDER BY id',(cid,))],
                             ['Pending','Active','Completed'])
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit WHERE action='demo status change' AND target=?",(cid,)).fetchone()[0],2)

    def test_status_requirements_and_credentials_obey_current_assignment(self):
        import accounts,enrollment,ledger,staff
        path=os.environ["DATABASE"]
        cid=enrollment.create(path,772815,"Pending")
        staff.create(path,"scoped_worker","scoped-worker-password","case_manager")
        worker=self.app.test_client()
        admin=self.app.test_client()
        for client,user,password in ((worker,"scoped_worker","scoped-worker-password"),
                                     (admin,"admin","demo-test-password")):
            token=self.csrf(client,"/login")
            self.assertEqual(client.post("/login",data={"csrf":token,"username":user,
                "password":password}).status_code,302)
        with worker.session_transaction() as s: wtoken=s["csrf"]
        with admin.session_transaction() as s: atoken=s["csrf"]
        case=f"/case/{cid}"

        def assign(operation):
            self.assertEqual(admin.post(case+"/assignment",data={"csrf":atoken,
                "operation":operation,"manager":"scoped_worker"}).status_code,302)

        def check_edits(expected_status, milestone_status, password_status, expected="Pending"):
            self.assertEqual(worker.post(case,data={"csrf":wtoken,"expected":expected,
                "status":"Active"}).status_code,expected_status)
            self.assertEqual(worker.post(case,data={"csrf":wtoken,"kind":"Orientation"}).status_code,milestone_status)
            self.assertEqual(worker.post(case+"/credentials",data={"csrf":wtoken,
                "password":"fixture-scoped-password"}).status_code,password_status)

        result=worker.get(case)
        self.assertEqual(result.status_code,200)
        self.assertNotIn(b'id="profile-case-status"',result.data)
        self.assertNotIn(b'New demo portal password',result.data)
        check_edits(403,403,403)
        self.assertIsNone(accounts.authenticate(path,cid,"fixture-scoped-password"))
        assign("grant")
        self.assertIn(b'id="profile-case-status"',worker.get(case).data)
        check_edits(302,302,302)
        proof=accounts.authenticate(path,cid,"fixture-scoped-password")
        self.assertIsNotNone(proof)
        assign("remove")
        check_edits(403,403,403,expected="Active")
        self.assertEqual(accounts.authenticate(path,cid,"fixture-scoped-password"),proof)
        with ledger.transaction(path) as db:
            for action in ("demo status change","demo requirement completed","demo credential reset"):
                self.assertEqual(db.execute("SELECT count(*) FROM audit WHERE target=? AND action=?",
                                            (cid,action)).fetchone()[0],1,action)

    def test_staff(self):
        c=self.app.test_client()
        self.assertEqual(c.get('/').status_code,401)
        self.assertEqual(c.post('/login',data={'username':'admin','password':'demo-test-password'}).status_code,403)
        token=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':token,'username':'admin','password':'wrong'}).status_code,403)
        self.assertEqual(c.post('/login',data={'csrf':token,'username':'admin','password':'demo-test-password'}).status_code,302)
        for path in ('/','/finance','/case/1'):
            self.assertEqual(c.get(path).status_code,200)
        with c.session_transaction() as s: token=s['csrf']
        self.assertEqual(c.post('/case/1/credentials',data={'csrf':token,'password':'participant-test-password'}).status_code,302)
        p=self.app.test_client(); pt=self.csrf(p,'/participant/login')
        self.assertEqual(p.post('/participant/login',data={'csrf':pt,'case':1,'password':'participant-test-password'}).status_code,302)
        self.assertEqual(p.get('/participant').status_code,200)
        for path in ('/','/finance','/case/1'):
            self.assertEqual(p.get(path).status_code,403)
        self.assertEqual(c.post('/case/1/credentials',data={'csrf':token,'password':'replacement-test-password'}).status_code,302)
        self.assertEqual(p.get('/participant').status_code,403)
