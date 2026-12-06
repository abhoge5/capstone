# NetPulse Hands-on 6 Evidence

This evidence was captured from the existing NetPulse API and dashboard. The API entry point is `app.netpulse_main:app`; `app.main:app` is the separate CommerceHub exercise.

- `pytest.txt`: complete backend test run.
- `swagger-registration.png`: Swagger registration response.
- `add-device-form.png` and `registration-success.png`: React registration form and result.
- `search.png`, `status-filter.png`, `type-filter.png`, `combined-filters.png`, and `clear-filters.png`: search and filter results.
- `npm-build.txt`: successful production build.
- `dashboard.png`: final dashboard.
- `browser-checks.txt`: real browser checks for registration, filters, persistence, mobile layout, and invalid IPv4 input.

The API requires a supplied `device_id`, name, type, and IPv4 address; status defaults to online. Duplicate device IDs return HTTP 409. Search matches names case-insensitively. The Vite proxy forwards requests to port 8000. Existing Uvicorn request logging is retained; this checkout did not contain X-Request-ID middleware.

The Swagger and React registration checks added three online devices to the existing database. The final dashboard shows 18 devices: 14 online and 4 offline. The reference totals may differ because the earlier checkout did not contain the original one-device database.

The SQLite database and environment files are not included.