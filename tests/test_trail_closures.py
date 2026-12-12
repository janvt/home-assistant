"""Trail closures near home: the Infrastructure dashboard's Trails view, the
pill, the mute script and the notifications, all reading the Swiss Trail
Closures integration (github.com/janvt/homeassistant-swiss-trail-closures).

Closures come and go, so the view finds them by template, and holding a chip
mutes the closure at that place through a script. If the view and the script
order the closures differently, a hold mutes another closure than the one
held, and nothing says so.
"""
from __future__ import annotations

import datetime
import importlib.util
from types import SimpleNamespace

import pytest
import yaml

from conftest import ROOT


def _load(name: str, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BUILD = _load("infrastructure_build_trails", ROOT / "dashboards" / "infrastructure" / "build.py")
PILLS = _load("mobile_alerts_pills_trails", ROOT / "dashboards" / "mobile-alerts" / "pills.py")
SCRIPT = yaml.safe_load((ROOT / "scripts" / "trail_closure_toggle_mute.yaml").read_text())["trail_closure_toggle_mute"]
AUTOMATION = yaml.safe_load((ROOT / "automations" / "trail_closure_alerts.yaml").read_text())


def closure(entity: str, km: str, name: str, **attributes) -> SimpleNamespace:
    """A geo_location state as HA has it: no attribute without a value."""
    return SimpleNamespace(entity_id=f"geo_location.{entity}", state=km, name=name,
                           attributes={"source": "swiss_trail_closures", **attributes})


NEAR = [closure("gratweg", "10.2", "Gratweg", started=True, muted=False, detour=False),
        closure("tomasee", "2.4", "Tomasee", started=True, muted=True, detour=True, ends="2026-12-17",
                reason_text="Falling rocks"),
        closure("wildheupfad", "4.8", "Wildheupfad", started=False, muted=False, detour=False,
                starts="2026-12-20", duration="ab 20.12.2026")]
OTHER = SimpleNamespace(entity_id="geo_location.quake", state="1.0", name="Quake",
                        attributes={"source": "sed_earthquakes"})


def env(geo=NEAR):
    jinja2 = pytest.importorskip("jinja2")
    e = jinja2.Environment(undefined=jinja2.StrictUndefined, extensions=["jinja2.ext.loopcontrols"])
    e.globals["states"] = SimpleNamespace(geo_location=[*geo, OTHER])
    e.globals["strptime"] = datetime.datetime.strptime
    return e


def render(template: str, geo=NEAR, **variables) -> str:
    return env(geo).from_string(template).render(**variables)


def test_the_script_orders_the_closures_as_the_chips_do() -> None:
    """The script picks the held closure by its place in the chips' list."""
    assert SCRIPT["sequence"][0]["variables"]["entity"].startswith(BUILD.TRAIL_CLOSURES)


def test_holding_a_chip_mutes_the_closure_at_its_place() -> None:
    """Nearest first by number: "10.2" km sorts after "2.4" km."""
    template = SCRIPT["sequence"][0]["variables"]["entity"]
    assert [render(template, index=i) for i in range(4)] == [
        "geo_location.tomasee", "geo_location.wildheupfad", "geo_location.gratweg", ""]
    chips = [BUILD.trail_chip(i)["chip"] for i in range(4)]
    assert [render(c["content"]) for c in chips] == ["Tomasee · 2.4 km", "Wildheupfad · 4.8 km",
                                                     "Gratweg · 10.2 km", ""]
    assert [c["hold_action"]["data"]["index"] for c in chips] == [0, 1, 2, 3]
    assert {c["hold_action"]["perform_action"] for c in chips} == {BUILD.TRAILS_MUTE}


def test_a_chip_shows_muted_announced_and_closed() -> None:
    colours = [render(BUILD.trail_chip(i)["chip"]["icon_color"]) for i in range(4)]
    assert colours == ["grey", "amber", "red", ""]
    assert render(BUILD.trail_chip(0)["chip"]["icon"]) == "mdi:volume-off"


def test_a_chip_without_a_closure_is_hidden() -> None:
    """Mushroom draws an empty template chip as an empty pill (5 of them on
    the Trails view, with 7 closures): each is shown only while the count of
    closures listed, muted and announced too, is past its place."""
    helper = next(t for t in BUILD.TEMPLATES if t["entity"] == BUILD.TRAILS_LISTED)
    assert render(helper["tmpl"]) == str(len(NEAR))

    def shown(index: int, listed: int) -> bool:
        (condition,) = BUILD.trail_chip(index)["conditions"]
        assert condition["entity"] == BUILD.TRAILS_LISTED
        return str(listed) in condition["state"]

    assert [shown(i, 3) for i in range(5)] == [True, True, True, False, False]
    assert shown(BUILD.TRAIL_CHIPS - 1, 40)
    assert not shown(0, 0)


def test_the_count_helper_is_named_as_its_entity() -> None:
    """HA makes the entity id from the helper's name: another name, another
    id, and every chip stays hidden."""
    for helper in BUILD.TEMPLATES:
        slug = helper["name"].lower().replace(" ", "_")
        assert helper["entity"] == f"{helper['kind']}.{slug}"


def test_there_are_chips_enough() -> None:
    chips = [card for section in BUILD.build()["views"][-1]["sections"] for card in section["cards"]
             if card["type"] == "custom:mushroom-chips-card"]
    assert len(chips[0]["chips"]) == BUILD.TRAIL_CHIPS >= 10
    assert chips[0]["visibility"] == BUILD.trail_chip(0)["conditions"]


def test_the_list_says_why_and_until_when() -> None:
    """Attributes without a value are missing, not None: the list must not
    trip over one (strict here; a warning in HA's log each render)."""
    text = render(BUILD.trails_list())
    assert "**Tomasee** · 2.4 km · 🔇 muted\nFalling rocks · until 17 Dec · detour signposted" in text
    assert "**Wildheupfad** · 4.8 km\nClosed · from 20 Dec · no detour" in text
    assert "**Gratweg** · 10.2 km\nClosed · no detour" in text
    assert text.index("Tomasee") < text.index("Wildheupfad") < text.index("Gratweg")
    assert render(BUILD.trails_list(), geo=[]) == "No closures within the radius."


def test_the_pill_and_the_view_read_the_same_sensor() -> None:
    assert PILLS.TRAILS == BUILD.TRAILS
    assert PILLS.TRAILS_LINK == f"/{BUILD.DASHBOARD}/{BUILD.TRAILS_PATH}"


def test_the_pill_lists_closures_in_force() -> None:
    jinja2 = pytest.importorskip("jinja2")
    e = jinja2.Environment(undefined=jinja2.StrictUndefined)
    e.globals["strptime"] = datetime.datetime.strptime
    closures = [{"title": "Tomasee", "distance_km": 2.4, "ends": "2026-12-17"},
                {"title": "Gratweg", "distance_km": 10.2}]
    e.globals["state_attr"] = lambda entity, name: closures if name == "closures" else None
    assert e.from_string(PILLS.TRAILS_LIST).render() == "Tomasee 2.4 km (until 17 Dec), Gratweg 10.2 km"
    e.globals["state_attr"] = lambda entity, name: None
    assert e.from_string(PILLS.TRAILS_LIST).render() == "None in force"


# --- The notifications -------------------------------------------------------


def event(kind: str, **extra) -> dict:
    return {"type": kind, "key": "abc", "title": "Tomasee", "entity_id": "geo_location.tomasee",
            "reason_text": "Falling rocks", "detour": True, "distance_km": 2.4, "starts": None,
            "ends": "2026-12-17", "duration": "bis 17.12.2026", "muted": False, **extra}


def notify(data: dict) -> dict:
    """The title, message and actions sent for this event."""
    default = AUTOMATION["actions"][0]["default"]
    variables = {"prefix": AUTOMATION["variables"]["prefix"], "trigger": {"event": {"data": data}}}
    for name, template in default[0]["variables"].items():
        # HA keeps a variable that is one template of an object as the object.
        variables[name] = data if name == "e" else render(str(template), **variables).strip()
    sent = default[1]["data"]
    return {"title": variables["title"], "message": variables["message"],
            "actions": render(sent["data"]["actions"], **variables).strip()}


def test_muted_closures_stay_quiet() -> None:
    trigger = next(t for t in AUTOMATION["triggers"] if t["id"] == "closure")
    assert trigger["event_type"] == "swiss_trail_closures_closure"
    assert trigger["event_data"] == {"muted": False}


def test_a_closure_starting() -> None:
    sent = notify(event("started"))
    assert sent["title"] == "Trail closed: Tomasee"
    assert sent["message"] == "Falling rocks until 17 Dec. 2.4 km away, detour signposted."
    assert "MUTE_TRAIL_CLOSURE:geo_location.tomasee" in sent["actions"]


def test_a_closure_announced() -> None:
    sent = notify(event("reported", starts="2026-12-20", ends=None, duration="ab 20.12.2026", detour=False))
    assert sent["title"] == "Trail closure announced: Tomasee"
    assert sent["message"] == "Falling rocks from 20 Dec. 2.4 km away, no detour."


def test_a_closure_without_dates_says_its_duration() -> None:
    sent = notify(event("started", ends=None, duration="bis auf Weiteres"))
    assert sent["message"] == "Falling rocks, bis auf Weiteres. 2.4 km away, detour signposted."


def test_a_closure_extended() -> None:
    sent = notify(event("changed", ends="2026-12-31", previous_ends="2026-12-17", previous_starts=None))
    assert sent["title"] == "Trail closure changed: Tomasee"
    assert sent["message"] == "Falling rocks, now until 31 Dec (was 17 Dec). 2.4 km away, detour signposted."


def test_an_ended_closure_has_no_mute_button() -> None:
    """Its entity is gone: there is nothing left to mute."""
    sent = notify(event("ended", entity_id=None))
    assert sent["title"] == "Trail open again: Tomasee"
    assert sent["message"] == "No longer closed (falling rocks), 2.4 km away."
    assert sent["actions"] == "[]"


def test_the_mute_button_mutes_its_closure() -> None:
    prefix = AUTOMATION["variables"]["prefix"]
    mute = AUTOMATION["actions"][0]["choose"][0]["sequence"][0]
    assert mute["action"] == "swiss_trail_closures.mute"
    data = {"action": f"{prefix}geo_location.tomasee"}
    assert render(mute["target"]["entity_id"], prefix=prefix,
                  trigger={"event": {"data": data}}) == "geo_location.tomasee"
    condition = AUTOMATION["conditions"][0]["value_template"]
    assert render(condition, prefix=prefix, trigger={"id": "mute", "event": {"data": data}}).strip() == "True"
    other = {"action": "SNOOZE_FLIGHT"}
    assert render(condition, prefix=prefix, trigger={"id": "mute", "event": {"data": other}}).strip() == "False"
