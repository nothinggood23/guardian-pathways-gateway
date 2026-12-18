"""Fictional enrollment records only; no external integrations."""
from hmac import compare_digest

import ledger
from case_records import require_case_assignment
STATUSES=('Pending','Active','Completed')
REQUIREMENTS=('Orientation','Education','Completion review')
class DuplicateEnrollment(ValueError):
    """The fictional case number already exists."""

class StatusConflict(ValueError):
    """The case status changed after the editor loaded."""


NEXT_STATUS={"Pending":"Active","Active":"Completed"}


def _authorize_editor(c,actor):
    if actor is None:
        return
    username,version=actor
    row=c.execute('SELECT role,version,disabled FROM staff_accounts WHERE username=?',(username,)).fetchone()
    if not row or row["disabled"] or row["role"] not in ("admin","case_manager") or not isinstance(version,str) or not compare_digest(row["version"].encode(),version.encode()):
        raise PermissionError("Staff session no longer permits case changes")


def status_guidance(status,requirements):
    done={item["kind"] for item in requirements if item["done"]}
    remaining=[kind for kind in REQUIREMENTS if kind not in done]
    return NEXT_STATUS.get(status),remaining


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
        _authorize_editor(c,actor)
        ref=f'DEMO-{number:06d}'
        if c.execute('SELECT 1 FROM cases WHERE agreement=?',(ref,)).fetchone(): raise DuplicateEnrollment('Duplicate enrollment')
        i=c.execute('INSERT INTO cases(name,status,agreement) VALUES(?,?,?)',(f'Fictional Participant {number}',status,ref)).lastrowid
        c.executemany('INSERT INTO requirements(case_id,kind) VALUES(?,?)',[(i,k) for k in REQUIREMENTS])
        c.execute('INSERT INTO case_history(case_id,status) VALUES(?,?)',(i,status))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo enrollment',i))
        return i
def update(path,i,status,*,expected=None,actor=None):
    with ledger.transaction(path) as c:
        if actor is not None:
            require_case_assignment(c,i,actor)
        r=c.execute('SELECT status FROM cases WHERE id=?',(i,)).fetchone()
        if not r or status not in STATUSES: raise ValueError('Invalid case or status')
        if expected is not None and expected!=r[0]: raise StatusConflict('Case status changed')
        if status==r[0]: return
        if NEXT_STATUS.get(r[0])!=status: raise ValueError('Invalid transition')
        if status=='Completed':
            req=c.execute('SELECT kind,done FROM requirements WHERE case_id=?',(i,)).fetchall()
            if status_guidance(r[0],req)[1]: raise ValueError('Requirements incomplete')
        c.execute('UPDATE cases SET status=? WHERE id=?',(status,i))
        c.execute('INSERT INTO case_history(case_id,status) VALUES(?,?)',(i,status))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo status change',i))
def mark(path,i,kind,*,actor=None):
    if kind not in REQUIREMENTS: raise ValueError('Invalid requirement')
    with ledger.transaction(path) as c:
        if actor is not None:
            require_case_assignment(c,i,actor)
        r=c.execute('SELECT status FROM cases WHERE id=?',(i,)).fetchone()
        if not r or r[0]!='Active': raise ValueError('Case not active')
        if c.execute('UPDATE requirements SET done=1 WHERE case_id=? AND kind=? AND done=0',(i,kind)).rowcount:
            c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('demo requirement completed',i))
