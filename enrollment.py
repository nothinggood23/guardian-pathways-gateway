"""Fictional enrollment records only; no external integrations."""
from hmac import compare_digest

import ledger
STATUSES=('Pending','Active','Completed')
REQUIREMENTS=('Orientation','Education','Completion review')
class DuplicateEnrollment(ValueError):
    """The fictional case number already exists."""

def initialize(path):
    with ledger.transaction(path) as c:
        c.execute('CREATE UNIQUE INDEX IF NOT EXISTS case_agreement_unique ON cases(agreement)')
        c.execute('CREATE TABLE IF NOT EXISTS case_history(id INTEGER PRIMARY KEY, case_id INTEGER REFERENCES cases(id), status TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS requirements(case_id INTEGER REFERENCES cases(id), kind TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0,1)), PRIMARY KEY(case_id,kind))')
        for r in c.execute('SELECT id FROM cases').fetchall():
            c.executemany('INSERT OR IGNORE INTO requirements(case_id,kind) VALUES(?,?)',[(r[0],k) for k in REQUIREMENTS])
def create(path,number,status,*,actor=None):
    if type(number) is not int or not 1<=number<=999999 or status not in STATUSES[:2]: raise ValueError('Invalid enrollment')
    with ledger.transaction(path) as c:
        if actor is not None:
            username,version=actor
            row=c.execute('SELECT role,version,disabled FROM staff_accounts WHERE username=?',(username,)).fetchone()
            if not row or row['disabled'] or row['role'] not in ('admin','case_manager') or not isinstance(version,str) or not compare_digest(row['version'].encode(),version.encode()):
                raise PermissionError('Staff session no longer permits enrollment')
        ref=f'DEMO-{number:06d}'
        if c.execute('SELECT 1 FROM cases WHERE agreement=?',(ref,)).fetchone(): raise DuplicateEnrollment('Duplicate enrollment')
        i=c.execute('INSERT INTO cases(name,status,agreement) VALUES(?,?,?)',(f'Fictional Participant {number}',status,ref)).lastrowid
        c.executemany('INSERT INTO requirements(case_id,kind) VALUES(?,?)',[(i,k) for k in REQUIREMENTS])
        c.execute('INSERT INTO case_history(case_id,status) VALUES(?,?)',(i,status))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo enrollment',i))
        return i
def update(path,i,status):
    with ledger.transaction(path) as c:
        r=c.execute('SELECT status FROM cases WHERE id=?',(i,)).fetchone()
        if not r or status not in STATUSES: raise ValueError('Invalid case or status')
        if status==r[0]: return
        if (r[0],status) not in [('Pending','Active'),('Active','Completed')]: raise ValueError('Invalid transition')
        if status=='Completed' and c.execute('SELECT 1 FROM requirements WHERE case_id=? AND done=0',(i,)).fetchone(): raise ValueError('Requirements incomplete')
        c.execute('UPDATE cases SET status=? WHERE id=?',(status,i))
        c.execute('INSERT INTO case_history(case_id,status) VALUES(?,?)',(i,status))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo status change',i))
def mark(path,i,kind):
    if kind not in REQUIREMENTS: raise ValueError('Invalid requirement')
    with ledger.transaction(path) as c:
        r=c.execute('SELECT status FROM cases WHERE id=?',(i,)).fetchone()
        if not r or r[0]!='Active': raise ValueError('Case not active')
        if c.execute('UPDATE requirements SET done=1 WHERE case_id=? AND kind=? AND done=0',(i,kind)).rowcount:
            c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo requirement completed',i))
