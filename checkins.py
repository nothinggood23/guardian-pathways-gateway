"""Fixed-choice check-ins for the isolated fictional Gateway only."""
from flask import Blueprint, abort, redirect, render_template_string, request, session, url_for

import ledger
from case_records import require_case_assignment
from document_workspace import verify_participant
from enrollment import REQUIREMENTS


PARTICIPANT = frozenset({"demo_checkins.participant"})
STAFF = frozenset({"demo_checkins.staff"})
ENDPOINTS = PARTICIPANT | STAFF
MILESTONES = dict(zip(("orientation", "education", "review"), REQUIREMENTS, strict=True))
STATES = {"submitted": "Awaiting staff review", "acknowledged": "Acknowledged", "returned": "Ready to retry"}
ACTIONS = {"acknowledge": "acknowledged", "return": "returned"}


def initialize(path):
    with ledger.transaction(path) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS fictional_checkins (
            case_id INTEGER NOT NULL REFERENCES cases(id),
            milestone TEXT NOT NULL CHECK(milestone IN ('orientation','education','review')),
            state TEXT NOT NULL CHECK(state IN ('submitted','acknowledged','returned')),
            version INTEGER NOT NULL CHECK(version > 0),
            PRIMARY KEY(case_id,milestone))""")


def case_and_rows(db, case_id):
    case = db.execute("SELECT name,status FROM cases WHERE id=?", (case_id,)).fetchone()
    if case is None:
        abort(404)
    rows = {r["milestone"]: r for r in db.execute(
        "SELECT milestone,state,version FROM fictional_checkins WHERE case_id=?", (case_id,))}
    return case, rows


PAGE = """
<nav aria-label="Check-in workspace"><a href="{{back}}">{{back_label}}</a></nav>
<h1>Fictional program check-ins</h1>
<p>{{case.name}} · {{case.status}}</p>
<p>Practice only. A check-in is not an attendance record, requirement completion, or official decision. No personal information is collected or sent.</p>
{% if error %}<p role="alert">{{error}}</p>{% elif saved %}<p role="status">Check-in updated.</p>{% endif %}
{% if case.status != 'Active' %}<p>Check-ins are read-only while this fictional case is {{case.status|lower}}.</p>{% endif %}
<section aria-labelledby="checkins-heading">
<h2 id="checkins-heading">Program check-ins</h2>
{% for key,label in milestones.items() %}
{% set row=rows.get(key) %}
<article>
<h3>{{label}}</h3>
<p>{{states[row.state] if row else 'Not submitted'}}</p>
{% if case.status == 'Active' %}
{% if is_participant and (not row or row.state == 'returned') %}
<form method="post" action="{{action_url}}">
<input type="hidden" name="csrf" value="{{session.csrf}}">
<input type="hidden" name="milestone" value="{{key}}">
<input type="hidden" name="version" value="{{row.version if row else 0}}">
<button name="action" value="submit">Submit {{label|lower}} check-in</button>
</form>
{% elif not is_participant and row and row.state == 'submitted' %}
<form method="post" action="{{action_url}}">
<input type="hidden" name="csrf" value="{{session.csrf}}">
<input type="hidden" name="milestone" value="{{key}}">
<input type="hidden" name="version" value="{{row.version}}">
<button name="action" value="acknowledge">Acknowledge {{label|lower}} check-in</button>
<button name="action" value="return">Return {{label|lower}} for retry</button>
</form>
{% endif %}
{% endif %}
</article>
{% endfor %}
</section>
"""


def setup(app, path, style):
    initialize(path)
    bp = Blueprint("demo_checkins", __name__)

    def serve(case_id, is_participant):
        action_url = url_for(".participant") if is_participant else url_for(".staff", case_id=case_id)

        def authorize(db):
            if is_participant:
                try:
                    verify_participant(db, case_id, session.get("proof"))
                except PermissionError:
                    session.clear()
                    abort(403)
            else:
                try:
                    require_case_assignment(db, case_id, (session.get("username"), session.get("staff_version")))
                except PermissionError:
                    abort(403)

        error = None
        status = 200
        with ledger.transaction(path) as db:
            authorize(db)
            case, rows = case_and_rows(db, case_id)
            if request.method == "POST":
                form = request.form
                if set(form) != {"csrf", "milestone", "version", "action"} or any(len(form.getlist(k)) != 1 for k in form):
                    abort(400)
                key, raw, verb = form["milestone"], form["version"], form["action"]
                if key not in MILESTONES or not raw.isascii() or not raw.isdecimal() or len(raw)>8:
                    abort(400)
                version = int(raw)
                if verb not in ({"submit"} if is_participant else ACTIONS):
                    abort(400)
                row = rows.get(key)
                state, current = (row["state"], row["version"]) if row else (None,0)
                target = "submitted" if is_participant else ACTIONS[verb]
                allowed = state in (None,"returned") if is_participant else state == "submitted"
                if case["status"] != "Active":
                    error = "This fictional case is not open for check-ins."
                    status = 409
                elif target == state and version + 1 == current:
                    # Exact retry: no new record or audit entry.
                    return redirect(action_url + "?saved=1", 303)
                elif version != current or not allowed:
                    error = "This check-in changed. Review the current state before trying again."
                    status = 409
                else:
                    db.execute("""INSERT INTO fictional_checkins(case_id,milestone,state,version)
                        VALUES(?,?,?,?) ON CONFLICT(case_id,milestone) DO UPDATE SET
                        state=excluded.state,version=excluded.version""",(case_id,key,target,current+1))
                    db.execute("INSERT INTO audit(action,target) VALUES(?,?)",
                        (f"fictional check-in {key} {target}",case_id))
                    return redirect(action_url + "?saved=1", 303)
        return render_template_string(style + PAGE, case=case, rows=rows,
            milestones=MILESTONES, states=STATES, error=error,
            saved=not error and request.args.get("saved") == "1", is_participant=is_participant,
            action_url=action_url, back="/participant" if is_participant else url_for("profile",i=case_id),
            back_label="Participant home" if is_participant else "Participant profile"), status

    @bp.route("/participant/checkins", methods=("GET","POST"))
    def participant():
        return serve(session["participant"], True)

    @bp.route("/case/<int:case_id>/checkins", methods=("GET","POST"))
    def staff(case_id):
        return serve(case_id, False)

    app.register_blueprint(bp)
