"""Fictional program documents: no email, SMS, external AI or payment endpoints."""
from datetime import date
from io import BytesIO

from flask import Blueprint, abort, redirect, render_template_string, request, send_file, session, url_for

import document_workspace as docs
import ledger


BLUEPRINT = "document_demo"
PARTICIPANT_ENDPOINTS = frozenset({f"{BLUEPRINT}.{name}" for name in
    ("participant_documents", "participant_upload", "participant_download")})
UPLOAD_ENDPOINTS = frozenset({f"{BLUEPRINT}.staff_upload", f"{BLUEPRINT}.participant_upload"})
STAFF_ENDPOINTS = frozenset({f"{BLUEPRINT}.{name}" for name in
    ("staff_documents", "reminder_queue", "create_request", "review", "staff_upload", "staff_download")})

UI_STYLE = """<style>
div.workspace{max-width:62rem;margin:auto}.workspace label{display:block;font-weight:700;color:var(--ink)}
.workspace input[type=file]{width:100%;min-width:0}.workspace .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(20rem,100%),1fr));gap:16px}
.workspace .grid section{margin:0}.workspace .action{display:inline-block;padding:10px 0;min-height:44px}
.workspace .chip{display:inline-block;border:1px solid #7f96af;border-radius:999px;padding:3px 10px;color:var(--ink)}
.workspace .notice{border-left:4px solid var(--gold);padding:10px 14px;background:#14243a}
.workspace article h3{font-size:1.05rem;margin:0}.workspace nav{margin-bottom:12px}
.workspace .filters{display:flex;flex-wrap:wrap;gap:8px}
.workspace .filters a{display:inline-flex;align-items:center;min-height:44px;padding:8px 12px;border:1px solid #7f96af;border-radius:10px;text-decoration:none}
.workspace .filters a[aria-current=page]{border-color:var(--gold);color:#192235;background:var(--gold);font-weight:700}
.workspace .queue-meta{display:flex;gap:8px 13px;flex-wrap:wrap;align-items:center}
.workspace .sr-queue{position:absolute;width:1px;height:1px;padding:0;margin:-1px;clip-path:inset(50%);overflow:hidden;white-space:nowrap}.workspace .quiet-button{background:#0f1c30;border:1px solid #7f96af;color:var(--ink)}
</style>"""
PAGE = """
<div class="workspace">
<nav aria-label="Workspace"><a class="action" href="{{ back }}">← {{ back_label }}</a></nav>
<h1>{{ 'Documents and reminders' if participant else 'Participant workspace' }}</h1>
<p>{{ person.name }} · FICTIONAL DEMO. Do not upload real records or payment information.</p>
{% if problem %}<p class="notice" role="alert">{{ problem }}</p>{% endif %}
{% if saved %}<p class="notice" role="status">{{ saved }}</p>{% endif %}
{% if not participant %}
<div class="grid">
<section aria-labelledby="request-heading">
<h2 id="request-heading">Request a document</h2>
{% if person.status != 'Completed' %}
<form method="post" action="{{ url_for('.create_request',i=person.id) }}">
<input type="hidden" name="csrf" value="{{ session.csrf }}">
<label for="kind">Document type</label>
<select id="kind" name="kind">{% for k in kinds %}<option>{{ k }}</option>{% endfor %}</select>
<label for="title">Document title</label>
<input id="title" name="title" maxlength="80" required placeholder="Example: Sample orientation form">
<label for="due">Reminder date</label>
<input id="due" type="date" name="due_on" value="{{ today }}" min="{{ today }}" required>
<button>Create request and draft</button>
</form>
{% else %}<p>Completed participant records are read-only.</p>{% endif %}
</section>
<section aria-labelledby="queue-heading">
<h2 id="queue-heading">Secretary review queue</h2>
<p>Drafts use a fixed local template. There is no AI provider connected. Approval displays the reminder in this demo portal on or after its date; nothing is sent by text or email.</p>
{% for r in rows %}
<article id="review-{{ r.id }}">
<h3>{{ r.title }}</h3>
<p>{{ r.due_on }} · <span class="chip">{{ states[r.reminder] }}</span></p>
{% if r.reminder in ('draft', 'approved') %}
<p>Friendly reminder: please upload the requested demo document, “{{ r.title }}”.</p>
{% if person.status != 'Completed' %}
<form method="post" action="{{ url_for('.review',i=person.id,req=r.id) }}">
<input type="hidden" name="csrf" value="{{ session.csrf }}">
{% if r.reminder == 'draft' %}<button name="action" value="approve">Approve reminder</button>{% endif %}
<button name="action" value="dismiss">{{ 'Withdraw reminder' if r.reminder == 'approved' else 'Dismiss draft' }}</button>
</form>
{% endif %}
{% elif r.reminder == 'cancelled' %}<p>Document received. This reminder will not appear.</p>{% endif %}
</article>
{% else %}<p>No reminders yet. Request a document to start.</p>{% endfor %}
</section>
</div>
{% else %}
<section aria-labelledby="inbox-heading">
<h2 id="inbox-heading">Reminders</h2>
{% for r in notices %}<p>Friendly reminder: please upload the requested demo document, “{{ r.title }}”.</p>
{% else %}<p>You're all caught up. No active reminders.</p>{% endfor %}
</section>
{% endif %}
<section aria-labelledby="files-heading">
<h2 id="files-heading">Program documents</h2>
{% for r in rows %}
<article>
<h3>{{ r.title }}</h3>
<p>{{ r.kind }}{% if r.kind == 'Test invoice' %} · Practice only. Nothing to pay.{% endif %} ·
<span class="chip">{{ 'Received' if r.received else 'Waiting for file' }}</span></p>
{% if r.received %}
<a class="action" href="{{ url_for('.participant_download',req=r.id) if participant else url_for('.staff_download',i=person.id,req=r.id) }}">Download {{ r.title }}</a>
{% elif person.status != 'Completed' %}
<form method="post" enctype="multipart/form-data" action="{{ url_for('.participant_upload',req=r.id) if participant else url_for('.staff_upload',i=person.id,req=r.id) }}">
<input type="hidden" name="csrf" value="{{ session.csrf }}">
<label for="file-{{ r.id }}">File for {{ r.title }}</label>
<p id="hint-{{ r.id }}">Fictional PDF or UTF-8 text, up to 512 KB. Files cannot be replaced in this demo.</p>
<input id="file-{{ r.id }}" type="file" name="document" accept=".pdf,.txt" aria-describedby="hint-{{ r.id }}" required>
<button>Upload document</button>
</form>
{% endif %}
</article>
{% else %}<p>No documents requested yet.</p>{% endfor %}
</section>
</div>
"""
QUEUE = """
<div class="workspace">
<h1>Reminder queue</h1>
<p>Review document reminders across all fictional participants. Approved reminders only appear in the demo portal; nothing is sent by text or email.</p>
<nav class="filters" aria-label="Reminder status">
{% for s, label in labels.items() %}
<a href="{{ url_for('.reminder_queue',stage=s) }}"{% if stage == s %} aria-current="page"{% endif %}>{{ label }} ({{ counts[s] }})</a>
{% endfor %}
</nav>
{% if reviewed %}<p class="notice" role="status">Reminder updated.</p>{% endif %}
<section aria-labelledby="reminder-list">
<h2 id="reminder-list">{{ labels[stage] }}</h2>
{% for r in rows %}
<article>
<h3>{{ r.title }}</h3>
<p class="queue-meta"><span>{{ r.name }} · {{ r.agreement }}</span><span>Reminder date: {{ r.due_on }}</span>
<span class="chip">{{ 'Participant completed' if r.participant_status == 'Completed' and r.reminder in ('draft','approved') else states[r.reminder] }}</span></p>
{% if stage == 'review' %}
<p>Friendly reminder: please upload the requested demo document, “{{ r.title }}”.</p>
{% endif %}
<a class="action" href="{{ url_for('.staff_documents',i=r.case_id,_anchor='review-' ~ r.id) }}">Open participant workspace<span class="sr-queue"> for {{ r.name }}</span></a>
{% if stage != 'closed' %}
<form method="post" action="{{ url_for('.review',i=r.case_id,req=r.id) }}">
<input type="hidden" name="csrf" value="{{ session.csrf }}">
<input type="hidden" name="from_queue" value="{{ stage }}">
<input type="hidden" name="queue_page" value="{{ page }}">
{% if stage == 'review' %}<button name="action" value="approve" aria-label="Approve reminder for {{ r.title }}">Approve reminder</button>{% endif %}
<button class="quiet-button" name="action" value="dismiss">{{ 'Withdraw reminder' if stage == 'approved' else 'Dismiss draft' }}</button>
</form>
{% endif %}
</article>
{% else %}<p>{{ empty }}</p>{% endfor %}
</section>
{% if max_page > 1 %}
<nav class="filters" aria-label="Queue pages">
{% if page > 1 %}<a href="{{ url_for('.reminder_queue',stage=stage,page=page-1) }}">Previous page</a>{% endif %}
<p>Page {{ page }} of {{ max_page }}</p>
{% if page < max_page %}<a href="{{ url_for('.reminder_queue',stage=stage,page=page+1) }}">Next page</a>{% endif %}
</nav>
{% endif %}
</div>
"""

STATES = {"draft": "Needs review", "approved": "Approved for demo inbox",
          "dismissed": "Dismissed", "cancelled": "Cancelled"}


def setup(app, path, base_style):
    docs.initialize(path)
    bp = Blueprint(BLUEPRINT, __name__)

    def render(i, participant=False, problem=None, status=200):
        try:
            with ledger.transaction(path) as c:
                if participant:
                    docs.verify_participant(c, i, session.get("proof"))
                person = c.execute("SELECT id,name,status FROM cases WHERE id=?", (i,)).fetchone()
                if person is None:
                    abort(404)
                rows = docs.list_requests(c, i)
        except PermissionError:
            session.clear()
            abort(403)
        today = date.today().isoformat()
        notices = [r for r in rows if person["status"] != "Completed" and
                   r["reminder"] == "approved" and r["due_on"] <= today and not r["received"]]
        saved = {"created": "Document request created.", "reviewed": "Reminder updated.",
                 "received": "Fictional document received."}.get(request.args.get("saved"))
        return render_template_string(base_style + UI_STYLE + PAGE, person=person, rows=rows,
            notices=notices, participant=participant, today=today, kinds=docs.KINDS, states=STATES,
            saved=saved if problem is None else None, problem=problem,
            back='/participant' if participant else url_for('profile', i=i),
            back_label="Participant home" if participant else "Participant profile"), status

    def error(i, exc, participant=False):
        if isinstance(exc, LookupError):
            abort(404)
        if isinstance(exc, PermissionError):
            session.clear()
            abort(403)
        return render(i, participant, str(exc), 409 if isinstance(exc, docs.Conflict) else 400)

    def queue_page(raw):
        if not raw or not raw.isascii() or not raw.isdecimal() or len(raw)>7 or int(raw)<1:
            abort(400)
        return int(raw)

    @bp.get("/reminders")
    def reminder_queue():
        stage=request.args.get("stage","review")
        if stage not in docs.QUEUE_STATES:
            abort(400)
        with ledger.transaction(path) as c:
            rows,counts,page,max_page=docs.reminder_queue(c,stage,queue_page(request.args.get("page","1")))
        labels={"review":"Needs review","approved":"Approved","closed":"Closed"}
        empty={"review":"No reminders need review.","approved":"No reminders are approved.",
               "closed":"No reminders have been dismissed or completed."}
        return render_template_string(base_style+UI_STYLE+QUEUE,rows=rows,counts=counts,
            page=page,max_page=max_page,stage=stage,labels=labels,states=STATES,
            empty=empty[stage],reviewed=request.args.get("saved")=="reviewed")

    @bp.get("/case/<int:i>/documents")
    def staff_documents(i):
        return render(i)

    @bp.get("/participant/documents")
    def participant_documents():
        return render(session["participant"], True)

    @bp.post("/case/<int:i>/documents/request")
    def create_request(i):
        try:
            docs.create(path, i, request.form.get("kind", ""), request.form.get("title", ""),
                        request.form.get("due_on", ""))
        except (LookupError, ValueError) as exc:
            return error(i, exc)
        return redirect(url_for(".staff_documents", i=i, saved="created"), 303)

    @bp.post("/case/<int:i>/documents/<int:req>/review")
    def review(i, req):
        stage=request.form.get("from_queue","")
        page=queue_page(request.form.get("queue_page","1")) if stage in ("review","approved") else None
        try:
            docs.review(path, i, req, request.form.get("action", ""))
        except (LookupError, ValueError) as exc:
            return error(i, exc)
        if page is not None:
            return redirect(url_for(".reminder_queue", stage=stage, page=page, saved="reviewed"), 303)
        return redirect(url_for(".staff_documents", i=i, saved="reviewed"), 303)

    def save(i, req, participant):
        try:
            item = request.files.get("document")
            if item is None or not item.filename:
                raise ValueError("Choose a fictional document to upload.")
            docs.upload(path, i, req, item.stream.read(docs.MAX_FILE + 1), item.filename,
                        proof=session.get("proof"), participant=participant)
        except (LookupError, ValueError, PermissionError) as exc:
            return error(i, exc, participant)
        return redirect(url_for(".participant_documents", saved="received") if participant else
                        url_for(".staff_documents", i=i, saved="received"), 303)

    @bp.post("/case/<int:i>/documents/<int:req>/upload")
    def staff_upload(i, req):
        return save(i, req, False)

    @bp.post("/participant/documents/<int:req>/upload")
    def participant_upload(req):
        return save(session["participant"], req, True)

    def download(i, req, participant):
        try:
            with ledger.transaction(path) as c:
                if participant:
                    docs.verify_participant(c, i, session.get("proof"))
                docs.scoped_request(c, i, req)
                item = c.execute("SELECT mime,payload FROM demo_document_uploads WHERE request_id=?", (req,)).fetchone()
                if item is None:
                    abort(404)
        except (LookupError, PermissionError) as exc:
            return error(i, exc, participant)
        extension = "pdf" if item["mime"] == "application/pdf" else "txt"
        return send_file(BytesIO(item["payload"]), mimetype="application/octet-stream", as_attachment=True,
                         download_name=f"fictional-document-{req}.{extension}", conditional=False)

    @bp.get("/case/<int:i>/documents/<int:req>/file")
    def staff_download(i, req):
        return download(i, req, False)

    @bp.get("/participant/documents/<int:req>/file")
    def participant_download(req):
        return download(session["participant"], req, True)

    app.register_blueprint(bp)
