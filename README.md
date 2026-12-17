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

## Staff security

Individual staff accounts and RBAC are implemented. Staff login attempts are limited to five failures per username within a 15-minute window, followed by a 15-minute lockout. MFA, network-level rate limiting, migrations, and production deployment hardening remain outstanding.

## Staff password management

Authenticated staff can change their password at `/staff/password`. Administrators can reset another active staff member's password from `/staff`. Both operations rotate the stored session version to invalidate existing logins and record an audit event. Administrators must deliver temporary passwords securely outside the demo application. These controls are **not** a substitute for MFA, managed identity, account recovery verification, or production security review.

## Optional staff authenticator (TOTP)

Staff can visit `/staff/mfa` after login, enter the displayed 32-character Base32 secret into a compatible authenticator app, and confirm a six-digit code. Enabling MFA revokes prior sessions. Subsequent logins require password plus authenticator code. Repeated incorrect codes use the staff lockout counter.

**Limitations:** MFA is currently opt-in rather than enforced. Secrets are stored in the local SQLite database without application-level encryption. No recovery codes, administrator recovery workflow, trusted-device controls, or production identity provider are provided. Protect database backups and do not use this prototype for real participant records.
