# NetPulse

Install the Python dependencies and run the NetPulse API from the workspace root with:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m scripts.setup_local_secret
.venv/bin/python -m uvicorn app.netpulse_main:app --port 8001
```

The setup command generates a random signing secret in the ignored `.env` only when one is absent; existing secrets are not replaced. Do not copy the placeholder signing key into a deployment. Keep the local secret stable between restarts and never commit or share it.

Open http://127.0.0.1:8001/docs. Devices and alerts are stored in `netpulse.db` in the project root and survive application restarts. The database is local lab data and is ignored by Git. The probe is a simulated, read-only wait and does not contact devices or change their state. The optional `.venv/bin/python scripts/seed_devices.py` skips existing names or IP addresses and does not change existing records.

After the backend has initialized the users table, set `DEMO_ADMIN_PASSWORD` and `DEMO_VIEWER_PASSWORD` privately in the existing ignored `.env` file. Use strong passwords of at least 12 characters and do not send them in chat or commit them. Then run the following command twice from the project root:

```sh
.venv/bin/python -m scripts.seed_users
```

The script creates active `admin` and `viewer` users only if those usernames are missing; it never replaces existing users or passwords. Verify any pre-existing account's role separately. Login uses those locally configured passwords.

In a second terminal, start the dashboard:

```sh
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed in the terminal. The Vite proxy forwards `/auth`, `/devices`, and `/analytics` to the NetPulse API on port 8001. Installing frontend dependencies also provides local Swagger UI assets; without them, Swagger uses FastAPI's default CDN assets. Restart the backend after installing frontend dependencies to use the local assets.

`POST /auth/login` returns an HS256 bearer token expiring after 30 minutes; `GET /auth/me` returns the active user's safe profile. Passwords are one-way Argon2 hashes, whereas JWT signing verifies token integrity and is not password hashing. Devices, alerts, probes, and analytics require a token. Admins can register devices and update status; viewers can only read. Health, login, and API documentation remain public. The frontend keeps the token in memory only, so logout or a browser refresh requires login again.

The local configuration is for a lab: HTTP provides no transport encryption. HTTPS, deployment secret management, MFA, refresh tokens, token revocation, password reset and production rate limiting are not implemented. Disabling a user or changing their role takes effect on the next request, but logout alone does not revoke an already issued token.

The dashboard also reads `/analytics/devices` for device distribution and alert insights. Alert totals include all alert rows; per-device counts and latest alerts include only alerts associated with an existing device. Latest alerts show the newest event per device, using alert ID to break timestamp ties.

To demonstrate repeatable alerts, run `.venv/bin/python scripts/seed_alerts.py` from the project root. Each run first creates an ignored online SQLite backup beside `netpulse.db`, then inserts only missing marked demo alerts. Run `.venv/bin/python scripts/seed_alerts.py --cleanup` to back up the database and remove only those exact demo alerts. Neither command changes devices or unrelated alerts.

Use Add Device to register a device with a unique ID, name, type, and IPv4 address. New devices default to online. Search by name and combine status and type filters above the inventory; summary cards always reflect the full inventory. Clear Filters restores all rows.

`GET /devices` supports `status`, `device_type`, case-insensitive name `search`, `limit` (1-100), and nonnegative `offset`. Results are sorted by ID; with an offset but no limit, the page size is 20. Without either pagination parameter, all matching devices are returned.

Run the tests with `.venv/bin/python -m pytest -q`, the asynchronous demonstration with `.venv/bin/python -m examples.async_probe_demo`, and the temporary SQLite CRUD demonstration with `.venv/bin/python -m examples.sqlite_crud_demo`. Tests and the CRUD demonstration use isolated temporary databases, not `netpulse.db`.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports asynchronous endpoints such as the simulated probe; its synchronous database lookup is run in a worker thread. WSGI is the older synchronous interface and does not natively support the same asynchronous request handling.

The separate `app.main:app` entry point is the existing CommerceHub exercise; it is not required by NetPulse.