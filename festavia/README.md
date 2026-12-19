# Festavia

The Philips Hue Festavia light string on the balcony: a season switch, a timer,
20 looks, a chase that moves the colours along the string, and a rotation that
changes the look every few minutes. Everything lives in the HA UI; the files here
are copies, so the setup can be read, diffed and restored.

| File | What |
|------|------|
| [`../automations/balcony_christmas_lights.yaml`](../automations/balcony_christmas_lights.yaml) | The season switch and the timer: on at sunset (and starts the rotation), off at sunrise. Puts the Festavia back on if something else switches it off. |
| [`../automations/festavia_controls.yaml`](../automations/festavia_controls.yaml) | Applies a new look or brightness from the dashboard straight away. |
| [`../automations/festavia_chase.yaml`](../automations/festavia_chase.yaml) | The chase: shifts each segment's colour one place along the string. |
| [`../scripts/festavia_apply_look.yaml`](../scripts/festavia_apply_look.yaml) | All the looks: 10 palettes (one colour per segment) and 10 effects. |
| [`../scripts/festavia_rotate_looks.yaml`](../scripts/festavia_rotate_looks.yaml) | Steps through the looks, skipping Auto and Candle. |
| [`../scripts/turn_off_all_lights.yaml`](../scripts/turn_off_all_lights.yaml) | Not a Festavia script, but it has to leave the Festavia on (below). |
| [`helpers.yaml`](helpers.yaml) | The six helpers, for reference: made in the UI, not a package. |
| [`dashboard_card.yaml`](dashboard_card.yaml) | The card on the Mobile dashboard's Outside view. |

## How it fits together

- The Festavia is on the **Hue Bridge Pro**. HA's Hue integration gives it a
  parent light, `light.festavia`, and five segment lights,
  `light.festavia_segment_1` to `_5`. A segment takes a colour, not a brightness.
- **A look** is picked in `input_select.festavia_look`. `Festavia: controls` runs
  `script.festavia_apply_look`, which either paints the five segments in one
  `scene.apply` (a palette) or turns on one of the light's own effects with a
  colour (an effect). An effect replaces the palette.
- **Auto** is Ice when `weather.altdorf_ur` reports snow, Classic otherwise.
- **The chase** only runs on palettes. It reads each segment's `xy_color` and
  writes it to the next one. xy round-trips through the bridge unchanged, and RGB
  doesn't, so reading xy keeps the palette from drifting over an evening.
- **The rotation** starts at sunset, or from the Rotate looks button, and runs
  while the Festavia is on. It changes `input_select.festavia_look`, and the
  controls automation applies each new look.
- The segments are left out of the recorder (`light.festavia_segment_*` under
  `recorder: exclude: entity_globs:` in `configuration.yaml`): the chase changes
  all five every few seconds.

## Things that bit

- **Leaving home turned the Festavia off.** `script.turn_off_all_lights` targets
  the Outside area and excluded `light.festavia`, but the five segments are in
  that area too. Switching all five segments off turns the whole string off; one
  segment only makes it blink in HA's state. The script now excludes the segments
  as well (tests/test_festavia.py keeps it that way).
- **The chase wiped effects.** The bridge confirms an effect about a second after
  it was set. A chase step in that gap saw `effect: off`, repainted the segments
  and cancelled the effect. `apply_look` now ends with a 2 s delay, and the chase
  doesn't run while `apply_look` does.
- **Effect speed** can't be set from HA. The Hue app can, and so can its animated
  scenes, which need the Festavia in a Hue room or zone.
- **Outdoors:** the string is IP54. Its power supply is IP20 and must stay dry.

## Adding a look

1. Add it to `palettes` (five RGB colours, segment 1 first) or `effects` (an
   effect from the light's `effect_list` plus at most one colour) in
   `festavia_apply_look`.
2. Add the same name to the options of `input_select.festavia_look`.
3. Update both copies here; `task test` checks they agree.
