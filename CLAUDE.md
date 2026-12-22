# CLAUDE.md

Jan's Home Assistant setup: everything that lives in files rather than in the
HA UI. Start with [README.md](README.md) for the layout; each subproject has its
own README with the full context.

| Path | What | Read first |
|------|------|------------|
| `streamdeck/` | Two Stream Decks (Pi + Docker, Mac native with a local-action extension) | `streamdeck/README.md` |
| `m5stack/` | ESPHome configs for M5Stack Core, CoreS3, Dial | the YAML headers |
| `kitchen-timer/` | DIY 7-segment kitchen timer: ESPHome config, custom `mux7seg` component, HA-owned timer | `kitchen-timer/README.md` (architecture, hardware, decision log) |
| `dashboards/weather/` | The Weather dashboard (earthquakes from SED too), built end to end from `locations.py` and pushed by `sync.py` (shares `dashboards/ha_client.py` and `.env` with the pills) | `dashboards/weather/README.md` |
| `dashboards/vpn/` | The VPN usage dashboard (not in the sidebar; the VPN alert pills link to it), built by `build.py` and pushed by `sync.py` | `dashboards/vpn/README.md` |
| `dashboards/infrastructure/` | The Infrastructure dashboard (Gotthard tunnel, from the Gotthard integration; passes nearby, from Alpine Passes; trail closures, from Swiss Trail Closures; Andermatt, from Andermatt Live and LiftRadar), built by `build.py` and pushed by `sync.py` | `dashboards/infrastructure/README.md` |
| `dashboards/denise/` | The VPN section of Denise's dashboard (German), built by `build.py` from the VPN dashboard's constants and pushed by `sync.py`; the rest of her dashboard is edited in the UI | `dashboards/denise/README.md` |
| `dashboards/mobile-alerts/` | Mobile dashboard alert pills: `pills.py` loaded into the integration, plus the row and Alerts sub-page, pushed by `sync.py` | `dashboards/mobile-alerts/README.md` |
| `custom_components/alert_pills/` | The Alert Pills integration (HACS installs it from this repo's GitHub releases); its HA-harness tests are `tests_alert_pills/` | `dashboards/mobile-alerts/README.md` |
| `andermatt-live/` | The Andermatt Live integration: lifts, slopes, snow and car parks of Andermatt+Sedrun+Disentis, read from the resort's beta Live Dashboard. Its own project (tests, `pytest.ini`, venv); `scripts/deploy.sh` copies it to HA over SSH, as HACS only installs `custom_components/alert_pills` from this repo | `andermatt-live/README.md` |
| `salt-fiber/` | The Salt Fiber integration: the Salt Fiber Box's fibre link, transceiver temperature and optical power, and when the fibre last came up (catches drops shorter than a read). Like `andermatt-live/`: its own project, deployed by `scripts/deploy.sh` over SSH; its tests run in the Andermatt Live venv | `salt-fiber/README.md` |
| `guest-eink/` | Guest room e-ink display (ESPHome, Waveshare 7.5" BWR) plus the guest Wi-Fi rotation: `packages/guest_wifi.yaml`, `scripts/rotate_guest_wifi_password.yaml`, `automations/guest_wifi_on_guest_name_change.yaml`, and the calendar-driven stays in `automations/guest_calendar_stays.yaml` | `guest-eink/README.md` |
| `festavia/` | The balcony Festavia (Hue): helpers and dashboard card for reference, plus `scripts/festavia_*.yaml`, `scripts/turn_off_all_lights.yaml` and `automations/{balcony_christmas_lights,festavia_*}.yaml`. All copies of UI config: change HA first, then the copy | `festavia/README.md` |
| `automations/` | HA automations kept in version control | |
| `scripts/`, `packages/` | HA scripts (scripts.yaml form) and YAML packages kept in version control | |
| `blueprints/automation/janvt/` | The Road closure notice blueprint: per-person automations are made from it in the HA UI, not kept here | its header comment |
| `ha-scene-tracker.yaml` | `input_select.active_scene` + the automation that tracks the scenes | |

## Testing

```bash
task test                # whole suite (creates .venv-test/)
task test:esphome        # ESPHome's own validator, separate venv
task test:alert-pills    # the integration in HA's test harness, separate venv
task test:andermatt-live # Andermatt Live, against saved pages, separate venv
task test:andermatt-live:live  # Andermatt Live against the real site
task test:salt-fiber     # Salt Fiber, against a fake box (Andermatt Live's venv)
```

The root `Taskfile.yml` pulls in `streamdeck/Taskfile.yml` flat (Task >= 3.39),
so everything runs from the repo root. Dashboards push to HA with
`task sync:<name>` (weather, vpn, infrastructure, denise, alert-pills, or
`all`): a dry run unless you pass `-- --apply`. They read the token from
`dashboards/.env`.

Nothing needs hardware. The suite targets **seams, not functions**: a wrong
value in these files doesn't crash, one thing quietly stops working. Each test
names the failure it guards against; keep new tests in that style.

- ESPHome needs pydantic v2, the Stream Deck app pins `<2`: they never share a venv.
- Known gaps against current ESPHome are recorded as non-strict `xfail` with a
  reason (`KNOWN_VALIDATION_GAPS`), not skipped.
- Python is 3.13 on both hosts (the Mac, and the Pi on Trixie), and that is what CI runs. `MINPY` in `streamdeck/Taskfile.yml` enforces it.

## Conventions

- **Secrets:** never inline. ESPHome uses `!secret`, and every secret name must
  be in `KNOWN_SECRETS` in `tests/test_esphome_configs.py`. A new device
  directory needs a `.gitignore` rule for its `secrets.yaml` and a path in
  `test_git_actually_ignores_the_sensitive_paths`. HA tokens live in `.env`,
  only `.env.example` is tracked.
- **New ESPHome device:** add its directory to `esphome_configs()` in
  `tests/conftest.py`. Declare ids as `id: name` on their own line (comments
  above, not trailing), or `test_every_referenced_id_is_declared` can't see them.
- **Automations:** `alias`, `triggers`, `actions`, and a unique `id`.
- **Changes go through a branch and PR** (`claude/<topic>`), not straight to `main`.

## Kitchen timer specifics

The `mux7seg` ISR has rules that compile fine and fail later. Read the
"Firmware" section of `kitchen-timer/README.md` before touching
`components/mux7seg/mux7seg.cpp`: nothing the ISR touches may live in flash,
the clear → wait → light order inside the ISR is load-bearing, and the shared
masks must stay single 32-bit stores.
