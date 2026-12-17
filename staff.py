"""Fictional staff identities and least-privilege role assignments."""
import hashlib,hmac,secrets,time
import ledger,totp
ROLES=('admin','case_manager','finance_officer')
def initialize(path):
    with ledger.transaction(path) as c:
        c.execute("CREATE TABLE IF NOT EXISTS staff_accounts(username TEXT PRIMARY KEY, role TEXT NOT NULL CHECK(role IN ('admin','case_manager','finance_officer')), salt TEXT NOT NULL, digest TEXT NOT NULL, version TEXT NOT NULL, disabled INTEGER NOT NULL DEFAULT 0 CHECK(disabled IN (0,1)))")
        c.execute('CREATE TABLE IF NOT EXISTS staff_login_limits(username TEXT PRIMARY KEY, failures INTEGER NOT NULL, window_start INTEGER NOT NULL, locked_until INTEGER NOT NULL DEFAULT 0)')
        c.execute('CREATE TABLE IF NOT EXISTS mfa_enrollments(username TEXT PRIMARY KEY, nonce TEXT NOT NULL, secret TEXT NOT NULL, expires INTEGER NOT NULL)')
        columns={r['name'] for r in c.execute('PRAGMA table_info(staff_accounts)')}
        if 'totp_secret' not in columns: c.execute('ALTER TABLE staff_accounts ADD COLUMN totp_secret TEXT')
        if 'totp_last_step' not in columns: c.execute('ALTER TABLE staff_accounts ADD COLUMN totp_last_step INTEGER NOT NULL DEFAULT -1')
def _mfa_column(path):
    with ledger.transaction(path) as c:
        columns={r['name'] for r in c.execute('PRAGMA table_info(staff_accounts)')}
        if 'totp_secret' not in columns:
            c.execute('ALTER TABLE staff_accounts ADD COLUMN totp_secret TEXT')
def enable_mfa(path,username,secret,verification_code):
    if not totp.verify(secret,verification_code):
        raise ValueError('Invalid authenticator code')
    with ledger.transaction(path) as c:
        if not c.execute('SELECT 1 FROM staff_accounts WHERE username=? AND disabled=0',(username,)).fetchone():
            raise ValueError('Unknown staff')
        c.execute('UPDATE staff_accounts SET totp_secret=?,totp_last_step=-1,version=? WHERE username=?',(secret,secrets.token_hex(32),username))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(f'staff MFA enabled: {username}',0))
def mfa_required(path,username):
    with ledger.transaction(path) as c:
        r=c.execute('SELECT totp_secret FROM staff_accounts WHERE username=? AND disabled=0',(username,)).fetchone()
        return bool(r and r['totp_secret'])
def verify_mfa(path,username,value):
    with ledger.transaction(path) as c:
        r=c.execute('SELECT totp_secret FROM staff_accounts WHERE username=? AND disabled=0',(username,)).fetchone()
    return bool(r and r['totp_secret'] and totp.verify(r['totp_secret'],value))
def consume_mfa(path,username,value,now=None):
    """Atomically accept each authenticator time step at most once."""
    if not isinstance(value,str) or len(value)!=6 or not value.isascii() or not value.isdecimal():
        return False
    now=int(time.time()) if now is None else int(now)
    with ledger.transaction(path) as c:
        r=c.execute('SELECT totp_secret,totp_last_step FROM staff_accounts WHERE username=? AND disabled=0',(username,)).fetchone()
        if not r or not r['totp_secret']: return False
        for step in (now//30-1,now//30,now//30+1):
            if step<=r['totp_last_step'] or step<0: continue
            if hmac.compare_digest(totp.code(r['totp_secret'],step*30),value):
                c.execute('UPDATE staff_accounts SET totp_last_step=? WHERE username=?',(step,username))
                return True
    return False
def _digest(password,salt):
    return hashlib.scrypt(password.encode('utf-8'),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()
def create(path,username,password,role,actor='system'):
    if not isinstance(username,str) or not 3<=len(username)<=48 or not username.replace('_','').replace('-','').isalnum() or role not in ROLES or not isinstance(password,str) or not 12<=len(password)<=128: raise ValueError('Invalid staff identity')
    salt=secrets.token_hex(16)
    with ledger.transaction(path) as c:
        c.execute('INSERT INTO staff_accounts(username,role,salt,digest,version) VALUES(?,?,?,?,?)',(username,role,salt,_digest(password,salt),secrets.token_hex(32)))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(f'staff create by {actor}: {username} ({role})',0))
def locked(path,username,now=None):
    now=int(time.time()) if now is None else int(now)
    with ledger.transaction(path) as c:
        row=c.execute('SELECT locked_until FROM staff_login_limits WHERE username=?',(username,)).fetchone()
        return bool(row and row['locked_until']>now)
def failure(path,username,now=None):
    if not isinstance(username,str) or not 3<=len(username)<=48: return
    now=int(time.time()) if now is None else int(now)
    with ledger.transaction(path) as c:
        row=c.execute('SELECT failures,window_start,locked_until FROM staff_login_limits WHERE username=?',(username,)).fetchone()
        if row and row['locked_until']>now: return
        count=row['failures']+1 if row and now-row['window_start']<900 else 1
        start=row['window_start'] if row and now-row['window_start']<900 else now
        until=now+900 if count>=5 else 0
        c.execute('INSERT INTO staff_login_limits(username,failures,window_start,locked_until) VALUES(?,?,?,?) ON CONFLICT(username) DO UPDATE SET failures=excluded.failures,window_start=excluded.window_start,locked_until=excluded.locked_until',(username,count,start,until))
def clear_failures(path,username):
    with ledger.transaction(path) as c: c.execute('DELETE FROM staff_login_limits WHERE username=?',(username,))
def authenticate(path,username,password):
    if not isinstance(username,str) or not isinstance(password,str) or len(password)>128: return None
    if locked(path,username): return None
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

def reset_password(path,username,password,actor):
    """Administrator reset invalidates all sessions for this staff member."""
    if not isinstance(password,str) or not 12<=len(password)<=128:
        raise ValueError('Use 12–128 characters')
    salt=secrets.token_hex(16)
    with ledger.transaction(path) as c:
        row=c.execute('SELECT disabled FROM staff_accounts WHERE username=?',(username,)).fetchone()
        if not row or row['disabled']: raise ValueError('Unknown or disabled staff')
        c.execute('UPDATE staff_accounts SET salt=?,digest=?,version=? WHERE username=?',(salt,_digest(password,salt),secrets.token_hex(32),username))
        c.execute('DELETE FROM staff_login_limits WHERE username=?',(username,))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(f'staff password reset by {actor}: {username}',0))

def change_password(path,username,old_password,new_password):
    """Staff self-service password change; invalidate prior sessions."""
    if not isinstance(new_password,str) or not 12<=len(new_password)<=128:
        raise ValueError('Use 12–128 characters')
    if not authenticate(path,username,old_password):
        raise PermissionError('Incorrect current password')
    salt=secrets.token_hex(16)
    with ledger.transaction(path) as c:
        row=c.execute('SELECT disabled FROM staff_accounts WHERE username=?',(username,)).fetchone()
        if not row or row['disabled']: raise PermissionError('Inactive staff account')
        c.execute('UPDATE staff_accounts SET salt=?,digest=?,version=? WHERE username=?',(salt,_digest(new_password,salt),secrets.token_hex(32),username))
        c.execute('DELETE FROM staff_login_limits WHERE username=?',(username,))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',(f'staff self-service password change: {username}',0))

def begin_mfa_enrollment(path,username,now=None):
    now=int(time.time()) if now is None else int(now)
    nonce=secrets.token_urlsafe(24)
    secret=totp.generate_secret()
    with ledger.transaction(path) as c:
        if not c.execute('SELECT 1 FROM staff_accounts WHERE username=? AND disabled=0 AND totp_secret IS NULL',(username,)).fetchone():
            raise ValueError('MFA already enabled or inactive account')
        c.execute('INSERT INTO mfa_enrollments(username,nonce,secret,expires) VALUES(?,?,?,?) ON CONFLICT(username) DO UPDATE SET nonce=excluded.nonce,secret=excluded.secret,expires=excluded.expires',(username,nonce,secret,now+600))
    return nonce,secret
def pending_mfa_enrollment(path,username,nonce,now=None):
    now=int(time.time()) if now is None else int(now)
    with ledger.transaction(path) as c:
        r=c.execute('SELECT secret FROM mfa_enrollments WHERE username=? AND nonce=? AND expires>?',(username,nonce,now)).fetchone()
    return r['secret'] if r else None
def complete_mfa_enrollment(path,username,nonce,code):
    secret=pending_mfa_enrollment(path,username,nonce)
    if not secret: raise ValueError('Expired authenticator enrollment')
    enable_mfa(path,username,secret,code)
    with ledger.transaction(path) as c: c.execute('DELETE FROM mfa_enrollments WHERE username=?',(username,))
