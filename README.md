# Guardian Pathways Gateway — Fictional Demonstration

A Flask/SQLite prototype for fictional enrollment, participant dashboards, simulated financial entries, and read-only financial reporting. **Not a court or government service. No live payments, real participant records, or production credentials.**

## Running locally

Python 3.12:

```bash
python -m pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export ADMIN_PASSWORD_HASH="$(python -c 'from werkzeug.security import generate_password_hash; print(generate_password_hash("replace-this-demo-password"))')"
export HTTPS=0
python -m flask --app app run
```

For public HTTPS deployment, use `HTTPS=1` and an HTTPS reverse proxy; this prototype is not production hardened.

## Tests

```bash
python -m unittest discover -v
docker build -t guardian-demo .
```

GitHub Actions workflow: [Verify demo application](../../actions/workflows/verify.yml). Trigger **Run workflow** manually; GitHub App-created commits may not automatically start workflows.

## Notes

The repository import preserves the v2.5 backend modules and regression tests. `app.py` has been consolidated for repository import and **requires HTTP/runtime verification**. The shared staff login is a prototype; individual staff identities, RBAC, rate limiting, MFA, migrations, and deployment hardening are not yet implemented.
