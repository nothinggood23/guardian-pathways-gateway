# Demo deployment and acceptance runbook

Guardian Pathways Gateway is a **fictional demonstration only**. Do not enter actual participant details, payment credentials, protected records, or real probation information. No government affiliation or real payment processing is provided.

## Environment

- Python 3.12; install pinned dependencies from `requirements.txt`.
- Generate a random, private `SECRET_KEY` (at least 32 random bytes) and a strong administrator password. Supply a Werkzeug-compatible `ADMIN_PASSWORD_HASH`; do not commit credentials.
- `DATABASE` must point to a writable, persistent SQLite file; make backups and restrict access to the application user.
- Keep `HTTPS=1` for HTTPS deployment. The application should run behind a properly configured TLS reverse proxy. Never expose it directly to the internet as a production service.
- Single Gunicorn worker is intentional for the SQLite demonstration. No multi-instance scaling is supported.

## Local demo with Docker

```sh
docker build -t guardian-demo .
docker run --rm -p 127.0.0.1:8000:8000 \
  -v guardian-demo-data:/data \
  -e SECRET_KEY='REPLACE_WITH_LONG_RANDOM_SECRET' \
  -e ADMIN_USERNAME=admin \
  -e ADMIN_PASSWORD_HASH='REPLACE_WITH_GENERATED_WERKZEUG_HASH' \
  -e HTTPS=0 guardian-demo
```

For local HTTP testing only, `HTTPS=0` permits the session cookie to work without TLS. Never use this setting for an internet-accessible deployment.

## Verification checklist

1. Run `python -m unittest discover -v` and require zero failures.
2. Build the Docker image; run the container and check `GET /health` returns `{"status":"ok"}`.
3. Confirm anonymous `GET /` returns HTTP 401.
4. Sign in as an administrator; create separate case-manager and finance-officer identities.
5. Confirm case managers cannot access `/finance`, and finance officers cannot access case-management pages.
6. Confirm staff password changes invalidate old sessions.
7. Enroll a staff authenticator; confirm password alone cannot open the dashboard and a code cannot be replayed.
8. Create only fictional cases, update requirements, record and reverse simulated entries, and confirm reports and audit history.
9. Test the UI at narrow mobile and desktop widths in a real browser. Automated HTTP tests do not replace visual and accessibility testing.

## Known blockers for real-world use

No production identity provider, mandatory MFA, secure MFA recovery, application-level encryption for authenticator secrets, network-level rate limiting, formal database migration framework, operator-led disaster recovery rehearsal (automated disposable SQLite backup/restore has passed), penetration test, or regulatory/privacy review. Do not treat a passing CI build as production authorization.

## Disposable-data backup and rollback rehearsal

For the fictional local demo only, stop the application before restoring a database. Never overwrite a live database while Gunicorn or another process has it open.

1. Create a fresh Docker volume or a dedicated disposable SQLite database. Do not use real records.
2. Start the demo and create a fictional case; verify it is visible. Stop the demo.
3. Make a consistent backup using SQLite's online backup API (or `sqlite3 .backup`), not an uncoordinated copy of a live WAL database.
4. Run `python backup_restore_drill.py /path/to/disposable.sqlite`. It checks integrity and verifies a separate restored copy matches the source records.
5. To rehearse rollback, preserve the current disposable database, replace it while the app is stopped with the verified backup, restart the same app version, and confirm fictional case, audit history, and health endpoint.
6. For a failed new release, stop the container, restore the previous tested image and its matching database backup, then repeat the smoke and role-permission checks. Keep the failed database copy for diagnosis.

**Important:** The automated drill proves SQLite snapshot/restore consistency for fictional CI data, not operator recovery time, host-level disaster recovery, production backups, schema migration reversibility, or multi-instance deployment.

## Verified automated recovery evidence

GitHub Actions [run #90](https://github.com/nothinggood23/guardian-pathways-gateway/actions/runs/50035102179) passed unit tests, Docker build and HTTP smoke test, desktop/mobile Chromium checks, and a disposable SQLite backup/restore integrity comparison. This is **not** evidence of a separate-host installation, operator rollback, or real-world recovery readiness. Those checks require a separate environment and remain open.
