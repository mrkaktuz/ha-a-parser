# A-Parser (Home Assistant custom integration)

![A-Parser](https://raw.githubusercontent.com/mrkaktuz/ha-a-parser/master/custom_components/ha_a_parser/brand/logo.png)

Monitor and control [A-Parser](https://a-parser.com/) through its [HTTP API v2](https://a-parser.com/docs/api/methods): connectivity, server load and threads, active/completed tasks, proxy checkers, scheduler, latest stable/beta/alpha builds from `https://a-parser.com/members/versions` (refreshed at most every **60 seconds**, shared across all configured servers), plus admin-only buttons, switches and services.

**Requirements:** A-Parser with an **Enterprise** license (API v2 is Enterprise-only) and Home Assistant 2024.11.0 or newer (see [`hacs.json`](hacs.json)). Version 1.0.0 dropped the legacy API — see [`CHANGELOG.md`](CHANGELOG.md).

## HACS

1. Open HACS → **Integrations** → **⋮** → **Custom repositories**.
2. Add this repository as **Integration** (type: Integration).
3. Install **A-Parser** and restart Home Assistant.
4. **Settings** → **Devices & services** → **Add integration** → **A-Parser**.

Manual install: copy the [`custom_components/ha_a_parser`](custom_components/ha_a_parser) folder into your Home Assistant `config/custom_components/` directory and restart.

## Configuration

- **Server URL** — e.g. `http://192.168.1.10:9091` (the integration uses `<url>/API/v2`; a trailing `/API` or `/API/v2` is fine).
- **API password** — sent as `Authorization: Bearer <password>`.
- **Polling interval** — default and minimum 10 seconds.

Each poll calls `server.info` and `tasks.list` (one request per page of active tasks). Proxy checkers and the scheduler are read every 60 s, completed tasks every 5 min.

## Entities

Per configured server (device):

| Entity | Description |
|--------|-------------|
| Binary sensor **Connected** | `on` when API v2 answers `server.info`. |
| Sensor **Version** | Current version; attributes `stable`, `beta`, `alpha`, `api`, and `server.info` fields (`tasksInQueue`, `workingTasks`, `activeThreads`, `activeProxyCheckerThreads`, `parsersCount`, `pid`, `engine`, license type, `canEditJS`). |
| Sensor **Active tasks** | Number of tasks in the active queue (unknown if the list could not be read completely). |
| Sensors **Threads**, **Proxy checker threads**, **Working tasks**, **Tasks in queue**, **Parsers**, **Load** | From `server.info` (load and state from `statusBar`). |
| Sensor **Alive proxies** | Total alive proxies; per-checker state in attributes. |
| Sensor **Completed tasks** | Number of completed tasks; last five in attributes. |
| Sensor **Active schedules** | Active scheduler entries; all entries (name, preset, next run, interval) in attributes. |
| Task sensors | One per active task (`Task {task_id}`); state = status (`work`, `paused`, `error`, …); attributes: progress fields (`queriesCount`, `queriesDoneCount`, `resultsCount`, `runTime`, …), `parsers`, short `stats`. Removed when the task leaves the queue. |
| Button **Update** | `server.update`: downloads a new build and restarts A-Parser (may take 1–3 minutes). Admins only. |
| Button **Restart** | `server.restart`. Disabled by default; admins only. |
| Switches **Proxy checker {name}** | `proxies.setCheckerEnabled`. Disabled by default; admins only. |
| Switches **Schedule {name}** | `scheduler.setActive`. Disabled by default; admins only. |

## Services (admins only)

| Service | API method | Response |
|---------|------------|----------|
| `ha_a_parser.task_control` | `tasks.control` — `task_id`, `command`: start / resume / pause / stop / delete | optional |
| `ha_a_parser.task_results` | `tasks.getResults` — preview of the results file | yes |
| `ha_a_parser.request_run` | `requests.run` — run one query with a parser | yes |
| `ha_a_parser.api_call` | any API v2 method — `action` (e.g. `tasks.create`, `presets.get`, `proxies.restartChecker`), `data` | optional |

Buttons and switches check that the user pressing them is an administrator, so they work from the UI but not from automations (which have no user); use the services in automations — they are registered as admin services, and automations may call them.

`config_entry_id` is needed only when several servers are configured. Example:

```yaml
action: ha_a_parser.api_call
data:
  action: tasks.list
  data: {status: completed, page: 1}
response_variable: result
```

Diagnostics (**Download diagnostics** on the integration) include the latest data with the password and URL redacted.

UI strings: English and Ukrainian (`en` / `uk`).

---

## Українська (коротко)

Інтеграція **A-Parser** для Home Assistant на **API v2** (потрібна ліцензія **Enterprise**; з 1.0.0 старий API не підтримується): з’єднання, навантаження й потоки, активні та завершені завдання (із парсерами й прогресом), проксі-чекери, планувальник, канали stable/beta/alpha з сайту раз на 60 с. Кнопки «Оновити» й «Перезапустити», перемикачі проксі-чекерів і записів планувальника (вимкнені за замовчуванням) та служби `task_control`, `task_results`, `request_run`, `api_call` — лише для адміністраторів.

**Встановлення через HACS:** додайте репозиторій як тип *Integration*, встановіть **A-Parser**, перезапустіть HA, потім *Налаштування* → *Пристрої та служби* → *Додати інтеграцію*.

**Вручну:** скопіюйте каталог `custom_components/ha_a_parser` у `config/custom_components/` і перезапустіть HA.

Якщо ви форкнули/перейменували репозиторій — оновіть посилання в `manifest.json` і URL логотипу вгорі файлу.
