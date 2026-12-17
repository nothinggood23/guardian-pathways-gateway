import os,tempfile,unittest
from werkzeug.security import generate_password_hash

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        os.environ.update(SECRET_KEY='test-only-secret', ADMIN_PASSWORD_HASH=generate_password_hash('demo-test-password'), DATABASE=cls.tmp.name+'/test.db', HTTPS='0')
        from app import app
        cls.app=app
        app.config['TESTING']=True
    @classmethod
    def tearDownClass(cls): cls.tmp.cleanup()
    def csrf(self,c,path):
        self.assertEqual(c.get(path).status_code,200)
        with c.session_transaction() as s: return s['csrf']
    def test_staff(self):
        c=self.app.test_client()
        self.assertEqual(c.get('/').status_code,401)
        self.assertEqual(c.post('/login',data={'username':'admin','password':'demo-test-password'}).status_code,403)
        token=self.csrf(c,'/login')
        self.assertEqual(c.post('/login',data={'csrf':token,'username':'admin','password':'wrong'}).status_code,403)
        self.assertEqual(c.post('/login',data={'csrf':token,'password':'demo-test-password'}).status_code,302)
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
