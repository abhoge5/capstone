# NetPulse Hands-on 5 Evidence

This checkout did not contain a frontend or an existing `netpulse.db`. The database was initialized by the seed script; no original device was present to preserve. NetPulse uses `app.netpulse_main:app`, while `app.main:app` is the separate CommerceHub exercise.

- `seed-first.txt` and `seed-second.txt`: consecutive seed runs against the project database.
- `pytest.txt`: full isolated backend test run.
- `npm-build.txt`: production frontend build.
- `swagger-devices.png` and `swagger-offline.png`: Swagger device listing and filtered listing.
- `dashboard.png`: populated React dashboard.

The local database and any environment files are not included in this folder.

The dashboard was refreshed against the live API and showed 15 total, 11 online, and 4 offline devices. The proxied `GET /devices` returned HTTP 200; Swagger's offline filter returned four devices. An isolated test verifies that seeding preserves a pre-existing device. This checkout did not contain X-Request-ID middleware; the existing Uvicorn request logging was left intact.