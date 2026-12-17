import unittest,tempfile,os
import ledger,finance
class FinanceTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.db=os.path.join(self.tmp.name,'demo.db'); ledger.initialize(self.db)
 def tearDown(self): self.tmp.cleanup()
 def test_separation(self):
  ledger.record(self.db,1,100,'a'); ledger.record(self.db,2,200,'b'); r=finance.report(self.db)
  self.assertEqual(r['totals']['service']['net'],100); self.assertEqual(r['totals']['restricted']['net'],200)
 def test_reversal(self):
  i=ledger.record(self.db,1,100,'a'); ledger.record(self.db,1,-100,'b',i); r=finance.report(self.db); self.assertEqual(r['totals']['service']['net'],0); self.assertEqual(r['issues'],[])
 def test_filters(self):
  self.assertEqual(len(finance.report(self.db,1,'restricted')['rows']),1)
  with self.assertRaises(ValueError): finance.report(self.db,999)
  with self.assertRaises(ValueError): finance.report(self.db,category='bad')
 def test_projection(self):
  ledger.record(self.db,1,100,'a'); self.assertEqual(finance.projection(self.db,1,100000),dict(remaining=149900,count=2,final=49900))
 def test_corruption(self):
  with ledger.transaction(self.db) as c: c.execute("INSERT INTO entries(obligation,cents,token) VALUES(1,-1,'bad')")
  self.assertEqual(len(finance.report(self.db)['issues']),2)
