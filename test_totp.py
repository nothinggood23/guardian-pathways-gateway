import unittest,tempfile,os
import ledger,staff,totp
class TOTPTests(unittest.TestCase):
 def test_rfc6238_vector(self):
  # RFC 6238 SHA1 vector truncated to six digits.
  secret='GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ'
  self.assertEqual(totp.code(secret,59),'287082')
  self.assertTrue(totp.verify(secret,'287082',at=59))
  self.assertFalse(totp.verify(secret,'not-code',at=59))
 def test_staff_mfa(self):
  tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
  db=os.path.join(tmp.name,'test.db'); ledger.initialize(db); staff.initialize(db)
  staff.create(db,'operator','operator-password','case_manager')
  secret=totp.generate_secret()
  with self.assertRaises(ValueError): staff.enable_mfa(db,'operator',secret,'0000000')
  old=staff.authenticate(db,'operator','operator-password')[1]
  staff.enable_mfa(db,'operator',secret,totp.code(secret))
  self.assertTrue(staff.mfa_required(db,'operator'))
  self.assertTrue(staff.verify_mfa(db,'operator',totp.code(secret)))
  self.assertIsNone(staff.validate(db,'operator',old))
  self.assertTrue(staff.consume_mfa(db,'operator',totp.code(secret)))
  self.assertFalse(staff.consume_mfa(db,'operator',totp.code(secret)))
