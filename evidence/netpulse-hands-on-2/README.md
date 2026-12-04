# NetPulse Hands-on 2 Evidence

NetPulse Hands-on 1 source was recovered from VS Code local history and restored alongside the existing CommerceHub files. The NetPulse entry point is `app.netpulse_main:app`.

## Captured

- `swagger-endpoints.png`: Swagger listing all eight operations, including summary and probe.
- `router-created.png` and `switch-created.png`: successful device registrations.
- `summary-online.png` and `summary-offline.png`: summaries before and after the router went offline.
- `router-offline.png`, `one-alert.png`, and `probe.png`: offline transition, one alert after two identical updates, and simulated probe.
- `pytest-output.txt`: actual output from the complete test suite, with 18 passing tests.
- `async-probe-output.txt`: actual output from the sequential and concurrent probe demo.
- `baseline/`: source snapshot before Hands-on 2. A recovered annotation error was fixed before taking the snapshot.

The live API also returned 409 for a duplicate device, 404 for an unknown device, and 422 for invalid status. Device and alert storage was verified to reset after restarting the server; see the project `README.md`.

## Still Needed

- Capture terminal screenshots of the pytest and async demo output. The text files above contain the actual output, but are not terminal screenshots.
- The recovered Hands-on 1 baseline was committed as `d0ad925`; Hands-on 2 and Hands-on 3 changes follow in a later commit.