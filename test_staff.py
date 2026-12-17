import os,tempfile,unittest
import ledger,staff
class StaffTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.db=os.path.join(self.tmp.name,'test.db'); ledger.initialize(self.db); staff.initialize(self.db)
 def test_roles_and_revocation(self):
  staff.create(self.db,'admin','administrator-pass','admin')
  staff.create(self.db,'caseworker','caseworker-password','case_manager',actor='admin')
  staff.create(self.db,'finance','finance-password','finance_officer',actor='admin')
  self.assertEqual(staff.authenticate(self.db,'caseworker','caseworker-password')[0],'case_manager')
  self.assertIsNone(staff.authenticate(self.db,'caseworker','incorrect-password'))
  proof=staff.authenticate(self.db,'caseworker','caseworker-password')[1]
  self.assertEqual(staff.validate(self.db,'caseworker',proof),'case_manager')
  staff.disable(self.db,'caseworker','admin')
  self.assertIsNone(staff.validate(self.db,'caseworker',proof))
  self.assertIsNone(staff.authenticate(self.db,'caseworker','caseworker-password'))
 def test_last_admin(self):
  staff.create(self.db,'admin','administrator-pass','admin')
  staff.create(self.db,'finance','finance-password','finance_officer')
  with self.assertRaises(ValueError): staff.disable(self.db,'admin','finance')
  with self.assertRaises(ValueError): staff.disable(self.db,'finance','finance')
 def test_duplicate(self):
  staff.create(self.db,'admin','administrator-pass','admin')
  with self.assertRaises(Exception): staff.create(self.db,'admin','another-password','admin')

class LockoutTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.db=os.path.join(self.tmp.name,'lock.db'); ledger.initialize(self.db); staff.initialize(self.db); staff.create(self.db,'operator','operator-password','case_manager')
 def test_five_failures_lock_and_expiry(self):
  for i in range(4):
   staff.failure(self.db,'operator',now=1000+i)
  self.assertFalse(staff.locked(self.db,'operator',now=1004))
  staff.failure(self.db,'operator',now=1004)
  self.assertTrue(staff.locked(self.db,'operator',now=1005))
  self.assertFalse(staff.locked(self.db,'operator',now=1905))
 def test_clear(self):
  staff.failure(self.db,'operator')
  staff.clear_failures(self.db,'operator')
  with ledger.transaction(self.db) as c: self.assertEqual(c.execute('SELECT COUNT(*) FROM staff_login_limits').fetchone()[0],0)

class PasswordManagementTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
  self.db=os.path.join(self.tmp.name,'pw.db'); ledger.initialize(self.db); staff.initialize(self.db)
  staff.create(self.db,'admin','original-password','admin')
  staff.create(self.db,'worker','worker-password','case_manager')
 def test_reset_revokes_old_session(self):
  previous=staff.authenticate(self.db,'worker','worker-password')[1]
  staff.reset_password(self.db,'worker','replacement-password','admin')
  self.assertIsNone(staff.validate(self.db,'worker',previous))
  self.assertIsNone(staff.authenticate(self.db,'worker','worker-password'))
  self.assertEqual(staff.authenticate(self.db,'worker','replacement-password')[0],'case_manager')
 def test_self_service(self):
  previous=staff.authenticate(self.db,'worker','worker-password')[1]
  with self.assertRaises(PermissionError):
   staff.change_password(self.db,'worker','incorrect','another-password')
  self.assertEqual(staff.validate(self.db,'worker',previous),'case_manager')
  staff.change_password(self.db,'worker','worker-password','another-password')
  self.assertIsNone(staff.validate(self.db,'worker',previous))
  self.assertTrue(staff.authenticate(self.db,'worker','another-password'))
 def test_reject_short_password(self):
  with self.assertRaises(ValueError): staff.reset_password(self.db,'worker','short','admin')
  with self.assertRaises(ValueError): staff.change_password(self.db,'worker','worker-password','short')
