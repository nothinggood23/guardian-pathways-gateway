import unittest,tempfile,os
import ledger,enrollment
class EnrollmentTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.db=os.path.join(self.tmp.name,'test.db'); ledger.initialize(self.db); enrollment.initialize(self.db)
 def test_duplicate(self):
  enrollment.create(self.db,42,'Pending')
  with self.assertRaises(ValueError): enrollment.create(self.db,42,'Active')
 def test_transition(self):
  i=enrollment.create(self.db,42,'Pending')
  with self.assertRaises(ValueError): enrollment.update(self.db,i,'Completed')
  enrollment.update(self.db,i,'Active')
  with self.assertRaises(ValueError): enrollment.update(self.db,i,'Completed')
  for k in enrollment.REQUIREMENTS: enrollment.mark(self.db,i,k)
  enrollment.update(self.db,i,'Completed')
  with ledger.transaction(self.db) as c: self.assertEqual(c.execute('SELECT status FROM cases WHERE id=?',(i,)).fetchone()[0],'Completed')
 def test_invalid(self):
  for n,s in [(0,'Pending'),(1,'Completed'),(2,'Other')]:
   with self.assertRaises(ValueError): enrollment.create(self.db,n,s)
 def test_persistence(self):
  i=enrollment.create(self.db,42,'Active'); enrollment.mark(self.db,i,'Orientation'); enrollment.initialize(self.db)
  with ledger.transaction(self.db) as c: self.assertEqual(c.execute('SELECT done FROM requirements WHERE case_id=? AND kind=?',(i,'Orientation')).fetchone()[0],1)
