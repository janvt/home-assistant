"""The Infrastructure dashboard (`dashboards/infrastructure/`).

The sync checks the entities against HA; what's left to guard here is the
build itself: plain JSON, every Gotthard and pass entity on the page, and
templates that parse, since a broken one only shows as an error card.
"""
from __future__ import annotations

import datetime
import importlib.util
import json
import re
import sys

import pytest

from conftest import ROOT

HERE = ROOT / "dashboards" / "infrastructure"
spec = importlib.util.spec_from_file_location("infrastructure_build", HERE / "build.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
CONFIG = build.build()
USED = set(re.findall(r"\b(?:sensor|binary_sensor|camera|update|calendar|switch|text|button|script)\.[a-z0-9_]+",
                      json.dumps(CONFIG)))


def test_build_is_plain_json() -> None:
    assert json.loads(json.dumps(CONFIG)) == CONFIG


def test_every_gotthard_entity_is_shown() -> None:
    """An entity of the integration that the page leaves out is one nobody sees."""
    assert set(build.ENTITIES) <= USED, sorted(set(build.ENTITIES) - USED)


def test_every_pass_entity_is_shown() -> None:
    """The same for the Alpine Passes integration: seven entities per pass."""
    assert len(build.PASS_ENTITIES) == 7 * len(build.PASSES)
    assert set(build.PASS_ENTITIES) <= USED, sorted(set(build.PASS_ENTITIES) - USED)


def test_the_last_update_is_shown() -> None:
    """Old when alpen-paesse.ch cannot be read: the one sign of it."""
    assert build.PASSES_LAST_UPDATE in USED


def test_every_flight_entity_is_shown() -> None:
    """The same for FlightRadar24: its switches, texts and button too, which
    the sync's check didn't see until the Flights view."""
    assert len(set(build.FLIGHT_ENTITIES)) == 23
    assert set(build.FLIGHT_ENTITIES) <= USED, sorted(set(build.FLIGHT_ENTITIES) - USED)


def test_every_andermatt_entity_is_shown() -> None:
    """Each sector's own entities; its lifts and slopes are listed by the
    markdown tables, from the sector's device."""
    assert len(build.SKI_ENTITIES) == 6 * len(build.SECTORS) + 4
    assert set(build.SKI_ENTITIES) <= USED, sorted(set(build.SKI_ENTITIES) - USED)


def test_every_liftradar_entity_is_shown() -> None:
    """The same for LiftRadar's whole resort: 13 entities."""
    assert len(set(build.RESORT_ENTITIES)) == 13
    assert set(build.RESORT_ENTITIES) <= USED, sorted(set(build.RESORT_ENTITIES) - USED)


def test_only_the_gotthard_pass_flight_andermatt_and_trail_entities() -> None:
    known = (set(build.ENTITIES) | set(build.PASS_ENTITIES) | {build.PASSES_LAST_UPDATE}
             | set(build.FLIGHT_ENTITIES) | set(build.SKI_ENTITIES) | set(build.RESORT_ENTITIES)
             | set(build.TRAIL_ENTITIES))
    assert USED <= known, sorted(USED - known)


def _sync():
    sys.path.insert(0, str(HERE))
    sys.path.insert(0, str(HERE.parent))
    try:
        spec = importlib.util.spec_from_file_location("infrastructure_sync", HERE / "sync.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(HERE))
        sys.path.remove(str(HERE.parent))


def test_sync_sees_a_view_it_would_drop() -> None:
    """A view HA has that build.py doesn't make is gone after a save: the
    Passes view was, once, when it was synced from another branch."""
    websockets = pytest.importorskip("websockets")  # noqa: F841 ha_client needs it
    sync = _sync()
    old = {"views": [*CONFIG["views"], {"title": "Mine", "path": "mine", "cards": []}]}
    assert sync.dropped_views(old, CONFIG) == ["mine"]
    assert sync.dropped_views(CONFIG, CONFIG) == []


def test_templates_parse() -> None:
    """Every markdown card, on both views."""
    jinja2 = pytest.importorskip("jinja2")
    cards = [card for view in CONFIG["views"] for section in view["sections"] for card in section["cards"]]
    templates = [card["content"] for card in cards if card["type"] == "markdown"]
    assert len(templates) >= 8
    for template in templates:
        jinja2.Environment().parse(template)


def test_message_prefix_is_stripped() -> None:
    """The regex reaches HA's regex_replace as `^\\w+: `: one backslash too few
    and every message keeps its "Freigegeben:"."""
    jinja2 = pytest.importorskip("jinja2")
    env = jinja2.Environment()
    env.filters["regex_replace"] = lambda value, find, replace: re.sub(find, replace, value)
    env.globals["state_attr"] = lambda entity, attribute: [
        {"text": "Freigegeben: A2 Luzern -> Gotthard Sachlage: Stau", "end": None}]
    rendered = env.from_string(build.MESSAGE_LIST).render()
    assert rendered == "- A2 Luzern -> Gotthard Sachlage: Stau\n"


def strict_env(states: dict[str, str], attributes: dict[tuple[str, str], object]):
    """Jinja as HA renders a markdown card: strict, with stand-ins for HA's
    functions, reading the given states and attributes."""
    jinja2 = pytest.importorskip("jinja2")
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.filters["timestamp_custom"] = lambda value, fmt: f"<{value}>"
    env.globals["as_timestamp"] = lambda value, default: default if value in ("unknown", "unavailable") else value
    env.globals["states"] = lambda entity: states.get(entity, "unknown")
    env.globals["is_state"] = lambda entity, state: states.get(entity) == state
    env.globals["is_number"] = lambda value: value.lstrip("-").replace(".", "", 1).isdigit()
    env.globals["state_attr"] = lambda entity, attribute: attributes.get((entity, attribute))
    env.globals["state_translated"] = lambda entity: {"open": "Open"}.get(states.get(entity), "Unknown")
    env.globals["now"] = lambda: datetime.datetime(2026, 10, 28, 15, 0)
    return env


def test_a_lift_in_preparation_has_its_own_dot() -> None:
    """The binary sensor is off for closed and in preparation alike: the dot
    comes from the status attribute, or a lift about to open looks closed."""
    lift = "binary_sensor.gemsstock_15_gemsstock_bahn"
    template = build._status_dot(repr(lift))

    def dot(state: str, status: str | None) -> str:
        return strict_env({lift: state}, {(lift, "status"): status}).from_string(template).render()

    assert dot("on", "open") == "🟢"
    assert dot("off", "preparing") == "🟠"
    assert dot("off", "closed") == "⚪"
    assert dot("unavailable", "closed") == "❔"
    assert dot("off", "status_7") == "❔"


def test_the_sector_row_counts_what_is_in_preparation() -> None:
    """"2 / 4 · 1 🟠" while a lift is in preparation, "2 / 4" otherwise."""
    lifts = "sensor.gemsstock_lifts_open"

    def gemsstock_row(preparing: int) -> str:
        env = strict_env({lifts: "2"}, {(lifts, "total"): 4, (lifts, "preparing"): preparing})
        return next(r for r in env.from_string(build.sectors_table()).render().splitlines() if "Gemsstock" in r)

    assert "| 2 / 4 · 1 🟠 |" in gemsstock_row(1)
    assert "| 2 / 4 |" in gemsstock_row(0)


def test_conditions_table_renders_a_row_per_pass() -> None:
    """With the site's words, the flags, and dashes for what isn't known (a
    pass the integration lost, say): strict, as in HA."""
    env = strict_env({"sensor.gotthardpass_status_since": "T0", "sensor.gotthardpass_temperature": "-0.4",
                      "sensor.gotthardpass_weather": "snow",
                      "binary_sensor.gotthardpass_snow_chains_required": "on"},
                     {("sensor.gotthardpass_status", "status"): "Open, with restrictions"})
    rows = env.from_string(build.conditions_table()).render().splitlines()
    assert len(rows) == 2 + len(build.PASSES)
    assert "| Gotthardpass | Open, with restrictions · snow chains | <T0> | 0 | snow |" in rows
    assert "| Furkapass | unknown | – | – | – |" in rows


def test_notices_list_pass_by_pass() -> None:
    """A pass's notices are one per line: a list item each, under the pass
    and its route; passes without notices are left out."""
    env = strict_env({}, {("sensor.gotthardpass_status", "notes"): "Nachtsperre.\nTremola: 3.5 t.",
                          ("sensor.gotthardpass_status", "route"): "Hospental - Airolo",
                          ("sensor.furkapass_status", "notes"): "Wintersperre."})
    assert env.from_string(build.notices_list()).render() == (
        "**Gotthardpass**, Hospental - Airolo\n- Nachtsperre.\n- Tremola: 3.5 t.\n\n"
        "**Furkapass**\n- Wintersperre.\n\n")
    assert strict_env({}, {}).from_string(build.notices_list()).render() == "No notices."


def pass_cards() -> list[dict]:
    view = next(v for v in CONFIG["views"] if v["path"] == "passes")
    return [card for section in view["sections"] for card in section["cards"]
            if card["type"] == "custom:mushroom-template-card"]


def test_a_card_per_pass() -> None:
    assert [card["entity"] for card in pass_cards()] == [f"sensor.{slug}_status" for slug in build.PASSES]


def render_card(states: dict[str, str]) -> dict[str, str]:
    """The Klausen card's templates, rendered strictly as HA does."""
    env = strict_env(states, {})
    env.filters["timestamp_custom"] = lambda value, fmt: {"%H:%M": "08:30", "%d.%m.": "26.10.",
                                                          "%Y-%m-%d": value}[fmt]
    card = pass_cards()[0]
    return {key: env.from_string(card[key]).render()
            for key in ("icon", "color", "secondary", "badge_icon")}


def test_pass_card_by_status() -> None:
    """Icon and color follow the status; the second line has it in words, the
    temperature, and the date it changed (not today)."""
    card = render_card({"sensor.klausenpass_status": "open", "sensor.klausenpass_temperature": "-0.4",
                        "sensor.klausenpass_status_since": "2026-10-26"})
    assert card == {"icon": "mdi:check-circle", "color": "green",
                    "secondary": "Open · 0 °C · since 26.10.", "badge_icon": ""}


def test_pass_card_changed_today_and_chains() -> None:
    card = render_card({"sensor.klausenpass_status": "restricted", "sensor.klausenpass_status_since": "2026-10-28",
                        "binary_sensor.klausenpass_snow_chains_required": "on"})
    assert card["icon"] == "mdi:snowflake" and card["color"] == "amber"
    assert card["secondary"].endswith(" · since 08:30")
    assert card["badge_icon"] == "mdi:link-variant"


def test_pass_card_unknown() -> None:
    """The integration lost the pass, or HA just started: grey, a question mark."""
    card = render_card({})
    assert card == {"icon": "mdi:help-circle", "color": "grey", "secondary": "Unknown", "badge_icon": ""}


def test_every_status_has_a_look() -> None:
    assert set(build.PASS_LOOK) == {"open", "restricted", "partially_open", "closed", "winter_closure"}


def test_tracked_list_renders_sparse_flights() -> None:
    """A scheduled flight tracked before it takes off has little more than
    its number: strict, as in HA, nothing it lacks may break the list."""
    env = strict_env({}, {(build.TRACKED, "flights"): [
        {"flight_number": "LX8", "airport_origin_city": "Zurich", "airport_destination_city": "Chicago",
         "aircraft_model": "Airbus A340-313", "tracked_type": "live"},
        {"callsign": "SWR8T"}]})
    assert env.from_string(build.TRACKED_LIST).render() == (
        "- **LX8** Zurich → Chicago · Airbus A340-313 · _live_\n- **SWR8T** ? → ?\n")
    assert strict_env({}, {}).from_string(build.TRACKED_LIST).render().startswith("No flights tracked.")


def test_most_tracked_table() -> None:
    """A row per flight, as the switch's attribute has them (a military one
    with no number, no route, no squawk); a hint when the switch is off."""
    env = strict_env({}, {(build.MOST_TRACKED, "flights"): [
        {"flight_number": "LH453", "callsign": "DLH453", "clicks": 285, "airport_origin_city": "Los Angeles",
         "airport_destination_city": "Munich", "aircraft_model": "Airbus A380-841", "aircraft_code": "A388"},
        {"flight_number": None, "callsign": None, "clicks": 267, "airport_origin_city": None,
         "airport_destination_city": None, "aircraft_model": "Boeing 787-8 Dreamliner"}]})
    rows = env.from_string(build.MOST_TRACKED_TABLE).render().splitlines()
    assert rows[2:] == ["| 1 | LH453 | Los Angeles → Munich | Airbus A380-841 | 285 |",
                        "| 2 | – | ? → ? | Boeing 787-8 Dreamliner | 267 |"]
    assert strict_env({}, {}).from_string(build.MOST_TRACKED_TABLE).render().startswith("Not fetched")


def test_airport_board() -> None:
    env = strict_env({}, {(build.BOARDS["departures"], "flights"): [
        {"time_scheduled_departure": 1794051000, "airport_city": "Athens", "flight_number": "LX1842",
         "status_text": "Delayed 17:02"}, {"callsign": "EDW12"}]})
    rows = env.from_string(build.airport_board("departures")).render().splitlines()
    assert rows[0] == "| Time | To | Flight | Status |"
    assert rows[2:] == ["| <1794051000> | Athens | LX1842 | Delayed 17:02 |", "| --:-- | – | EDW12 | – |"]
    assert strict_env({}, {}).from_string(build.airport_board("arrivals")).render() == "No arrivals."


def test_custom_flight_cards_size_to_their_content() -> None:
    """The map card asks for a fixed five rows and draws far more: at a fixed
    height it overlapped the cards under it."""
    view = next(v for v in CONFIG["views"] if v["path"] == "flights")
    cards = [c for s in view["sections"] for c in s["cards"] if c["type"].startswith("custom:")]
    assert {c["type"] for c in cards} == {"custom:flightradar24-card", "custom:flightradar-flight-card"}
    assert all(c["grid_options"].get("rows") == "auto" for c in cards)


def test_airport_cards_hide_until_an_airport_is_tracked() -> None:
    """Untracked, the airport sensors are unavailable: ten tiles saying so
    would hide the hint to type a code."""
    view = next(v for v in CONFIG["views"] if v["path"] == "flights")
    section = next(s for s in view["sections"] if s["cards"][0].get("heading") == "Airport")
    stats = [c for c in section["cards"] if c.get("entity") in set(build.AIRPORT_STATS.values()) | set(build.BOARDS.values())]
    assert len(stats) == 12
    assert all(c["visibility"][0]["state_not"] == "unavailable" for c in stats)


def test_the_roads_view_lists_no_closures_the_calendar_has() -> None:
    """Lists of each road's closures repeated the calendar, and each other: a
    closure both ways was under both directions, and the Axenstrasse's under
    the A4's too."""
    roads = next(view for view in CONFIG["views"] if view["path"] == "roads")
    text = json.dumps(roads)
    assert "'planned'" not in text and "'current'" not in text
    assert roads["sections"][0]["cards"][1]["type"] == "calendar"
