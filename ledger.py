import sqlite3
from contextlib import contextmanager

@contextmanager
def transaction(path):
    c=sqlite3.connect(path); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        c.execute('BEGIN IMMEDIATE'); yield c; c.commit()
    except BaseException:
        c.rollback(); raise
    finally: c.close()

def initialize(path):
    with transaction(path) as c:
        c.execute('CREATE TABLE IF NOT EXISTS cases(id INTEGER PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL, agreement TEXT NOT NULL)')
        c.execute("CREATE TABLE IF NOT EXISTS obligations(id INTEGER PRIMARY KEY, case_id INTEGER NOT NULL REFERENCES cases(id), category TEXT NOT NULL CHECK(category IN ('service','restricted')), cents INTEGER NOT NULL CHECK(cents>=0))")
        c.execute('CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY, obligation INTEGER NOT NULL REFERENCES obligations(id), cents INTEGER NOT NULL CHECK(cents!=0), token TEXT NOT NULL UNIQUE, reversal INTEGER UNIQUE REFERENCES entries(id), created TEXT DEFAULT CURRENT_TIMESTAMP)')
        c.execute('CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, action TEXT NOT NULL, target INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)')
        c.execute("INSERT OR IGNORE INTO cases VALUES(1,'Fictional Participant A','Active','DEMO-001')")
        c.execute("INSERT OR IGNORE INTO obligations VALUES(1,1,'service',150000),(2,1,'restricted',75000)")

def balance(c, oid):
    r=c.execute('SELECT cents-COALESCE((SELECT SUM(cents) FROM entries WHERE obligation=o.id),0) FROM obligations o WHERE id=?',(oid,)).fetchone()
    if r is None: raise ValueError('Unknown obligation')
    return r[0]

def record(path,oid,cents,token,reverse=None):
    if not token or len(token)>128 or type(cents) is not int: raise ValueError('Invalid input')
    with transaction(path) as c:
        old=c.execute('SELECT * FROM entries WHERE token=?',(token,)).fetchone()
        if old:
            if (old['obligation'],old['cents'],old['reversal'])!=(oid,cents,reverse): raise ValueError('Token conflict')
            return old['id']
        if reverse is None:
            if not 0<cents<=balance(c,oid): raise ValueError('Invalid amount')
        else:
            r=c.execute('SELECT * FROM entries WHERE id=?',(reverse,)).fetchone()
            if not r or r['obligation']!=oid or r['cents']<=0 or cents!=-r['cents'] or c.execute('SELECT 1 FROM entries WHERE reversal=?',(reverse,)).fetchone(): raise ValueError('Invalid reversal')
        cur=c.execute('INSERT INTO entries(obligation,cents,token,reversal) VALUES(?,?,?,?)',(oid,cents,token,reverse))
        c.execute('INSERT INTO audit(action,target) VALUES(?,?)',('reversal' if reverse else 'simulation',cur.lastrowid))
        return cur.lastrowid

def schedule(cents, installment):
    if type(cents) is not int or type(installment) is not int or cents<0 or installment<=0: raise ValueError('Invalid schedule')
    n,r=divmod(cents,installment)
    return {'count':n+bool(r),'final':r or (installment if n else 0)}
