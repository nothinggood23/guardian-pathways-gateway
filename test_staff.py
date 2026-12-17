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
