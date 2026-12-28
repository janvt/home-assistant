"""`automations/ultimatesensor_back_light.yaml` and `ultimatesensor_night_mode.yaml`.

Both follow another entity. Lose a trigger or a branch and nothing errors: the
back light shows an old colour, or the display stays lit all night.
"""
from __future__ import annotations

import yaml

from conftest import ROOT

AUTOMATIONS = ROOT / "automations"
LIGHT = yaml.safe_load((AUTOMATIONS / "ultimatesensor_back_light.yaml").read_text())
NIGHT = yaml.safe_load((AUTOMATIONS / "ultimatesensor_night_mode.yaml").read_text())
CO2 = yaml.safe_load((AUTOMATIONS / "kitchen_co2_status_led.yaml").read_text())
STRIP = "light.kitchen_digquad"
BACK = "light.ultimatesensor_back_light"
SWITCH = "switch.kitchen_ultimatesensor_night_mode"
MODE = "input_select.house_mode"


def _branches(automation: dict) -> list[dict]:
    return next(step["choose"] for step in automation["actions"] if "choose" in step)


def test_the_back_light_follows_the_strip_the_co2_automation_drives() -> None:
    assert CO2["actions"][-1]["default"][0]["target"]["entity_id"] == STRIP
    assert STRIP in {t.get("entity_id") for t in LIGHT["triggers"]}


def test_a_change_of_colour_alone_reaches_the_back_light() -> None:
    """With to/from on the trigger, yellow -> orange (on -> on) never fires."""
    trigger = next(t for t in LIGHT["triggers"] if t.get("entity_id") == STRIP)
    assert not {"to", "from", "attribute"} & set(trigger)


def test_the_back_light_copies_on_with_colour_and_off() -> None:
    by_state = {b["conditions"][0]["state"]: b["sequence"][0] for b in _branches(LIGHT)}
    assert by_state["on"]["action"] == "light.turn_on"
    assert by_state["off"]["action"] == "light.turn_off"
    assert {s["target"]["entity_id"] for s in by_state.values()} == {BACK}
    colour = by_state["on"]["data"]["rgb_color"]
    assert STRIP in colour and "rgb_color" in colour


def test_the_back_light_does_not_copy_the_strips_brightness() -> None:
    """The strip runs at 40%. On the sensor's single LED that looks like off,
    while HA reports it on.
    """
    data = _branches(LIGHT)[0]["sequence"][0]["data"]
    assert data["brightness_pct"] == 100
    assert "brightness" not in data


def test_a_resync_outwaits_the_firmware_switching_the_light_off() -> None:
    """The firmware turns the light off 5 s after boot; writing sooner is lost."""
    wait = LIGHT["actions"][0]
    assert wait["if"] == [{"condition": "trigger", "id": "resync"}]
    assert wait["then"][0]["delay"]["seconds"] > 5
    assert {t["id"] for t in LIGHT["triggers"] if t.get("entity_id") != STRIP} == {"resync"}


def test_night_mode_is_on_in_sleep_and_off_in_every_other_mode() -> None:
    on, off = _branches(NIGHT)
    assert on["conditions"][0] == {"condition": "state", "entity_id": MODE, "state": "sleep"}
    assert on["sequence"][0]["action"] == "switch.turn_on"
    assert off["conditions"][0]["entity_id"] == MODE
    assert set(off["conditions"][0]["state"]) == {"home", "away", "cleaning"}
    assert off["sequence"][0]["action"] == "switch.turn_off"


def test_night_mode_is_only_switched_when_it_has_to_change() -> None:
    """Off again while off would turn a display back on that was off by hand."""
    on, off = _branches(NIGHT)
    for branch, now in ((on, "off"), (off, "on")):
        assert branch["conditions"][1] == {"condition": "state", "entity_id": SWITCH, "state": now}


def test_both_catch_up_after_ha_or_the_sensor_was_down() -> None:
    for automation, entity in ((LIGHT, BACK), (NIGHT, SWITCH)):
        assert any(t["trigger"] == "homeassistant" for t in automation["triggers"])
        assert any(t.get("entity_id") == entity and t.get("from") == "unavailable"
                   for t in automation["triggers"])
