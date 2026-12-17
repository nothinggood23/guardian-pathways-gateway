import unittest,tempfile,os
import ledger,enrollment,accounts
class Accounts(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.db=os.path.join(self.tmp.name,'test.db'); ledger.initialize(self.db); enrollment.initialize(self.db); accounts.initialize(self.db); self.other=enrollment.create(self.db,42,'Active'); accounts.provision(self.db,1,'fictional-pass-1'); accounts.provision(self.db,self.other,'fictional-pass-2')
 def tearDown(self): self.tmp.cleanup()
 def test_login(self):
  self.assertTrue(accounts.authenticate(self.db,1,'fictional-pass-1')); self.assertIsNone(accounts.authenticate(self.db,1,'fictional-pass-2'))
 def test_isolation(self):
  proof=accounts.authenticate(self.db,self.other,'fictional-pass-2'); self.assertEqual(accounts.snapshot(self.db,self.other,proof)['obs'],[])
  with self.assertRaises(PermissionError): accounts.snapshot(self.db,1,proof)
 def test_reset(self):
  proof=accounts.authenticate(self.db,1,'fictional-pass-1'); accounts.provision(self.db,1,'replacement-pass')
  with self.assertRaises(PermissionError): accounts.snapshot(self.db,1,proof)
 def test_statement(self):
  ledger.record(self.db,1,500,'test'); proof=accounts.authenticate(self.db,1,'fictional-pass-1'); data=accounts.snapshot(self.db,1,proof); self.assertEqual(data['obs'][0]['balance'],149500); self.assertEqual(data['entries'][0]['cents'],500)
 def test_invalid(self):
  with self.assertRaises(ValueError): accounts.provision(self.db,1,'short')
  with self.assertRaises(ValueError): accounts.provision(self.db,999,'fictional-pass-3')
