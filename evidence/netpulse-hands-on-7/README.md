# NetPulse Hands-on 7 Evidence

The NetPulse API entry point is `app.netpulse_main:app`; `app.main:app` is the separate CommerceHub exercise. SQLite tables are `devices` (`device_id`, `name`, `device_type`, `ip_address`, `status`) and `alerts` (`id`, `device_id`, `message`, `timestamp`). The logical join key is `device_id`; the schema does not enforce a foreign key.

- `pytest.txt` and `pytest.png`: full isolated backend suite and a screenshot of its captured output.
- `swagger-analytics.png` and `analytics-response.json`: live analytics response.
- `dashboard.png`: device distribution and alert analytics.
- `browser-checks.txt`: responsive layout, filters, retry, and refresh checks; the POST used for the refresh check was simulated, while the analytics response was live.
- `seed-first.txt` and `seed-second.txt`: consecutive demo-alert runs.
- `query-plan.txt` and `sql-verification.txt`: SQLite query plans and JOIN/GROUP BY/HAVING/latest results.
- `npm-build.txt` and `git-diff-check.txt`: final build and whitespace checks.
- `git-checkpoint.txt`: commit, tag and archive details.
- `NetPulse_HandsOn07_Source.zip`: tracked source at the checkpoint, excluding database data, secrets, dependencies and build output.

The pre-seed backup is `netpulse.db.hands-on-7-7ffdb321e8c048cb954acac987335409.bak` in the project root. Every seed or cleanup invocation creates a new SQLite backup before writing; paths are recorded in the seed output. To remove only this lab's demo alerts, run `.venv/bin/python scripts/seed_alerts.py --cleanup` from the project root. Do not submit the database or backup as evidence.

`total_alerts` includes orphan alert rows, if present. Per-device counts and latest alerts join to existing devices; latest alerts show one per device, with timestamp and then alert ID resolving ties. A LEFT JOIN includes zero-alert devices; an INNER JOIN names alerted devices; GROUP BY and COUNT produce totals; HAVING selects counts greater than one; the latest-alert window subquery selects each device's newest event.

The live database contains 18 devices (14 online, 4 offline) and four demo alerts. `Edge-Router-04` has two alerts, so HAVING returns that device; the three latest cards represent the newest alert on each alerted device. The query plans show an automatic index on the left join and temporary B-trees for grouping and ranking. No permanent index was added for this small dataset.

In the grouped device query, OR selects online or offline status and COUNT/GROUP BY produces the displayed type totals. INNER JOIN associates alert rows with device names; LEFT OUTER JOIN retains devices with no alerts. HAVING selects the one device with more than one alert. The latest-alert subquery uses AND to match the first-ranked alert to its device, and ORDER BY sorts the latest results by timestamp and ID.

The supplied PowerShell checkpoint script was not present, so equivalent Git commands created commit `f2bdb91` and tag `hands-on-7`. The source ZIP was produced directly from that tag and checked for excluded paths.