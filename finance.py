"""Read-only financial reporting for fictional simulation records."""
import ledger

def report(path, case_id=None, category=None):
    if category not in (None,'service','restricted'): raise ValueError('Invalid category')
    with ledger.transaction(path) as c:
        if case_id is not None and not c.execute('SELECT 1 FROM cases WHERE id=?',(case_id,)).fetchone(): raise ValueError('Unknown case')
        rows=[dict(r) for r in c.execute('SELECT o.*, p.name FROM obligations o JOIN cases p ON p.id=o.case_id ORDER BY o.id') if (case_id is None or r['case_id']==case_id) and (category is None or r['category']==category)]
        totals={k:dict(assessed=0,net=0,outstanding=0) for k in ('service','restricted')}
        entries=[]; issues=[]
        for r in rows:
            es=[dict(e) for e in c.execute('SELECT * FROM entries WHERE obligation=? ORDER BY id',(r['id'],))]
            r['net']=sum(e['cents'] for e in es); r['outstanding']=r['cents']-r['net']; entries.extend(es)
            t=totals[r['category']]; t['assessed']+=r['cents']; t['net']+=r['net']; t['outstanding']+=r['outstanding']
            if not 0<=r['net']<=r['cents']: issues.append(f"Obligation {r['id']}: balance outside bounds")
            byid={e['id']:e for e in es}
            for e in es:
                if e['cents']<0:
                    orig=byid.get(e['reversal'])
                    if not orig or orig['cents']!=-e['cents'] or orig['id']>=e['id']: issues.append(f"Entry {e['id']}: invalid reversal")
                elif e['reversal'] is not None: issues.append(f"Entry {e['id']}: invalid positive reversal")
        return dict(rows=rows,totals=totals,entries=sorted(entries,key=lambda e:e['id'],reverse=True),issues=issues)

def projection(path, obligation, installment):
    with ledger.transaction(path) as c:
        remaining=ledger.balance(c,obligation)
        return dict(remaining=remaining,**ledger.schedule(remaining,installment))
