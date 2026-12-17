import unittest,tempfile,os
from ledger import *
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.p=os.path.join(self.tmp.name,'db'); initialize(self.p)
 def tearDown(self): self.tmp.cleanup()
 def test_duplicate(self):
  self.assertEqual(record(self.p,1,100,'a'),record(self.p,1,100,'a'))
  with transaction(self.p) as c: self.assertEqual(balance(c,1),149900)
 def test_invalid(self):
  for oid,amount in [(1,-1),(1,150001),(99,1),(1,0)]:
   with self.assertRaises(ValueError): record(self.p,oid,amount,'a')
 def test_reverse(self):
  i=record(self.p,1,100,'a'); record(self.p,1,-100,'b',i)
  with transaction(self.p) as c: self.assertEqual(balance(c,1),150000); self.assertEqual(c.execute('SELECT COUNT(*) FROM audit').fetchone()[0],2)
  with self.assertRaises(ValueError): record(self.p,1,-100,'c',i)
 def test_conflict(self):
  record(self.p,1,100,'a')
  with self.assertRaises(ValueError): record(self.p,1,101,'a')
 def test_schedule(self): self.assertEqual(schedule(105,50),{'count':3,'final':5})
 def test_restart(self):
  record(self.p,2,100,'a'); initialize(self.p)
  with transaction(self.p) as c: self.assertEqual(balance(c,2),74900); self.assertEqual(balance(c,1),150000)
if __name__=='__main__': unittest.main()
