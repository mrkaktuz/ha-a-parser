# A-Parser (Home Assistant custom integration)

![A-Parser](https://raw.githubusercontent.com/mrkaktuz/ha-a-parser/main/custom_components/ha_a_parser/brand/logo.png)

Poll [A-Parser](https://a-parser.com/) over its [HTTP API](https://a-parser.com/docs/api/overview): connectivity (`ping`), server `info`, active tasks (`getTasksList` + `getTaskState`), latest stable/beta/alpha from `https://a-parser.com/members/versions` (refreshed at most every **60 seconds**, shared across all configured servers), and an **Update** button that calls the API `update` action (downloads a new build and restarts A-Parser; may take 1–3 minutes).

**Minimum Home Assistant:** 2024.3.0 (see [`hacs.json`](hacs.json)).

Repository URLs are preconfigured for `github.com/mrkaktuz/ha-a-parser`. If you fork/rename the repository, update `documentation`, `issue_tracker`, and the logo URL in this file.

## HACS

1. Open HACS → **Integrations** → **⋮** → **Custom repositories**.
2. Add this repository as **Integration** (type: Integration).
3. Install **A-Parser** and restart Home Assistant.
4. **Settings** → **Devices & services** → **Add integration** → **A-Parser**.

Manual install: copy the [`custom_components/ha_a_parser`](custom_components/ha_a_parser) folder into your Home Assistant `config/custom_components/` directory and restart.

## Configuration

- **Server URL** — e.g. `http://192.168.1.10:9091` (the integration appends `/API` if needed).
- **API password** — optional; leave empty if your A-Parser API password is not set.
- **Polling interval** — default 10 seconds, minimum 1 (channel versions from a-parser.com are cached for 60 seconds globally and are not configurable).

## Entities

Per configured server (device):

| Entity | Description |
|--------|-------------|
| Binary sensor **Connected** | `true` when `ping` returns `pong`. |
| Sensor **Version** | State: current version from `info`; attributes: `stable`, `beta`, `alpha`, plus useful `info` fields when connected. |
| Sensor **Active tasks** | Count of active tasks. |
| Task sensors | One sensor per active task (`Task {task_id}`); state = task `status`; attributes include task `state` fields and truncated `stats`. |
| Button **Update** | Runs API `update` on that server (service restart). |

UI strings: English and Ukrainian (`en` / `uk`).

---

## Українська (коротко)

Інтеграція **A-Parser** для Home Assistant: опитування API (з’єднання, версія, активні завдання, канали stable/beta/alpha з сайту раз на 60 с спільно для всіх серверів), кнопка оновлення парсера.

**Встановлення через HACS:** додайте репозиторій як тип *Integration*, встановіть **A-Parser**, перезапустіть HA, потім *Налаштування* → *Пристрої та служби* → *Додати інтеграцію*.

**Вручну:** скопіюйте каталог `custom_components/ha_a_parser` у `config/custom_components/` і перезапустіть HA.

Якщо ви форкнули/перейменували репозиторій — оновіть посилання в `manifest.json` і URL логотипу вгорі файлу.
