"""Fictional staff identities and least-privilege role assignments."""
import hashlib,hmac,secrets
import ledger
ROLES=('admin','case_manager','finance_officer')
def initialize(path):
    with ledger.transaction(path) as c:
        c.execute("CREATE TABLE IF NOT EXISTS staff_accounts(username TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('admin','case_manager','finance_officer')), salt TEXT NOT NULL, digest TEXT NOT NULL, version TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0 CHECK(disabled IN (0,1)))")
def _digest(password,salt):
    return hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def create(path,username,password,role,actor='system'):
    if not isinstance(username,str) or not 3<=len(username)<=48 or not username.replace('_','').replace('-','').isalnum() or role not in ROLES or not isinstance(password,str) or not 12<=len(password)<=128: raise ValueError('Invalid staff identity')
    salt=secrets.token_hex(16)
    with ledger.transaction(path) as c:
        c.execute('INSERT INTO staff_accounts(username,role,salt,digest,version) VALUES(?,?,?,?,?)',(username,role,salt,_digest(password,salt),secrets.token_hex(32)))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(f'staff create by {actor}: {username} ({role})',0))
def authenticate(path,username,password):
    if not isinstance(username,str) or not isinstance(password,str) or len(password)>128: return None
    with ledger.transaction(path) as c:
        r=c.execute('SELECT * FROM staff_accounts WHERE username=?',(username,)).fetchone()
    salt=r['salt'] if r else '00'*16
    candidate=_digest(password,salt)
    return (r['role'],r['version']) if r and not r['disabled'] and hmac.compare_digest(candidate,r['digest']) else None
def validate(path,username,version):
    if not isinstance(username,str) or not isinstance(version,str): return None
    with ledger.transaction(path) as c:
        r=c.execute('SELECT role,version,disabled FROM staff_accounts WHERE username=?',(username,)).fetchone()
    return r['role'] if r and not r['disabled'] and hmac.compare_digest(version,r['version']) else None
def list_accounts(path):
    with ledger.transaction(path) as c:
        return [dict(r) for r in c.execute('SELECT username,role,disabled FROM staff_accounts ORDER BY username')]
def disable(path,username,actor):
    if username==actor: raise ValueError('Cannot disable yourself')
    with ledger.transaction(path) as c:
        r=c.execute('SELECT role,disabled FROM staff_accounts WHERE username=?',(username,)).fetchone()
        if not r or r['disabled']: raise ValueError('Unknown or disabled staff')
        if r['role']=='admin' and c.execute("SELECT COUNT(*) FROM staff_accounts WHERE role='admin' AND disabled=0").fetchone()[0]<=1: raise ValueError('Cannot disable last administrator')
        c.execute('UPDATE staff_accounts SET disabled=1,version=? WHERE username=?',(secrets.token_hex(32),username))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(f'staff disable by {actor}: {username}',0))
