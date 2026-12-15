# Changelog

## 1.0.0

**Breaking:** the integration now talks only to the new A-Parser **API v2** (`POST /API/v2`, password sent as `Authorization: Bearer`). The legacy API (`/API`) is no longer used. API v2 requires an A-Parser **Enterprise** license; without it the integration stays disconnected and logs `LICENSE_REQUIRED` (setup shows a dedicated error).

Existing config entries keep working without reconfiguration; entity IDs of 0.1.0 entities are unchanged.

- Polling: `server.info` + `tasks.list` (all pages) every scan; proxy checkers and scheduler every 60 s; completed tasks every 5 min.
- New sensors: threads, proxy checker threads, working tasks, tasks in queue, parsers count, load (`statusBar`), alive proxies (per checker in attributes), completed tasks (last 5 in attributes), active schedules (all schedules in attributes).
- Task sensors: new `parsers` attribute (parser names), `task_id`; state fields are whitelisted; `stats` is a short text from `stats.overall`; status `working` is reported as `work`.
- If the task list cannot be read completely (error, unexpected shape, fewer tasks than `server.info` reports), task entities are left untouched and task counters become unknown instead of 0.
- Task sensors of finished tasks are removed from the entity registry, including leftovers restored after a Home Assistant restart.
- New **Restart** button (`server.restart`, disabled by default). **Update** and **Restart** can be pressed only by administrators.
- New switches (disabled by default, admin only): one per proxy checker (`proxies.setCheckerEnabled`) and one per scheduler entry (`scheduler.setActive`).
- New admin-only services: `task_control`, `task_results`, `request_run`, `api_call` (any API v2 method; returns its response).
- Diagnostics download (password and URL redacted).
- Warnings are logged once per distinct problem, not on every poll; HTML error pages (e.g. 502 while A-Parser restarts) no longer produce tracebacks.
- Minimum Home Assistant version is now 2024.11.0. Minimum polling interval is 10 seconds. Fixed the options flow on recent Home Assistant versions.

## 0.1.0

- Initial release: A-Parser integration for Home Assistant (config flow, ping, info, task list/state, channel versions from a-parser.com every 60s, update button).
