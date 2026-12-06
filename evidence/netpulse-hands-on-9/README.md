# NetPulse Hands-on 9 Evidence

The NetPulse API uses `app.netpulse_main:app`; `app.main:app` is a separate exercise. Before the schema change, an online SQLite backup was created at `netpulse.db.hands-on-9-pre-auth.bak` in the project root (18 devices, 4 alerts; integrity check passed). Do not submit the database, backups, `.env`, passwords, hashes, or tokens.

Baseline: 34 backend tests passed and the React production build succeeded.

- `login.png`: empty login screen, with no passwords or tokens.
- `admin-dashboard.png` and `viewer-dashboard.png`: role-specific views against a temporary isolated SQLite copy. The viewer screenshot includes an isolated test device and alert created during verification; they were not written to the live database.
- `isolated-browser-checks.txt`: actual isolated user-seed runs, safe usernames/roles, 401/403 response bodies, admin write checks, browser session behavior, and mobile dimensions. Temporary passwords and tokens were never captured.
- `live-checks.txt`: live database integrity/counts and unauthenticated response status, without secrets.
- `pytest.txt` and `npm-build.txt`: final full backend suite and production build.
- `git-diff-check.txt`: final whitespace check.

The live database currently requires locally configured demo passwords before the user seed can be run. Set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` privately in the ignored `.env`, then run `.venv/bin/python -m scripts.seed_users` twice from the project root. Do not send passwords in chat. The seed does not overwrite existing users.

The lab uses local HTTP and does not implement MFA, refresh tokens, token revocation, password reset, or production rate limiting. Production deployment requires HTTPS and managed secrets.