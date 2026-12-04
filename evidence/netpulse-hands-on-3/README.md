# NetPulse Hands-on 3 Evidence

- `swagger-endpoints.png`: original endpoints plus summary and simulated probe.
- `router-created.png`, `switch-created.png`, and `summary-online.png`: two registered devices and the initial summary.
- `router-offline.png` and `one-alert.png`: status update and exactly one alert after the update was repeated.
- `probe.png`: simulated probe response.
- `devices-after-restart.png`, `alerts-after-restart.png`, and `summary-after-restart.png`: records persisted after restarting Uvicorn.
- `pytest-output.png` and `pytest-and-isolation-output.txt`: screenshot and actual captured test output; 21 tests passed, and the live database was unchanged.
- `crud-demo-output.txt`: create, read, update, and delete against a temporary database.
- `hands-on-2-baseline.tar.gz`: source snapshot from before the SQLite refactor, without the live database.
- `git-commits.txt` and `git-commits.png`: actual Git log output showing the baseline and Hands-on 3 commits.

The project README explains Uvicorn, FastAPI, ASGI, WSGI, and persistence. The live `netpulse.db` is ignored by Git and is not included in this evidence folder.

The recovered Hands-on 1 baseline is commit `d0ad925`; commit `9c9b795` contains the Hands-on 2 and Hands-on 3 changes.