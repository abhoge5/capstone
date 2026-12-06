# NetPulse

Install the Python dependencies and run the NetPulse API from the workspace root with:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/seed_devices.py
.venv/bin/python -m uvicorn app.netpulse_main:app --port 8000
```

Open http://127.0.0.1:8000/docs. Devices and alerts are stored in `netpulse.db` in the project root and survive application restarts. The database is local lab data and is ignored by Git. The seed skips existing names or IP addresses and does not change existing records. The probe is a simulated wait and does not contact devices or change their state.

In a second terminal, start the dashboard:

```sh
cd frontend
npm install
npm run build
npm run dev
```

Open the Vite URL printed in the terminal. The Vite proxy forwards `/devices` and `/analytics` to the NetPulse API on port 8000. Installing frontend dependencies also provides local Swagger UI assets; without them, Swagger uses FastAPI's default CDN assets. Restart the backend after installing frontend dependencies to use the local assets.

The dashboard also reads `/analytics/devices` for device distribution and alert insights. Alert totals include all alert rows; per-device counts and latest alerts include only alerts associated with an existing device. Latest alerts show the newest event per device, using alert ID to break timestamp ties.

To demonstrate repeatable alerts, run `.venv/bin/python scripts/seed_alerts.py` from the project root. Each run first creates an ignored online SQLite backup beside `netpulse.db`, then inserts only missing marked demo alerts. Run `.venv/bin/python scripts/seed_alerts.py --cleanup` to back up the database and remove only those exact demo alerts. Neither command changes devices or unrelated alerts.

Use Add Device to register a device with a unique ID, name, type, and IPv4 address. New devices default to online. Search by name and combine status and type filters above the inventory; summary cards always reflect the full inventory. Clear Filters restores all rows.

`GET /devices` supports `status`, `device_type`, case-insensitive name `search`, `limit` (1-100), and nonnegative `offset`. Results are sorted by ID; with an offset but no limit, the page size is 20. Without either pagination parameter, all matching devices are returned.

Run the tests with `.venv/bin/python -m pytest -q`, the asynchronous demonstration with `.venv/bin/python -m examples.async_probe_demo`, and the temporary SQLite CRUD demonstration with `.venv/bin/python -m examples.sqlite_crud_demo`. Tests and the CRUD demonstration use isolated temporary databases, not `netpulse.db`.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports asynchronous endpoints such as the simulated probe; its synchronous database lookup is run in a worker thread. WSGI is the older synchronous interface and does not natively support the same asynchronous request handling.

The separate `app.main:app` entry point is the existing CommerceHub exercise; it is not required by NetPulse.