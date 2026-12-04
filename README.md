# NetPulse

Run the NetPulse API from the workspace root with:

```sh
.venv/bin/python -m uvicorn app.netpulse_main:app --port 8001
```

Open http://127.0.0.1:8001/docs. Devices and alerts are stored in `netpulse.db` in the project root and survive application restarts. The database is local lab data and is ignored by Git. The probe is a simulated wait and does not contact devices or change their state.

Run the tests with `.venv/bin/python -m pytest -q`, the asynchronous demonstration with `.venv/bin/python -m examples.async_probe_demo`, and the temporary SQLite CRUD demonstration with `.venv/bin/python -m examples.sqlite_crud_demo`. Tests and the CRUD demonstration use isolated temporary databases, not `netpulse.db`.

Uvicorn is the ASGI server and FastAPI is the ASGI application. ASGI supports asynchronous endpoints such as the simulated probe; its synchronous database lookup is run in a worker thread. WSGI is the older synchronous interface and does not natively support the same asynchronous request handling.

The separate `app.main:app` entry point is the existing CommerceHub exercise; it is not required by NetPulse.