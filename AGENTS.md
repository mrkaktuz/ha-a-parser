# AGENTS.md

Persistent rules for agents working on this repository.

## Versioning

- Version lives in [`custom_components/ha_a_parser/manifest.json`](custom_components/ha_a_parser/manifest.json).
- For a release: bump version in `manifest.json`, add an entry to [`CHANGELOG.md`](CHANGELOG.md), and create git tag `vX.Y.Z`.

## HACS

- [`hacs.json`](hacs.json) must exist at the repository root.
- [`README.md`](README.md) must include a short HACS installation note (see bilingual README).

## Branding

- Integration catalog icon (backwards compatibility): [`custom_components/ha_a_parser/icon.png`](custom_components/ha_a_parser/icon.png).
- For HA 2026.3+: [`custom_components/ha_a_parser/brand/`](custom_components/ha_a_parser/brand/) with `icon.png`, `logo.png`, `dark_*` (no `@2x` in filenames — `@` in brand URLs can break delivery in HA).
- In README, use a logo image from `raw.githubusercontent.com` so HACS can show it on the integration page (HACS limitation with local `brand/` in listings; see [hacs/integration#5171](https://github.com/hacs/integration/issues/5171)).
- `DeviceInfo` manufacturer: `kaktuz`.

## Pre-publish checks

- `python -m compileall custom_components/ha_a_parser`
- Confirm no stray files are committed.
- Validate `manifest.json` (domain, version, config_flow).

## Repository URLs

- If the GitHub owner or repository name differs from the defaults in `manifest.json` (`documentation`, `issue_tracker`), update those fields before publishing.
