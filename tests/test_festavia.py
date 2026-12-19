"""The Festavia on the balcony: the look picker, the look script, the rotation,
the chase and the script that turns the house's lights off (festavia/README.md).

These are copies of what lives in the HA UI. The seams between them are names:
a look is a string in the picker AND a key in the look script, the rotation
skips looks by name, and the house-off script has to name every segment entity
to leave the Festavia on. Any one of them can drift and nothing errors until
the evening it matters.
"""
from __future__ import annotations

import yaml

from conftest import ROOT

LOOK_SCRIPT = yaml.safe_load((ROOT / "scripts" / "festavia_apply_look.yaml").read_text())[
    "festavia_apply_look"
]
ROTATE_SCRIPT = yaml.safe_load((ROOT / "scripts" / "festavia_rotate_looks.yaml").read_text())[
    "festavia_rotate_looks"
]
OFF_SCRIPT = yaml.safe_load((ROOT / "scripts" / "turn_off_all_lights.yaml").read_text())[
    "turn_off_all_lights"
]
CHASE = yaml.safe_load((ROOT / "automations" / "festavia_chase.yaml").read_text())
HELPERS = yaml.safe_load((ROOT / "festavia" / "helpers.yaml").read_text())

OPTIONS: list[str] = HELPERS["input_select"]["festavia_look"]["options"]
PALETTES: dict = LOOK_SCRIPT["variables"]["palettes"]
EFFECTS: dict = LOOK_SCRIPT["variables"]["effects"]
AUTO = "Auto (snow → Ice)"

# The Festavia's effect_list as the Hue integration reports it. `off` is the
# absence of an effect and `sunrise` is a wake-up fade, so neither is a look.
FESTAVIA_EFFECTS = {"candle", "fire", "prism", "sparkle", "opal", "glisten"}
SEGMENTS = {f"light.festavia_segment_{i}" for i in range(1, 6)}


def _skipped_by_rotation() -> list[str]:
    loop = ROTATE_SCRIPT["sequence"][0]["repeat"]["sequence"]
    [skip] = [step for step in loop if step.get("alias", "").startswith("Skip")]
    return skip["repeat"]["while"][0]["state"]


def test_every_look_in_the_picker_has_a_definition() -> None:
    """A picker option with no palette or effect behind it makes apply_look look
    up `effects[look]` and fail. The rotation reaches every option, so it would
    stall on that look every evening.
    """
    missing = [o for o in OPTIONS if o != AUTO and o not in PALETTES and o not in EFFECTS]
    assert missing == []


def test_every_defined_look_is_in_the_picker() -> None:
    """The reverse: a look in the script but not in the picker can never be chosen."""
    unreachable = sorted((set(PALETTES) | set(EFFECTS)) - set(OPTIONS))
    assert unreachable == []


def test_no_look_is_both_a_palette_and_an_effect() -> None:
    """apply_look checks palettes first, so the effect would silently never show."""
    assert sorted(set(PALETTES) & set(EFFECTS)) == []


def test_auto_resolves_to_real_looks() -> None:
    """Auto picks Ice in snow and Classic otherwise, by name."""
    template = LOOK_SCRIPT["variables"]["look"]
    for name in ("Ice", "Classic"):
        assert f"'{name}'" in template
        assert name in PALETTES or name in EFFECTS


def test_palettes_have_one_rgb_colour_per_segment() -> None:
    """apply_look paints `light.festavia_segment_<n>` for each colour in order. A
    palette with four colours leaves segment 5 on the previous look's colour; a
    sixth names a segment that doesn't exist.
    """
    for name, colours in PALETTES.items():
        assert len(colours) == 5, name
        for colour in colours:
            assert len(colour) == 3 and all(0 <= c <= 255 for c in colour), (name, colour)


def test_effects_are_ones_the_festavia_has() -> None:
    """The bridge rejects an effect the light doesn't list, and the look never shows."""
    for name, data in EFFECTS.items():
        assert data["effect"] in FESTAVIA_EFFECTS, name
        assert len(set(data) & {"rgb_color", "color_temp_kelvin"}) <= 1, name


def test_rotation_skips_real_options() -> None:
    """The rotation skips looks by name. A misspelt name skips nothing, and Auto
    then shows the same look as Classic or Ice twice in a row.
    """
    skipped = _skipped_by_rotation()
    assert AUTO in skipped
    assert sorted(set(skipped) - set(OPTIONS)) == []


def test_rotation_never_runs_out_of_looks() -> None:
    """The skip is a while loop: with every option skipped it would never end."""
    assert set(OPTIONS) - set(_skipped_by_rotation())


def test_leaving_home_leaves_the_festavia_on() -> None:
    """turn_off_all_lights targets the Outside area, where the Festavia and its
    five segments are. Switching all five segments off turns the whole string
    off (tested 2026-12-19), so excluding light.festavia alone is not enough.
    """
    target = OFF_SCRIPT["sequence"][0]["target"]
    assert "outside" in target["area_id"]
    excluded = set(target["exclude"]["entity_id"])
    assert {"light.festavia", *SEGMENTS} <= excluded


def test_the_chase_waits_for_a_new_look() -> None:
    """The bridge confirms an effect about a second late. A chase step in that
    gap repaints the segments and cancels the effect. The chase must wait for
    apply_look, and apply_look must stay running long enough to cover the gap.
    """
    waits = [
        c for c in CHASE["conditions"]
        if c.get("entity_id") == "script.festavia_apply_look" and c.get("state") == "off"
    ]
    assert waits, "the chase no longer waits for apply_look"
    last = LOOK_SCRIPT["sequence"][-1]
    assert last.get("delay", {}).get("seconds", 0) >= 2
