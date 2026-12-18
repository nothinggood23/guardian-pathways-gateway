import os,secrets,hmac,sqlite3,hashlib
from flask import Flask,request,session,redirect,render_template_string,abort,url_for
from werkzeug.security import check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
import ledger,enrollment,accounts,finance,staff,totp,case_records
import document_views,checkins
app=Flask(__name__)
@app.template_filter('money')
def money(cents):
 return f'\u0024{int(cents)/100:,.2f}'
app.secret_key=os.environ['SECRET_KEY']
app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Strict',SESSION_COOKIE_SECURE=os.getenv('HTTPS','1')=='1',MAX_CONTENT_LENGTH=16384,PERMANENT_SESSION_LIFETIME=1800)
DB=os.getenv('DATABASE','integrated-demo.db')
ledger.initialize(DB); enrollment.initialize(DB); accounts.initialize(DB); staff.initialize(DB); case_records.initialize(DB)
STYLE="""<meta name=viewport content='width=device-width,initial-scale=1'><meta name=color-scheme content=dark><style>
:root{--bg:#0b1220;--panel:#17243a;--line:#35455e;--ink:#f2f5fa;--muted:#b3c1d4;--gold:#e3bf7d}
*{box-sizing:border-box}body{background:radial-gradient(circle at top right,#1c3350 0%,var(--bg) 48%);color:var(--ink);font:16px/1.55 system-ui,-apple-system,sans-serif;max-width:1440px;min-height:100vh;margin:auto;padding:clamp(16px,4vw,42px)}
h1{font-size:clamp(1.75rem,4vw,2.6rem);letter-spacing:-.035em;margin:14px 0}h2{font-size:1.15rem;margin:0 0 12px}h1,h2,a{color:var(--gold)}a{text-underline-offset:4px}a:hover{color:#ffe4b0}
section{background:linear-gradient(135deg,#1b2b44,var(--panel));border:1px solid var(--line);padding:clamp(16px,3vw,26px);border-radius:16px;margin:18px 0;box-shadow:0 8px 30px #0002}
input,select,button{font:inherit;padding:11px 14px;margin:5px 5px 5px 0;max-width:100%;border-radius:9px}input,select{background:#0f1c30;border:1px solid #566784;color:var(--ink);min-height:45px}input:focus-visible,select:focus-visible,button:focus-visible,a:focus-visible{outline:3px solid #8cc7ff;outline-offset:2px}
button{background:var(--gold);color:#192235;border:0;font-weight:700;min-height:44px;cursor:pointer}button:hover{background:#f5d69c}button:active{transform:translateY(1px)}article{padding:13px 0;border-bottom:1px solid var(--line);overflow-wrap:anywhere}article:last-child{border:0}section h2{font-size:1.12rem;letter-spacing:-.01em}section article{line-height:1.7}section article a{font-weight:650}section>p:first-of-type{margin-top:0}
form{margin:10px 0}p{color:var(--muted)}code{overflow-wrap:anywhere}::selection{background:#b78b46;color:#08101c}
@media(max-width:600px){body{padding:16px}section{padding:17px;border-radius:13px}form input,form select{width:100%;margin:5px 0}form button{width:100%;margin:7px 0}article form{margin-top:10px}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;transition:none!important}}
.guardian-search{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:14px 0 20px}.guardian-search label{font-weight:650}.guardian-search input{flex:1 1 220px;margin:0}.guardian-search button{margin:0}.guardian-search a{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 14px;border-radius:9px}.guardian-participant{display:flex;flex-wrap:wrap;align-items:center;gap:8px 14px;padding:14px 10px;border-radius:9px}.guardian-participant:focus-within{background:#253955;outline:1px solid #62748c}.guardian-participant>a{display:inline-flex;align-items:center;min-height:44px}.guardian-participant>a{font-weight:750;flex:1 1 170px}.guardian-participant small{font-size:.82rem;color:var(--muted);overflow-wrap:anywhere}.guardian-status{font-size:.76rem;font-weight:700;letter-spacing:.025em;border:1px solid #63738b;border-radius:999px;padding:2px 10px;color:var(--ink);background:#223550}@media(max-width:600px){.guardian-participant{gap:5px 10px}.guardian-participant>a{flex-basis:100%}.guardian-search{align-items:stretch}.guardian-search label{flex-basis:100%}.guardian-search input{flex:1 1 100%;width:100%}.guardian-search button{flex:1 1 100%;width:100%}.guardian-search a{flex:1 1 100%;border:1px solid #62748c;text-decoration:none;color:var(--gold)}}
@media(min-width:1000px){.guardian-dashboard{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));align-items:start;gap:0 22px}.guardian-dashboard>h1,.guardian-dashboard>p,.guardian-dashboard>form,.guardian-dashboard>section:first-of-type{grid-column:1/-1}.guardian-dashboard>section{min-width:0;margin:11px 0}}
@media(min-width:1000px){.guardian-shell{position:sticky;top:12px;z-index:20;box-shadow:0 12px 32px #0005}.guardian-nav[open] nav{max-height:min(65vh,500px);overflow-y:auto}}
.guardian-overview{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:12px 0}.guardian-metric{display:flex;flex-direction:column;gap:4px;min-width:0;padding:14px;border:1px solid #536681;border-radius:12px;background:#112239}.guardian-metric strong{font-size:clamp(1.4rem,3vw,2rem);line-height:1.2;overflow-wrap:anywhere;color:var(--gold)}.guardian-metric span{font-size:.9rem;color:var(--muted)}.guardian-overview-links{margin:12px 0 0}@media(max-width:600px){.guardian-overview{grid-template-columns:1fr}}
.guardian-dashboard>section{scroll-margin-top:90px}.guardian-dashboard>section:target{border-color:var(--gold);box-shadow:0 0 0 2px #e3bf7d55,0 8px 30px #0002}.guardian-jump a:active{background:#354d6a}@media(max-width:600px){.guardian-dashboard>section{scroll-margin-top:16px}}
.guardian-field-label{display:block;font-weight:650;margin:10px 0 2px}.guardian-field-help{font-size:.88rem;margin:2px 0 6px}.guardian-field-label+select{display:block;min-width:min(100%,220px)}@media(max-width:600px){.guardian-field-label+select{width:100%}}
.guardian-search-help,.guardian-search-results{font-size:.9rem;margin:6px 0 12px}.guardian-search-results{font-weight:650;color:var(--ink)}
.guardian-skip{position:fixed;left:12px;top:-100px;z-index:100;padding:10px 16px;background:var(--gold);color:#101d31;border-radius:8px;font-weight:750}.guardian-skip:not(:focus){clip-path:inset(50%)}.guardian-skip:focus{top:12px}.guardian-main{min-width:0;scroll-margin-top:100px}.guardian-main:focus-visible,.guardian-dashboard>section:focus-visible,.guardian-nav summary:focus-visible{outline:3px solid #8cc7ff;outline-offset:3px}@media(max-width:999px){.guardian-main{scroll-margin-top:16px}}
.guardian-shell{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:12px 18px;background:#101d31;border:1px solid var(--line);border-radius:14px;margin-bottom:22px}.guardian-brand{font-size:.95rem;letter-spacing:.1em;font-weight:800;text-decoration:none;color:var(--ink)}.guardian-brand span{color:var(--gold)}.guardian-nav{position:relative}.guardian-nav summary{cursor:pointer;min-height:44px;display:flex;align-items:center;padding:9px 15px;border:1px solid #62748c;border-radius:9px;color:var(--gold);font-weight:700}.guardian-nav nav{position:absolute;right:0;top:calc(100% + 8px);z-index:10;min-width:220px;background:#17243a;border:1px solid #62748c;border-radius:12px;padding:8px;box-shadow:0 18px 40px #0008}.guardian-nav nav a{display:block;padding:11px 12px;border-radius:7px;text-decoration:none;color:var(--ink)}.guardian-nav nav a:hover,.guardian-nav nav a:focus-visible{background:#293b55;color:var(--gold)}
@media(max-width:600px){.guardian-shell{padding:10px 12px;margin-bottom:14px}.guardian-brand{font-size:.78rem;letter-spacing:.06em}.guardian-nav nav{width:min(290px,calc(100vw - 32px));max-width:calc(100vw - 32px)}.guardian-nav nav a{min-height:48px;display:flex;align-items:center}.guardian-nav summary{min-width:72px;justify-content:center}}
.guardian-jump{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 6px}.guardian-jump a{display:inline-flex;align-items:center;min-height:44px;padding:8px 14px;border:1px solid #62748c;border-radius:999px;text-decoration:none;color:var(--gold)}.guardian-jump a:hover,.guardian-jump a:focus-visible{background:#293b55}.guardian-dashboard>section[id]{scroll-margin-top:100px}@media(max-width:600px){.guardian-jump{display:grid;grid-template-columns:repeat(2,minmax(0,1fr))}.guardian-jump a{justify-content:center;padding:10px 6px}.guardian-dashboard>section[id]{scroll-margin-top:16px}}@media(min-width:1000px){.guardian-dashboard>.guardian-jump{grid-column:1/-1}}
.guardian-enroll{border-top:1px solid var(--line);padding-top:16px;margin-top:20px}.guardian-enroll h3{font-size:1rem;margin:0 0 6px}.guardian-form-error{color:#ffd0ca;background:#34202d;border-left:4px solid #ffab9f;padding:10px 12px;margin:10px 0}.guardian-enroll [aria-invalid="true"]{border-color:#ffab9f}
 .guardian-review{width:100%;max-width:760px}
.guardian-review dl{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:16px 0 20px}
.guardian-review dl div{min-width:0;padding:12px;border:1px solid #536681;border-radius:10px;background:#112239}
.guardian-review dt{color:var(--muted);font-size:.9rem}
.guardian-review dd{margin:3px 0 0;font-weight:700;overflow-wrap:anywhere}
.guardian-review button[value=edit]{border:1px solid #62748c;background:#213750;color:var(--ink)}
.guardian-review button[value=edit]:hover{background:#304967}
.guardian-review>a{display:inline-flex;align-items:center;min-height:44px}
@media(max-width:600px){.guardian-review dl{grid-template-columns:1fr}}

.guardian-directory-filter{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px 14px;flex:1 1 100%}
.guardian-directory-filter label{display:block;color:var(--muted);font-size:.9rem}
.guardian-directory-filter select{width:100%;margin:4px 0 0}
.guardian-saved-views{border:1px solid var(--line);border-radius:12px;padding:14px;background:#112239;margin-bottom:12px}
.guardian-saved-views h3,.guardian-saved-views p{margin:0 0 6px}.guardian-saved-views h3{font-size:1rem}
.guardian-saved-views p{font-size:.9rem}.guardian-saved-views ul{padding:0;list-style:none;margin:8px 0}
.guardian-saved-views li{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:4px 10px;padding:5px 0;border-top:1px solid var(--line)}
.guardian-saved-views li a{display:inline-flex;align-items:center;min-height:44px}
.guardian-saved-views li form{margin:0}.guardian-view-remove{background:#213750;color:var(--ink);border:1px solid #62748c}
.guardian-view-remove:hover{background:#304967}
@media(max-width:390px){.guardian-directory-filter{grid-template-columns:1fr}}
</style>"""
@app.before_request
def guard():
 if request.method=='POST' and request.endpoint in (document_views.FORM_ENDPOINTS | checkins.ENDPOINTS):
  if request.mimetype!='application/x-www-form-urlencoded': abort(415)
  request.max_content_length=4096
 if request.method=='POST' and (not session.get('csrf') or not hmac.compare_digest(session['csrf'],request.form.get('csrf',''))): abort(403)
 if request.endpoint in ('login','participant_login','mfa_challenge','health','static'): return
 if (request.endpoint in ('participant_home','logout') or request.endpoint in (document_views.PARTICIPANT_ENDPOINTS | checkins.PARTICIPANT)) and session.get('participant'): return
 if request.endpoint in (document_views.PARTICIPANT_ENDPOINTS | checkins.PARTICIPANT): abort(403) if session.get('staff') else abort(401)
 if session.get('staff'):
  role=staff.validate(DB,session.get('username'),session.get('staff_version'))
  if not role: session.clear(); abort(401)
  if request.endpoint in ('financial_center','simulate','reverse') and role not in ('admin','finance_officer'): abort(403)
  if (request.endpoint in ('enroll','enroll_review','directory_view','profile','profile_label','credentials') or request.endpoint in (document_views.STAFF_ENDPOINTS | checkins.STAFF)) and role not in ('admin','case_manager'): abort(403)
  if request.endpoint in ('staff_admin','staff_disable','staff_reset','profile_assignment') and role!='admin': abort(403)
 else: abort(403) if session.get('participant') else abort(401)
@app.get('/health')
def health():
 return {'status':'ok','service':'guardian-pathways-demo'}
@app.after_request
def headers(r):
 if r.mimetype=='text/html' and not r.is_streamed:
  fragment=r.get_data(as_text=True)
  title='Guardian Pathways Demo'
  # Progressive enhancement: native details navigation needs no JavaScript or CSP change.
  # Keep links aligned with server-side role checks; never expose admin-only routes.
  navigation=''
  if session.get('staff') and request.endpoint not in ('login','mfa_challenge'):
   role=session.get('role')
   links=[('/', 'Dashboard'),('/staff/password','Password'),('/staff/mfa','Authenticator')]
   if role in ('admin','case_manager'): links.append(('/#participants-panel','Participants'))
   if role in ('admin','finance_officer'): links.append(('/finance','Financial overview'))
   if role in ('admin','case_manager'): links.append(('/reminders','Reminder queue'))
   if role=='admin': links.append(('/staff','Team management'))
   items=''.join('<a href="'+url+'">'+label+'</a>' for url,label in links)
   navigation='<header class="guardian-shell"><a class="guardian-brand" href="/">GUARDIAN <span>PATHWAYS</span></a><details class="guardian-nav"><summary>Menu</summary><nav aria-label="Primary navigation">'+items+'</nav></details></header>'
  r.set_data("<!doctype html><html lang='en'><head><meta charset='utf-8'><title>"+title+"</title></head><body>"+('<a class="guardian-skip" href="#main-content">Skip to main content</a>' if navigation else '')+navigation+'<main id="main-content" tabindex="-1" class="guardian-main'+(' guardian-dashboard' if request.endpoint in ('home','enroll','enroll_review') and session.get('role')=='admin' else '')+'">'+fragment+"</main></body></html>")
 r.headers.update({'Referrer-Policy':'no-referrer','Permissions-Policy':'camera=(), microphone=(), geolocation=()','Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"}); return r
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  username=request.form.get('username','')
  password=request.form.get('password','')
  auth=staff.authenticate(DB,username,password)
  if not auth and not staff.locked(DB,username) and username==os.getenv('ADMIN_USERNAME','admin') and check_password_hash(os.environ['ADMIN_PASSWORD_HASH'],password):
   with ledger.transaction(DB) as c: count=c.execute('SELECT COUNT(*) FROM staff_accounts').fetchone()[0]
   if count==0:
    staff.create(DB,username,password,'admin')
    auth=staff.authenticate(DB,username,password)
  if not auth:
   staff.failure(DB,username)
   abort(403)
  role,version=auth
  if staff.mfa_required(DB,username):
   session.clear()
   session.update(mfa_pending=username,mfa_version=version,csrf=secrets.token_hex(32))
   session.permanent=True
   return redirect('/login/mfa')
  staff.clear_failures(DB,username)
  session.clear(); session.update(staff=True,username=username,role=role,staff_version=version,csrf=secrets.token_hex(32)); session.permanent=True; return redirect('/')
 session.setdefault('csrf',secrets.token_hex(32))
 return render_template_string(STYLE+'<h1>Guardian Pathways — simulation login</h1><a href=/participant/login>Fictional participant login</a><form method=post><input type=hidden name=csrf value="{{session.csrf}}"><label class="guardian-field-label" for="staff-login-user">Username</label><input id="staff-login-user" name=username autocomplete=username required><label class="guardian-field-label" for="staff-login-secret">Password</label><input id="staff-login-secret" type=password name=password autocomplete=current-password required><button>Sign in</button></form>')
@app.post('/logout')
def logout():
 session.clear(); return redirect('/login')
@app.get('/')
def home(enrollment_error=None, enrollment_number="", enrollment_status="Pending"):
 session.setdefault('csrf',secrets.token_hex(32))
 query=request.args.get('q','').strip()[:100].casefold()
 if session.get('role')=='finance_officer': return redirect('/finance')
 status_filter=request.args.get('status','all')
 sort_filter=request.args.get('sort','case')
 if status_filter not in case_records.DIRECTORY_STATUSES: status_filter='all'
 if sort_filter not in case_records.DIRECTORY_SORTS: sort_filter='case'
 try: saved_views=case_records.directory_views(DB,session.get('username'),session.get('staff_version'))
 except PermissionError: abort(403)
 directory=dict(status_filter=status_filter,sort_filter=sort_filter,saved_views=saved_views,
                view_statuses=case_records.DIRECTORY_STATUSES,view_sorts=case_records.DIRECTORY_SORTS)
 if session.get('role')=='case_manager':
  with ledger.transaction(DB) as c: cases=c.execute('SELECT id,name,status,agreement FROM cases ORDER BY id').fetchall()
  cases=case_records.directory_filter(cases,query,status_filter,sort_filter)
  return render_template_string(STYLE+ENROLL_FORM+DIRECTORY_TOOLS+"""<h1 id="participants-panel" tabindex="-1">Participants</h1><a href='/staff/password'>Change password</a> · <a href='/staff/mfa'>Authenticator setup</a><p>Fictional demo cases only.</p><form method=post action=/logout><input type=hidden name=csrf value='{{session.csrf}}'><button>Sign out</button></form><form method=get action="/#participants-panel" role=search aria-label="Participant directory" class="guardian-search"><label for=participant-search>Search participants</label><input id=participant-search type=search name=q maxlength=100 aria-describedby=participant-search-help value="{{request.args.get('q','')|e}}" placeholder="Name, status, or case reference">{{ directory_filters(status_filter,sort_filter,view_statuses,view_sorts) }}<button>Search</button><a href="/#participants-panel" aria-label="Clear participant search">Clear</a></form>{{ directory_saved(saved_views,status_filter,sort_filter,view_statuses,view_sorts) }}<p id=participant-search-help class="guardian-search-help">Search fictional records by name, status, or case reference.</p><p class="guardian-search-results" role=status>{{cases|length}} matching fictional participant{% if cases|length != 1 %}s{% endif %}</p><section>{% for p in cases %}<article class="guardian-participant"><a href='/case/{{p.id}}'>{{p.name}}</a><span class="guardian-status">{{p.status}}</span><small>{{p.agreement}}</small></article>{% else %}<p role="status" class="guardian-empty">No matching fictional participants. Try another name, status, or case reference.</p>{% endfor %}</section>{{ enroll_form(enrollment_error,enrollment_number,enrollment_status) }}""",cases=cases,enrollment_error=enrollment_error,enrollment_number=enrollment_number,enrollment_status=enrollment_status,**directory)
 with ledger.transaction(DB) as c:
  cases=c.execute('SELECT * FROM cases ORDER BY id').fetchall()
  cases=case_records.directory_filter(cases,query,status_filter,sort_filter)
  obligations=[dict(r,balance=ledger.balance(c,r['id'])) for r in c.execute('SELECT * FROM obligations ORDER BY id')]
  entries=c.execute('SELECT * FROM entries ORDER BY id DESC').fetchall()
  audit=c.execute('SELECT * FROM audit ORDER BY id DESC').fetchall()
 return render_template_string(STYLE+ENROLL_FORM+DIRECTORY_TOOLS+HOME,cases=cases,enrollment_error=enrollment_error,enrollment_number=enrollment_number,enrollment_status=enrollment_status,obligations=obligations,entries=entries,audit=audit,token=secrets.token_hex(24),total=sum(r['balance'] for r in obligations),reversed_ids={r['reversal'] for r in entries},**directory)
ENROLL_FORM="""{% macro enroll_form(error, number, status) -%}
<form id="fictional-enrollment" method=post action=/enroll/review class="guardian-enroll" aria-labelledby="enroll-heading">
<h3 id="enroll-heading">Fictional enrollment</h3>
<p class="guardian-field-help">Step 1 of 2: Enter fictional case details.</p>
<input type=hidden name=csrf value="{{session.csrf}}">
{% if error %}<p id="enrollment-error" class="guardian-form-error" role="alert">{{error.message}}</p>{% endif %}
<label class="guardian-field-label" for="case-number">Fictional case number</label>
<p class="guardian-field-help" id="case-number-help">Enter a test case number from 1 to 999999. No real participant details.</p>
<input id="case-number" type=number name=number min=1 max=999999 required value="{{number}}" aria-describedby="case-number-help{% if error and error.field in ('number','review') %} enrollment-error{% endif %}"{% if error and error.field=='number' %} aria-invalid="true"{% endif %}{% if (number and not error) or (error and error.field in ('number','review')) %} autofocus{% endif %}>
<label class="guardian-field-label" for="case-status">Initial case status</label>
<select id="case-status" name=status{% if error and error.field=='status' %} aria-invalid="true" aria-describedby="enrollment-error" autofocus{% endif %}>
{% for option in ("Pending","Active") %}<option{% if option==status %} selected{% endif %}>{{option}}</option>{% endfor %}
</select>
<button>Review fictional enrollment</button>
</form>
{%- endmacro %}"""

DIRECTORY_TOOLS="""{% macro directory_filters(status, sort, statuses, sorts) -%}
<div class="guardian-directory-filter">
<div><label for="participant-status">Status filter</label><select id="participant-status" name=status>
{% for key,title in statuses.items() %}<option value="{{key}}"{% if key==status %} selected{% endif %}>{{title}}</option>{% endfor %}
</select></div><div><label for="participant-sort">Sort participants</label><select id="participant-sort" name=sort>
{% for key,title in sorts.items() %}<option value="{{key}}"{% if key==sort %} selected{% endif %}>{{title}}</option>{% endfor %}
</select></div></div>
{%- endmacro %}
{% macro directory_saved(views,status,sort,statuses,sorts) -%}
<div class="guardian-saved-views" role="group" aria-labelledby="saved-views-title">
<h3 id="saved-views-title">My saved views</h3>
<p>Save an applied status and sort for your account. Search text is not saved.</p>
<form method=post action="/directory/view">
<input type=hidden name=csrf value="{{session.csrf}}"><input type=hidden name=status value="{{status}}"><input type=hidden name=sort value="{{sort}}">
<button name=operation value=save>Save current filters</button>
</form>
{% if views %}<ul>{% for v in views %}{% set label=statuses[v.status] ~ " · " ~ sorts[v.sort] %}
<li><a href="{{url_for('home',status=v.status,sort=v.sort)}}#participants-panel">{{label}}</a>
<form method=post action="/directory/view">
<input type=hidden name=csrf value="{{session.csrf}}"><input type=hidden name=status value="{{v.status}}"><input type=hidden name=sort value="{{v.sort}}">
<button class="guardian-view-remove" name=operation value=remove aria-label="Remove view: {{label}}">Remove</button>
</form></li>{% endfor %}</ul>{% else %}<p>No views saved for this account.</p>{% endif %}
</div>
{%- endmacro %}"""

@app.post('/directory/view')
def directory_view():
 status=request.form.get('status')
 sort=request.form.get('sort')
 operation=request.form.get('operation')
 if operation not in ('save','remove'): abort(400)
 try: case_records.change_directory_view(DB,session.get('username'),session.get('staff_version'),status,sort,save=operation=='save')
 except PermissionError: abort(403)
 except ValueError: abort(400)
 return redirect(url_for('home',status=status,sort=sort)+'#participants-panel')

HOME="""<h1>Guardian Pathways</h1><p>FICTIONAL SIMULATION ONLY — no real funds or government affiliation.</p><form method=post action=/logout><input type=hidden name=csrf value='{{session.csrf}}'><button>Sign out</button></form><nav class="guardian-jump" aria-label="Dashboard sections"><a href="#participants-panel">Participants</a><a href="#plans-panel">Payment plans</a><a href="#transactions-panel">Transactions</a><a href="#activity-panel">Activity</a></nav><section><h2>At a glance</h2><div class="guardian-overview"><div class="guardian-metric"><strong>{{cases|length}}</strong><span>Fictional cases shown</span></div><div class="guardian-metric"><strong>{{total|money}}</strong><span>Simulated outstanding balance</span></div></div><p class="guardian-overview-links"><a href=/finance>Financial overview</a> · <a href=/staff>Team management</a> · <a href=/staff/password>Change password</a> · <a href=/staff/mfa>Authenticator setup</a></p></section><section id="participants-panel" tabindex="-1" aria-labelledby="participants-heading"><h2 id="participants-heading">Participants</h2><form method=get action="/#participants-panel" role=search aria-label="Participant directory" class="guardian-search"><label for=participant-search>Search participants</label><input id=participant-search type=search name=q maxlength=100 aria-describedby=participant-search-help value="{{request.args.get('q','')|e}}" placeholder="Name, status, or case reference">{{ directory_filters(status_filter,sort_filter,view_statuses,view_sorts) }}<button>Search</button><a href="/#participants-panel" aria-label="Clear participant search">Clear</a></form>{{ directory_saved(saved_views,status_filter,sort_filter,view_statuses,view_sorts) }}<p id=participant-search-help class="guardian-search-help">Search fictional records by name, status, or case reference.</p><p class="guardian-search-results" role=status>{{cases|length}} matching fictional participant{% if cases|length != 1 %}s{% endif %}</p>{% for p in cases %}<article class="guardian-participant"><a href='/case/{{p.id}}'>{{p.name}}</a><span class="guardian-status">{{p.status}}</span><small>{{p.agreement}}</small></article>{% else %}<p role="status" class="guardian-empty">No matching fictional participants. Try another name, status, or case reference.</p>{% endfor %}{{ enroll_form(enrollment_error,enrollment_number,enrollment_status) }}</section><section id="plans-panel" tabindex="-1" aria-labelledby="plans-panel-heading"><h2 id="plans-panel-heading">Payment plans</h2>{% for o in obligations %}<article>Case {{o.case_id}} · {{o.category}} · {{o.balance|money}} remaining</article>{% endfor %}<form method=post action=/simulate><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=token value='{{token}}'><select aria-label=&quot;Obligation&quot; name=obligation>{% for o in obligations %}<option value={{o.id}}>Case {{o.case_id}} / {{o.category}}</option>{% endfor %}</select><input aria-label=&quot;Amount in cents&quot; type=number name=cents min=1 required><button>Add test payment</button></form></section><section id="transactions-panel" tabindex="-1" aria-labelledby="transactions-panel-heading"><h2 id="transactions-panel-heading">Transaction history</h2>{% for e in entries %}<article>Test payment #{{e.id}} · {{e.cents|money}} · {{e.created}} {% if e.cents>0 and e.id not in reversed_ids %}<form method=post action=/reverse><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=entry value='{{e.id}}'><input type=hidden name=token value='{{token}}-{{e.id}}'><button>Reverse</button></form>{% endif %}</article>{% endfor %}</section><section id="activity-panel" tabindex="-1" aria-labelledby="activity-panel-heading"><h2 id="activity-panel-heading">Activity log</h2>{% for a in audit %}<article>{{a.action}} · {{a.target}} · {{a.created}}</article>{% endfor %}</section>"""
@app.post('/simulate')
def simulate():
 try: ledger.record(DB,int(request.form['obligation']),int(request.form['cents']),request.form['token'])
 except (ValueError,KeyError): abort(400)
 return redirect('/finance' if session.get('role')=='finance_officer' else '/')
@app.post('/reverse')
def reverse():
 try:
  eid=int(request.form['entry'])
  with ledger.transaction(DB) as c: r=c.execute('SELECT * FROM entries WHERE id=?',(eid,)).fetchone()
  if not r: abort(400)
  ledger.record(DB,r['obligation'],-r['cents'],request.form['token'],eid)
 except (ValueError,KeyError): abort(400)
 return redirect('/finance' if session.get('role')=='finance_officer' else '/')
ENROLL_REVIEW="""<h1>Review fictional enrollment</h1>
<p>Step 2 of 2: Confirm the case details. No record has been created yet.</p>
<section class="guardian-review" aria-labelledby="review-details"><h2 id="review-details">Case details</h2>
<dl><div><dt>Fictional case number</dt><dd>{{number}}</dd></div>
<div><dt>Case reference</dt><dd>DEMO-{{'%06d'|format(number)}}</dd></div>
<div><dt>Initial case status</dt><dd>{{status}}</dd></div></dl>
<form method=post action=/enroll>
<input type=hidden name=csrf value="{{session.csrf}}"><input type=hidden name=review value="{{ticket}}">
<button name=operation value=confirm>Confirm fictional enrollment</button>
<button name=operation value=edit>Edit case details</button>
</form>
<a href="/#fictional-enrollment">Cancel enrollment</a>
</section>"""
ENROLL_REVIEW_TTL=600

def _enrollment_signer():
 return URLSafeTimedSerializer(app.secret_key,salt='guardian-fictional-enrollment-review-v1')

def _enrollment_binding():
 return hashlib.sha256(session['csrf'].encode()).hexdigest()

def _duplicate_enrollment(number,status):
 return home({'field':'number','message':'That fictional case number already exists. Choose a different number.'},number,status),409

@app.post('/enroll/review')
def enroll_review():
 raw_number=request.form.get('number','').strip()
 raw_status=request.form.get('status','')
 number=int(raw_number) if raw_number.isascii() and raw_number.isdecimal() and len(raw_number)<=6 else 0
 status=raw_status if raw_status in enrollment.STATUSES[:2] else 'Pending'
 if not 1<=number<=999999:
  return home({'field':'number','message':'Enter a whole test case number from 1 to 999999.'},'',status),400
 if raw_status!=status:
  return home({'field':'status','message':'Choose Pending or Active for the initial status.'},number,status),400
 with ledger.transaction(DB) as c:
  duplicate=c.execute('SELECT 1 FROM cases WHERE agreement=?',(f'DEMO-{number:06d}',)).fetchone()
 if duplicate: return _duplicate_enrollment(number,status)
 ticket=_enrollment_signer().dumps([number,status,_enrollment_binding()])
 return render_template_string(STYLE+ENROLL_REVIEW,number=number,status=status,ticket=ticket)

@app.post('/enroll')
def enroll():
 ticket=request.form.get('review','')
 operation=request.form.get('operation')
 if not ticket or len(ticket)>512 or operation not in ('edit','confirm'):
  return home({'field':'review','message':'Review the fictional case details before confirming.'}),400
 signer=_enrollment_signer()
 expired=False
 try:
  try: payload=signer.loads(ticket,max_age=ENROLL_REVIEW_TTL)
  except SignatureExpired:
   payload=signer.loads(ticket)
   expired=True
 except BadSignature:
  return home({'field':'review','message':'That review link could not be verified. Enter the case details again.'}),400
 if (not isinstance(payload,list) or len(payload)!=3 or type(payload[0]) is not int or not 1<=payload[0]<=999999
     or payload[1] not in enrollment.STATUSES[:2] or not isinstance(payload[2],str)
     or not hmac.compare_digest(payload[2].encode(),_enrollment_binding().encode())):
  return home({'field':'review','message':'That review belongs to another session. Enter the case details again.'}),400
 number,status,_=payload
 if expired:
  return home({'field':'review','message':'The review expired. Check the preserved details and review them again.'},number,status),409
 if operation=='edit': return home(None,number,status)
 try: enrollment.create(DB,number,status,actor=(session.get('username'),session.get('staff_version')))
 except PermissionError: abort(403)
 except enrollment.DuplicateEnrollment: return _duplicate_enrollment(number,status)
 return redirect('/#participants-panel')
@app.route('/case/<int:i>',methods=['GET','POST'])
def profile(i):
 if request.method=='POST':
  actor=(session.get('username'),session.get('staff_version'))
  expected=request.form.get('expected')
  try:
   if 'kind' in request.form:
    enrollment.mark(DB,i,request.form['kind'],actor=actor)
   else:
    if expected not in enrollment.STATUSES: abort(400)
    enrollment.update(DB,i,request.form.get('status'),expected=expected,actor=actor)
  except PermissionError: abort(403)
  except enrollment.StatusConflict:
   return show_profile(i,'Another session changed this case status. Review the current status before trying again.'),409
  except ValueError:
   return show_profile(i,'That change is not available. Check the current status and fictional requirements.'),400
  return redirect(f'/case/{i}#program-status')
 return show_profile(i)

def show_profile(i,status_error=None):
 with ledger.transaction(DB) as c:
  p=c.execute('SELECT * FROM cases WHERE id=?',(i,)).fetchone()
  if not p: abort(404)
  req=c.execute('SELECT * FROM requirements WHERE case_id=?',(i,)).fetchall()
  hist=c.execute('SELECT * FROM case_history WHERE case_id=? ORDER BY id DESC',(i,)).fetchall()
 return profile_page(p,req,hist,status_error=status_error)

def profile_page(p,req,hist,error=None,draft=None,status_error=None):
 try:
  state,saved_draft=case_records.view(DB,p['id'],session.get('username'),session.get('staff_version'))
  managers=case_records.assignment_options(DB,p['id'],session.get('username'),session.get('staff_version')) if session.get('role')=='admin' else None
 except PermissionError: abort(403)
 next_status,remaining=enrollment.status_guidance(p['status'],req)
 return render_template_string(STYLE+PROFILE+PROFILE_LABEL+PROFILE_ASSIGNMENTS,p=p,req=req,hist=hist,state=state,error=error,draft=draft,saved_draft=saved_draft,managers=managers,next_status=next_status,remaining=remaining,status_error=status_error)

@app.post('/case/<int:i>/label')
def profile_label(i):
 raw=request.form.get('version','')
 draft=request.form.get('label','')
 token=request.form.get('draft_token','')
 operation=request.form.get('operation','save')
 if not raw.isascii() or not raw.isdecimal() or len(raw)>18: abort(400)
 if token and (len(token)!=32 or any(ch not in '0123456789abcdef' for ch in token)): abort(400)
 if operation not in ('save','draft','discard'): abort(400)
 try:
  args=(DB,i,session.get('username'),session.get('staff_version'),int(raw),draft,token)
  if operation=='save': case_records.save(*args)
  else: case_records.update_draft(*args,discard=operation=='discard')
 except PermissionError: abort(403)
 except LookupError: abort(404)
 except (case_records.Conflict,case_records.DraftConflict,ValueError) as exc:
  with ledger.transaction(DB) as c:
   p=c.execute('SELECT * FROM cases WHERE id=?',(i,)).fetchone()
   if not p: abort(404)
   req=c.execute('SELECT * FROM requirements WHERE case_id=?',(i,)).fetchall()
   hist=c.execute('SELECT * FROM case_history WHERE case_id=? ORDER BY id DESC',(i,)).fetchall()
  conflict=isinstance(exc,(case_records.Conflict,case_records.DraftConflict))
  if isinstance(exc,case_records.DraftConflict):
   message='Your saved draft changed or expired. Nothing was replaced. Review it before trying again.'
  elif conflict:
   message='Someone saved another version. Review the current label before trying again.'
  else: message=str(exc)
  return profile_page(p,req,hist,error=message,draft=draft[:60]),409 if conflict else 400
 return redirect(f'/case/{i}#case-display-label')
PROFILE="""<a href='/'>Dashboard</a><h1>{{p.name}}</h1><p>FICTIONAL · {{p.agreement}} · {{p.status}}</p><section><h2>Participant portal access</h2>{% if state.editable %}<p><a href="/case/{{p.id}}/documents">Documents and reminders</a></p><p><a href="/case/{{p.id}}/checkins">Program check-ins</a></p><form method=post action='/case/{{p.id}}/credentials'><input type=hidden name=csrf value='{{session.csrf}}'><label class="guardian-field-label" for="demo-portal-password">New demo portal password</label><p id="demo-portal-password-help" class="guardian-field-help">Use 12 to 128 characters. Do not reuse a real password.</p><input id="demo-portal-password" aria-describedby="demo-portal-password-help" type=password name=password autocomplete=new-password minlength=12 maxlength=128 required><button>Set or reset demo password</button></form>{% else %}<p>Only administrators and assigned managers can manage demo portal access.</p>{% endif %}</section><section><h2>Program milestones</h2>{% for r in req %}{% if state.editable and not r.done and p.status=='Active' %}<form method=post><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=kind value='{{r.kind}}'><p>{{r.kind}} — Pending</p><button>Mark complete: {{r.kind}}</button></form>{% else %}<p>{{r.kind}} — {{'Complete' if r.done else 'Pending'}}</p>{% endif %}{% endfor %}</section><section id="program-status" aria-labelledby="program-status-heading"><h2 id="program-status-heading">Program status</h2>
<p id="current-program-status">Current fictional status: <strong>{{p.status}}</strong></p>
{% if status_error %}<p class="guardian-form-error" id="program-status-error" role="alert">{{status_error}}</p>{% endif %}
<p id="case-status-help">{% if not state.editable %}An administrator must assign you to change this fictional case.{% elif p.status=='Pending' %}Activate the case before marking fictional requirements complete.{% elif p.status=='Completed' %}This fictional case is complete. No further status changes are available.{% elif remaining %}Complete these fictional requirements before closing the case: {{remaining|join(', ')}}.{% else %}All fictional requirements are complete. You can now close the case.{% endif %}</p>
{% if state.editable %}<form method=post action="/case/{{p.id}}">
<input type=hidden name=csrf value="{{session.csrf}}"><input type=hidden name=expected value="{{p.status}}">
<label for="profile-case-status" class="guardian-field-label">Case status</label>
<select id="profile-case-status" name=status aria-describedby="case-status-help{% if status_error %} program-status-error{% endif %}"{% if status_error %} autofocus{% endif %}><option selected>{{p.status}}</option>{% if next_status %}<option{% if next_status=='Completed' and remaining %} disabled{% endif %}>{{next_status}}</option>{% endif %}</select>
{% if next_status %}<button>Update case status</button>{% endif %}
</form>{% endif %}</section><section><h2>Case activity</h2>{% for h in hist %}<p>{{h.status}} · {{h.created}}</p>{% endfor %}</section>"""
PROFILE_LABEL="""<section id="case-display-label" aria-labelledby="display-label-heading"><h2 id="display-label-heading">Fictional display label</h2>
<p id="saved-case-label">Current label: {{state.label or 'None set'}}</p>
{% if state.editable %}
{% set stale=(saved_draft and saved_draft.base_version!=state.version) %}
<form method=post action="/case/{{p.id}}/label" autocomplete="off">
<input type=hidden name=csrf value="{{session.csrf}}"><input type=hidden name=version value="{{state.version}}">
<input type=hidden name=draft_token value="{{saved_draft.token if saved_draft else ''}}">
{% if error or stale %}<p id="display-label-error" role="alert" class="guardian-form-error">{{error or 'This draft predates the current label. Compare both before saving.'}}</p>{% endif %}
{% if saved_draft %}<p id="display-label-draft">Private saved draft: {{saved_draft.label or '(empty label)'}}. It expires 24 hours after saving.</p>{% endif %}
<label for="case-label-input" class="guardian-field-label">Display label</label>
<p id="case-label-help" class="guardian-field-help">Use up to 60 characters of fictional text. A draft does not change the saved case label or reference.</p>
<input id="case-label-input" name=label maxlength=60 value="{{draft if draft is not none else (saved_draft.label if saved_draft else state.label)}}" aria-describedby="case-label-help{% if error or stale %} display-label-error{% endif %}{% if saved_draft %} display-label-draft{% endif %}"{% if error %} autofocus{% endif %}>
<button name=operation value=save>{{'Save reviewed label' if error or stale else 'Save display label'}}</button>
<button name=operation value=draft>Save private draft</button>
{% if saved_draft %}<button name=operation value=discard>Discard saved draft</button>{% endif %}
{% if error %}<a href="/case/{{p.id}}#case-display-label">Reload saved version</a>{% endif %}
</form>
{% else %}<p>Only administrators and assigned case managers can change this label.</p>{% endif %}</section>"""


@app.post('/case/<int:i>/assignment')
def profile_assignment(i):
 operation=request.form.get('operation')
 if operation not in ('grant','remove'): abort(400)
 try:
  case_records.assign(DB,i,session.get('username'),session.get('staff_version'),request.form.get('manager'),operation=='grant')
 except PermissionError: abort(403)
 except LookupError: abort(404)
 except ValueError: abort(400)
 return redirect(f'/case/{i}#case-assignments')

PROFILE_ASSIGNMENTS="""{% if managers is not none %}<section id="case-assignments" aria-labelledby="case-assignment-heading"><h2 id="case-assignment-heading">Fictional case assignments</h2>
<p>Assigning a case manager allows them to edit the display label, update program status and requirements, and manage demo portal access.</p>
{% for manager in managers %}
<article><p>{{manager.username}} · {{'Assigned' if manager.assigned else 'Not assigned'}}{% if manager.disabled %} · Disabled{% endif %}</p>
{% if manager.assigned or not manager.disabled %}
<form method=post action="/case/{{p.id}}/assignment">
<input type=hidden name=csrf value="{{session.csrf}}"><input type=hidden name=manager value="{{manager.username}}">
<button name=operation value="{{'remove' if manager.assigned else 'grant'}}">{{'Remove assignment for' if manager.assigned else 'Assign'}} {{manager.username}}</button>
</form>{% endif %}</article>
{% else %}<p>No fictional case managers yet.</p>{% endfor %}</section>{% endif %}"""

@app.get('/finance')
def financial_center():
 try:
  case_id=int(request.args['case']) if request.args.get('case') else None
  category=request.args.get('category') or None
  data=finance.report(DB,case_id,category)
  plan=None
  if request.args.get('installment'):
   oid=int(request.args['obligation'])
   if oid not in {r['id'] for r in data['rows']}: raise ValueError('Outside filter')
   plan=finance.projection(DB,oid,int(request.args['installment']))
 except (ValueError,KeyError): abort(400)
 return render_template_string(STYLE+FINANCE,data=data,plan=plan,case_id=case_id,category=category,token=secrets.token_hex(24),reversed_ids={e['reversal'] for e in data['entries']})
FINANCE="""<a href='/'>Dashboard</a> · <a href='/staff/password'>Change password</a><h1>Financial overview</h1><p>FICTIONAL SIMULATION ONLY — no actual funds or bank settlement.</p><form method=get>Case <input aria-label=&quot;Case number&quot; type=number name=case value='{{case_id or ""}}'><select aria-label=&quot;Category&quot; name=category><option value=''>All</option>{% for k in ['service','restricted'] %}<option {% if category==k %}selected{% endif %}>{{k}}</option>{% endfor %}</select><button>Filter</button></form>{% for k,t in data.totals.items() %}<section><h2>{{k}}</h2>Total assessed {{t.assessed|money}} · Recorded payments {{t.net|money}} · Remaining {{t.outstanding|money}}</section>{% endfor %}<section><h2>Payment plans</h2>{% for r in data.rows %}<article>{{r.name}} · {{r.category}} · {{r.outstanding|money}} remaining</article>{% endfor %}</section><section><h2>Payment schedule estimate</h2><form method=get><input type=hidden name=case value='{{case_id or ""}}'><input type=hidden name=category value='{{category or ""}}'><select aria-label=&quot;Obligation&quot; name=obligation>{% for r in data.rows %}<option value='{{r.id}}'>Obligation {{r.id}}</option>{% endfor %}</select><input aria-label=&quot;Installment amount in cents&quot; name=installment type=number min=1 required><button>Calculate</button></form>{% if plan %}<p>{{plan.count}} installments, final {{plan.final|money}}; projection only.</p>{% endif %}</section><section><h2>Add a test payment</h2><form method=post action=/simulate><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=token value='{{token}}'><select aria-label=&quot;Obligation&quot; name=obligation required>{% for r in data.rows %}<option value='{{r.id}}'>{{r.name}} · {{r.category}}</option>{% endfor %}</select><input aria-label=&quot;Amount in cents&quot; type=number name=cents min=1 required placeholder='Amount in cents'><button>Add test payment</button></form></section><section><h2>Transaction history</h2>{% for e in data.entries %}<article>SIM-{{e.id}} · {{e.cents|money}}{% if e.cents>0 and e.id not in reversed_ids %}<form method=post action=/reverse><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=entry value='{{e.id}}'><input type=hidden name=token value='{{token}}-{{e.id}}'><button>Reverse transaction</button></form>{% endif %}</article>{% endfor %}</section><section><h2>Record checks</h2>{% for issue in data.issues %}<p>{{issue}}</p>{% else %}<p>No selected ledger inconsistencies detected. Not bank reconciliation.</p>{% endfor %}</section>"""
@app.post('/case/<int:i>/credentials')
def credentials(i):
 try: accounts.provision(DB,i,request.form['password'],actor=(session.get('username'),session.get('staff_version')))
 except PermissionError: abort(403)
 except (ValueError,KeyError): abort(400)
 return redirect(f'/case/{i}')
@app.route('/participant/login',methods=['GET','POST'])
def participant_login():
 if request.method=='POST':
  try: i=int(request.form['case']); proof=accounts.authenticate(DB,i,request.form['password'])
  except (ValueError,KeyError,OverflowError): abort(403)
  if not proof: abort(403)
  session.clear(); session.update(participant=i,proof=proof,csrf=secrets.token_hex(32)); session.permanent=True; return redirect('/participant')
 session.setdefault('csrf',secrets.token_hex(32))
 return render_template_string(STYLE+"<h1>Fictional participant login</h1><form method=post><input type=hidden name=csrf value='{{session.csrf}}'><label class=\"guardian-field-label\" for=\"participant-login-case\">Case number</label><input id=\"participant-login-case\" type=number name=case inputmode=numeric min=1 required><label class=\"guardian-field-label\" for=\"participant-login-secret\">Password</label><input id=\"participant-login-secret\" type=password name=password autocomplete=current-password required><button>Sign in</button></form><a href=/login>Staff login</a>")
@app.get('/participant')
def participant_home():
 if not session.get('participant'): abort(403)
 try: data=accounts.snapshot(DB,session['participant'],session.get('proof'))
 except PermissionError: session.clear(); abort(403)
 return render_template_string(STYLE+PARTICIPANT,**data)
PARTICIPANT="""<h1>Guardian Pathways — Demo</h1><p>Fictional records and simulated payments only.</p><p><a href="/participant/documents">Documents and reminders</a></p><p><a href="/participant/checkins">Program check-ins</a></p><form method=post action=/logout><input type=hidden name=csrf value='{{session.csrf}}'><button>Sign out</button></form><section><h2>{{p.name}}</h2>{{p.agreement}} · {{p.status}}</section><section><h2>Program milestones</h2>{% for r in req %}<p>{{r.kind}} — {{'Complete' if r.done else 'Pending'}}</p>{% endfor %}</section><section><h2>Payment plan summary</h2>{% for o in obs %}<p>{{o.category}} · {{o.balance|money}} remaining</p>{% endfor %}</section><section><h2>Transaction history</h2>{% for e in entries %}<p>SIM-{{e.id}} · {{e.cents|money}} · {{e.created}}</p>{% endfor %}</section>"""

@app.route('/staff',methods=['GET','POST'])
def staff_admin():
 if request.method=='POST':
  try: staff.create(DB,request.form['username'],request.form['password'],request.form['role'],actor=session['username'])
  except (ValueError,KeyError,sqlite3.IntegrityError): abort(400)
  return redirect('/staff')
 people=staff.list_accounts(DB)
 return render_template_string(STYLE+"""<a href='/'>Dashboard</a><h1>Team management</h1><p>Fictional demo staff only.</p><section><h2>Create account</h2><form method=post><input type=hidden name=csrf value='{{session.csrf}}'><input aria-label=&quot;Username&quot; name=username placeholder=Username required><input aria-label=&quot;Password&quot; name=password type=password minlength=12 required><select aria-label=&quot;Staff role&quot; name=role><option value=case_manager>Case manager</option><option value=finance_officer>Finance officer</option><option value=admin>Administrator</option></select><button>Create</button></form></section><section>{% for p in people %}<article>{{p.username}} · {{p.role}} · {{'Disabled' if p.disabled else 'Active'}}{% if not p.disabled and p.username!=session.username %}<form method=post action=/staff/disable><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=username value='{{p.username}}'><button>Disable</button></form><form method=post action=/staff/reset><input type=hidden name=csrf value='{{session.csrf}}'><input type=hidden name=username value='{{p.username}}'><input aria-label=&quot;Password&quot; type=password name=password minlength=12 maxlength=128 required placeholder='New temporary password'><button>Reset password</button></form>{% endif %}</article>{% endfor %}</section>""",people=people)
@app.post('/staff/disable')
def staff_disable():
 try: staff.disable(DB,request.form['username'],session['username'])
 except (ValueError,KeyError): abort(400)
 return redirect('/staff')

@app.route('/staff/password',methods=['GET','POST'])
def staff_password():
 if request.method=='POST':
  try: staff.change_password(DB,session['username'],request.form['old_password'],request.form['new_password'])
  except (ValueError,KeyError,PermissionError): abort(400)
  session.clear()
  return redirect('/login')
 return render_template_string(STYLE+"""<a href='/'>Dashboard</a><h1>Change staff password</h1><p>Changing your password signs out all existing sessions.</p><form method=post><input type=hidden name=csrf value='{{session.csrf}}'><input aria-label=&quot;Current password&quot; type=password name=old_password placeholder='Current password' required><input aria-label=&quot;New password&quot; type=password name=new_password minlength=12 maxlength=128 placeholder='New password' required><button>Change password and sign out</button></form>""")
@app.post('/staff/reset')
def staff_reset():
 try: staff.reset_password(DB,request.form['username'],request.form['password'],session['username'])
 except (ValueError,KeyError): abort(400)
 if request.form['username']==session['username']:
  session.clear()
  return redirect('/login')
 return redirect('/staff')

@app.route('/login/mfa',methods=['GET','POST'])
def mfa_challenge():
 username=session.get('mfa_pending')
 version=session.get('mfa_version')
 if not username or not version or staff.validate(DB,username,version) is None: session.clear(); abort(403)
 if request.method=='POST':
  if staff.locked(DB,username) or not staff.consume_mfa(DB,username,request.form.get('code','')):
   staff.failure(DB,username)
   abort(403)
  role=staff.validate(DB,username,version)
  if not role: session.clear(); abort(403)
  staff.clear_failures(DB,username)
  session.clear(); session.update(staff=True,username=username,role=role,staff_version=version,csrf=secrets.token_hex(32)); session.permanent=True
  return redirect('/')
 return render_template_string(STYLE+"""<h1>Authenticator verification</h1><p>Enter the six-digit code from your authenticator app.</p><form method=post><input type=hidden name=csrf value='{{session.csrf}}'><input aria-label=&quot;Authenticator code&quot; name=code inputmode=numeric pattern='[0-9]{6}' maxlength=6 required autocomplete=one-time-code><button>Verify</button></form>""")
@app.route('/staff/mfa',methods=['GET','POST'])
def staff_mfa():
 if staff.mfa_required(DB,session['username']): return render_template_string(STYLE+"<h1>Authenticator enabled</h1><p>Two-step sign-in is active on this account.</p><a href='/'>Dashboard</a>")
 if request.method=='POST':
  nonce=session.get('mfa_enrollment')
  if not nonce: abort(400)
  try: staff.complete_mfa_enrollment(DB,session['username'],nonce,request.form.get('code',''))
  except ValueError: abort(400)
  session.clear()
  return redirect('/login')
 nonce=session.get('mfa_enrollment')
 secret=staff.pending_mfa_enrollment(DB,session['username'],nonce) if nonce else None
 if not secret:
  nonce,secret=staff.begin_mfa_enrollment(DB,session['username'])
  session['mfa_enrollment']=nonce
 return render_template_string(STYLE+"""<h1>Set up authenticator</h1><p>Keep this secret private. Add it manually to a TOTP authenticator application. The secret is shown only during enrollment.</p><section><code>{{secret}}</code></section><p>Account: {{username}} · Issuer: Guardian Pathways Demo · 30-second six-digit codes</p><form method=post><input type=hidden name=csrf value='{{session.csrf}}'><input aria-label=&quot;Authenticator code&quot; name=code pattern='[0-9]{6}' maxlength=6 required placeholder='Six-digit code'><button>Activate and sign out</button></form>""",secret=secret,username=session['username'])


document_views.setup(app, DB, STYLE)

checkins.setup(app, DB, STYLE)
