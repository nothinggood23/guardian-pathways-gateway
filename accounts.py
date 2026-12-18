"""Local fictional accounts; no real identity data."""
import hashlib,hmac,secrets
import ledger
from case_records import require_case_assignment

def initialize(path):
    with ledger.transaction(path) as c:
        c.execute('CREATE TABLE IF NOT EXISTS demo_accounts(case_id INTEGER PRIMARY KEY REFERENCES cases(id), salt TEXT NOT NULL, digest TEXT NOT NULL, version TEXT NOT NULL)')

def digest(password,salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()

def provision(path,case_id,password,*,actor=None):
    if not 12<=len(password)<=128: raise ValueError('Use 12–128 characters')
    salt=secrets.token_hex(16); hashed=digest(password,salt)
    with ledger.transaction(path) as c:
        if actor is not None:
            require_case_assignment(c, case_id, actor)
        if not c.execute('SELECT 1 FROM cases WHERE id=?',(case_id,)).fetchone(): raise ValueError('Unknown case')
        c.execute('INSERT INTO demo_accounts VALUES(?,?,?,?) ON CONFLICT(case_id) DO UPDATE SET salt=excluded.salt,digest=excluded.digest,version=excluded.version',(case_id,salt,hashed,secrets.token_hex(32)))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo credential reset',case_id))

def authenticate(path,case_id,password):
    if not 12<=len(password)<=128: return None
    with ledger.transaction(path) as c:
        r=c.execute('SELECT * FROM demo_accounts WHERE case_id=?',(case_id,)).fetchone()
    salt=r['salt'] if r else '00'*16
    hashed=digest(password,salt)
    return r['version'] if r and hmac.compare_digest(hashed,r['digest']) else None

def snapshot(path,case_id,credential):
    with ledger.transaction(path) as c:
        a=c.execute('SELECT version FROM demo_accounts WHERE case_id=?',(case_id,)).fetchone()
        if not a or not isinstance(credential,str) or not hmac.compare_digest(a[0],credential): raise PermissionError('Session invalid')
        p=dict(c.execute('SELECT * FROM cases WHERE id=?',(case_id,)).fetchone())
        req=[dict(r) for r in c.execute('SELECT kind,done FROM requirements WHERE case_id=?',(case_id,))]
        obs=[dict(r,balance=ledger.balance(c,r['id'])) for r in c.execute('SELECT * FROM obligations WHERE case_id=?',(case_id,))]
        entries=[dict(r) for r in c.execute('SELECT e.id,e.cents,e.created,e.obligation FROM entries e JOIN obligations o ON o.id=e.obligation WHERE o.case_id=? ORDER BY e.id DESC',(case_id,))]
        return dict(p=p,req=req,obs=obs,entries=entries)
