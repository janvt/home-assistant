"""The Weather dashboard (`dashboard-weather`), built from `locations.py`.

`build()` returns the whole dashboard config. Unlike the Mobile dashboard,
this one is owned by the script end to end: a card added in the UI is gone
after the next sync.

Views: an Overview (one section per location and mountain, plus comparison
graphs), then one sub-page per location and mountain, and one for earthquakes.
"""
from __future__ import annotations

import runpy
from pathlib import Path
from typing import Any

_loc = runpy.run_path(str(Path(__file__).resolve().parent / "locations.py"))
LOCATIONS: list[dict[str, Any]] = _loc["LOCATIONS"]
MOUNTAINS: list[dict[str, Any]] = _loc["MOUNTAINS"]
IMIS: dict[str, dict[str, Any]] = _loc["IMIS"]
RIVERS: list[dict[str, Any]] = _loc["RIVERS"]
POLLEN_TYPES: list[str] = _loc["POLLEN_TYPES"]
EARTHQUAKES: dict[str, Any] = _loc["EARTHQUAKES"]

DASHBOARD = "dashboard-weather"
BASE = f"/{DASHBOARD}"
WARN_LEVELS = ["yellow", "orange", "red"]
# The trigger template sensor in packages/snowfall.yaml.
LAST_SNOWFALL = "sensor.gemsstock_last_snowfall"
# MeteoSwiss's snowfall forecast per point: sensor suffix, column heading.
SNOW_PERIODS = [("snow_tonight", "Tonight"), ("snow_next_24_hours", "24 h"), ("snow_next_48_hours", "48 h"),
                ("snow_until_the_day_after_tomorrow", "Until day after tomorrow")]
# What makes a ski day: the limits of the Bluebird tomorrow and Ptarmigan pills
# (dashboards/mobile-alerts/pills.py). Heading of the snow column, days ahead,
# sensor suffixes for snow, sun and gusts, then the least snow (mm of water), the
# least sun (h) and the gusts to stay under (km/h).
SKI_DAYS = [
    dict(snow="Snow tonight", ahead=1, min_snow=20, min_sun=4.5, max_gust=40,
         sensors=("snow_tonight", "sunshine_tomorrow_9_15", "strongest_gust_tomorrow_9_15")),
    dict(snow="Snow until then", ahead=2, min_snow=15, min_sun=2, max_gust=40,
         sensors=("snow_until_the_day_after_tomorrow", "sunshine_day_after_tomorrow_9_15",
                  "strongest_gust_day_after_tomorrow_9_15")),
]
IMIS_NAMES = {"snow_height": "Snow depth", "new_snow_1d": "New snow 24 h", "air_temperature": "Air temp",
              "snow_surface_temperature": "Snow surface", "humidity": "Humidity", "wind_speed": "Wind",
              "wind_gust": "Gusts", "wind_direction": "Direction"}


# ── card helpers ────────────────────────────────────────────────────────────
def nav(path: str) -> dict[str, Any]:
    return {"action": "navigate", "navigation_path": f"{BASE}/{path}"}


def tile(entity: str, name: str | None = None, **extra: Any) -> dict[str, Any]:
    card = {"type": "tile", "entity": entity, "vertical": True}
    if name:
        card["name"] = name
    card.update(extra)
    return card


def gauge(entity: str, name: str, maximum: int, steps: list[int]) -> dict[str, Any]:
    colours = ["#43a047", "#fdd835", "#fb8c00", "#e53935"]
    return {"type": "gauge", "entity": entity, "name": name, "min": 0, "max": maximum, "needle": True,
            "segments": [{"from": f, "color": c} for f, c in zip(steps, colours)]}


def hist(entities: list[str], title: str, hours: int = 48) -> dict[str, Any]:
    return {"type": "history-graph", "title": title, "hours_to_show": hours,
            "entities": [{"entity": e} for e in entities]}


def cam(entity: str, **extra: Any) -> dict[str, Any]:
    card = {"type": "picture-entity", "entity": entity, "camera_view": "auto", "show_state": False, "show_name": True}
    card.update(extra)
    return card


def sensor(loc: dict[str, Any], key: str) -> str:
    return f"sensor.{loc['station']}_{key}"


def slug(loc: dict[str, Any]) -> str:
    """The MeteoSwiss entry's slug: its forecast sensors are sensor.<slug>_*."""
    return loc["weather"].split(".")[1]


def radar(place_slug: str, kind: str) -> str:
    """MeteoSwiss's weather radar for an entry: rain_rate, rain_last_hour, hail_probability or hail_size."""
    return f"sensor.{place_slug}_radar_{kind}"


def radar_loop(place_slug: str) -> dict[str, Any]:
    """The animated rain radar, the last 20 minutes over 60 km around the place."""
    return cam(f"image.{place_slug}_radar_loop", name="Rain radar, last 20 min", tap_action={"action": "more-info"},
               grid_options={"columns": 12})


def hail_tile(place_slug: str, **extra: Any) -> dict[str, Any]:
    """Hail probability, shown only while the radar sees any."""
    e = radar(place_slug, "hail_probability")
    return tile(e, "Hail", visibility=[{"condition": "numeric_state", "entity": e, "above": 0}], **extra)


def radar_cards(place_slug: str) -> list[dict[str, Any]]:
    return [tile(radar(place_slug, "rain_rate"), "Rain now (radar)"),
            tile(radar(place_slug, "rain_last_hour"), "Rain last hour (radar)"),
            tile(radar(place_slug, "hail_probability"), "Hail chance (radar)"),
            tile(radar(place_slug, "hail_size"), "Hail size (radar)")]


def today_heading(place_slug: str, tap: dict[str, Any] | None = None) -> dict[str, Any]:
    """Today's forecast high, low, rain and sunshine, as badges on a subtitle."""
    def badge(key: str, icon: str) -> dict[str, Any]:
        b = {"type": "entity", "entity": f"sensor.{place_slug}_{key}", "show_state": True, "show_icon": True,
             "icon": icon}
        if tap:
            b["tap_action"] = tap
        return b
    return {"type": "heading", "heading": "Today", "heading_style": "subtitle", "icon": "mdi:calendar-today",
            "badges": [badge("highest_temperature_today", "mdi:thermometer-high"),
                       badge("lowest_temperature_today", "mdi:thermometer-low"),
                       badge("precipitation_today", "mdi:weather-rainy"),
                       badge("sunshine_today", "mdi:weather-sunny")]}


def today_cards(place_slug: str) -> list[dict[str, Any]]:
    """Today's forecast, and the lowest freezing level of the next two days."""
    low = f"sensor.{place_slug}_lowest_freezing_level_next_48_hours"
    return [{"type": "heading", "heading": "Today & next 48 h", "icon": "mdi:calendar-today"},
            tile(f"sensor.{place_slug}_highest_temperature_today", "High today", icon="mdi:thermometer-high"),
            tile(f"sensor.{place_slug}_lowest_temperature_today", "Low today", icon="mdi:thermometer-low"),
            tile(f"sensor.{place_slug}_precipitation_today", "Rain today", icon="mdi:weather-rainy"),
            tile(f"sensor.{place_slug}_sunshine_today", "Sun today", icon="mdi:weather-sunny"),
            tile(low, "Lowest freezing level (48 h)", icon="mdi:snowflake-melt"),
            {"type": "markdown", "content":
                "{% set at = state_attr('" + low + "','at') %}<small>{% if at %}Lowest "
                "{{ (at|as_datetime|as_local).strftime('%a %H:%M') }}. {% endif %}Today's values are MeteoSwiss's "
                "forecast for the whole day, the hours already past included.</small>"}]


def details_button(title: str, tap: dict[str, Any]) -> dict[str, Any]:
    return {"type": "button", "name": f"{title} details", "icon": "mdi:chevron-right-circle-outline",
            "show_state": False, "tap_action": tap, "grid_options": {"columns": 12, "rows": 1}}


# ── MeteoSwiss warnings ─────────────────────────────────────────────────────
def _warn_visible(s: str) -> list[dict[str, Any]]:
    return [{"condition": "state", "entity": f"sensor.{s}_weather_warning_next_24_hours", "state": WARN_LEVELS}]


def warn_tile(s: str, tap: dict[str, Any] | None = None) -> dict[str, Any]:
    card = {"type": "tile", "entity": f"sensor.{s}_weather_warning_next_24_hours", "name": "Warning (24 h)",
            "icon": "mdi:alert-octagram", "vertical": True, "visibility": _warn_visible(s)}
    if tap:
        card["tap_action"] = tap
    return card


def warn_markdown(s: str) -> dict[str, Any]:
    e = f"sensor.{s}_weather_warning_next_24_hours"
    return {"type": "markdown", "visibility": _warn_visible(s), "content":
            "{% for w in state_attr('" + e + "','warnings') or [] %}"
            "{% set on = w.onset|as_datetime|as_local %}{% set off = w.expires|as_datetime|as_local %}"
            "<ha-alert alert-type=\"{{ 'error' if w.level == 'red' else 'warning' }}\" title=\"{{ w.event }} · {{ w.level }}\">"
            "{{ w.region }} · {{ ('until ' ~ off.strftime('%a %H:%M')) if on <= now() else "
            "('from ' ~ on.strftime('%a %H:%M') ~ ' to ' ~ off.strftime('%a %H:%M')) }}<br>"
            "{{ w.description | replace('\\n', '<br>') }}</ha-alert>"
            "{% endfor %}"}


# ── sections ────────────────────────────────────────────────────────────────
def overview_section(loc: dict[str, Any]) -> dict[str, Any]:
    t = nav(loc["path"])
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": loc["title"], "heading_style": "title", "icon": loc["icon"], "tap_action": t,
         "badges": [{"type": "entity", "entity": sensor(loc, "temperature"), "show_state": True,
                     "show_icon": True, "tap_action": t}]},
        {"type": "weather-forecast", "entity": loc["weather"], "forecast_type": "daily", "show_current": True,
         "show_forecast": True, "tap_action": t},
        today_heading(slug(loc), t),
        warn_tile(slug(loc), t),
        *([cam(loc["cams"][0], tap_action={"action": "more-info"})] if loc.get("cams") else []),
        tile(sensor(loc, "wind_speed"), "Wind", tap_action=t),
        tile(sensor(loc, "wind_speed_max"), "Gusts", tap_action=t),
        tile(radar(slug(loc), "rain_rate"), "Rain now", tap_action=t),
        tile(radar(slug(loc), "rain_last_hour"), "Rain last hour", tap_action=t),
        tile(sensor(loc, "humidity"), "Humidity", tap_action=t),
        hail_tile(slug(loc), tap_action=t),
        tile(sensor(loc, "snow_depth"), "Snow on the ground", icon="mdi:snowflake", tap_action=t,
             visibility=[{"condition": "numeric_state", "entity": sensor(loc, "snow_depth"), "above": 0}]),
        *([tile(f"sensor.slf_avalanche_danger_level_{loc['slf']}", "Avalanche danger", tap_action=t)]
          if loc.get("slf") else []),
        *([tile(f"sensor.slf_imis_{loc['imis'][0]}_snow_height", f"Snow {IMIS[loc['imis'][0]]['name']} (measured)",
                icon="mdi:snowflake", tap_action=t)] if loc.get("imis") else []),
        *[tile(f"sensor.{k}_snow_depth", f"{n} snow", icon="mdi:snowflake", tap_action=t)
          for k, n in loc.get("lifts", [])[:1]],
        *[tile(f"sensor.{k}_lifts_open", f"{n} lifts open", icon="mdi:gondola", tap_action=t)
          for k, n in loc.get("lifts", [])],
        details_button(loc["title"], t),
    ]}


def compare_section() -> dict[str, Any]:
    def g(entities: list[str], title: str, columns: int) -> dict[str, Any]:
        return dict(hist(entities, title), grid_options={"columns": columns})
    return {"type": "grid", "column_span": 4, "cards": [
        {"type": "heading", "heading": "Compare locations", "heading_style": "title", "icon": "mdi:compare-horizontal"},
        g([sensor(l, "temperature") for l in LOCATIONS], "Temperature (48 h)", 12),
        g([sensor(l, "wind_speed_max") for l in LOCATIONS], "Gusts (48 h)", 6),
        g([radar(slug(l), "rain_rate") for l in LOCATIONS], "Rain rate, radar (48 h)", 6),
        g([sensor(l, "sun_irradiation") for l in LOCATIONS], "Irradiation (48 h)", 6),
        g([sensor(l, "pressure_qnh") for l in LOCATIONS], "Pressure QNH (48 h)", 6),
    ]}


def lifts_markdown(k: str) -> str:
    """The sector's lifts, open or closed with their rides, from the entities
    of the sector's device, so that a lift the site adds shows up by itself."""
    return (
        "{% set ns = namespace(rows=[]) %}"
        "{% for e in device_entities(device_id('binary_sensor." + k + "_open'))"
        " | select('match', 'binary_sensor\\.') | reject('eq', 'binary_sensor." + k + "_open') %}"
        "{% if state_attr(e, 'first_ride') is not none or state_attr(e, 'kind') %}"
        "{% set ns.rows = ns.rows + ['| ' ~ ('🟢' if is_state(e, 'on') else '⚪') ~ ' | '"
        " ~ state_attr(e, 'friendly_name').split(' ', 1)[1] ~ ' | ' ~ (state_attr(e, 'kind') or '') ~ ' | '"
        " ~ (state_attr(e, 'first_ride') or '–') ~ '–' ~ (state_attr(e, 'last_ride') or '–') ~ ' |'] %}"
        "{% endif %}{% endfor %}"
        "| | Lift | | Rides |\n|:-:|:--|:--|:--|\n{{ ns.rows | join('\n') }}"
    )


def lift_sections(loc: dict[str, Any]) -> list[dict[str, Any]]:
    """Andermatt Live: what the resort's Live Dashboard says is running."""
    out = []
    for k, name in loc.get("lifts", []):
        def e(x: str) -> str:
            return f"sensor.{k}_{x}"
        out.append({"type": "grid", "cards": [
            {"type": "heading", "heading": f"Lifts {name}", "icon": "mdi:gondola",
             "badges": [{"type": "entity", "entity": f"binary_sensor.{k}_open", "show_state": True,
                         "show_icon": True}]},
            tile(e("lifts_open"), "Lifts open", icon="mdi:gondola", state_content=["state", "total"]),
            tile(e("slopes_open"), "Slopes open", icon="mdi:ski", state_content=["state", "total"]),
            tile(e("slopes_open_length"), "Slopes open", icon="mdi:map-marker-distance"),
            tile(e("snow_depth"), "Snow depth", icon="mdi:snowflake"),
            tile(e("new_snow_24_h"), "New snow 24 h", icon="mdi:snowflake-alert"),
            {"type": "markdown", "grid_options": {"columns": 12}, "content": lifts_markdown(k)},
            hist([e("lifts_open"), e("slopes_open")], "Open (48 h)"),
            hist([e("snow_depth")], "Snow depth (30 days)", 720)]})
    return out


def snow_forecast_table(points: list[tuple[str, str]]) -> str:
    """MeteoSwiss's forecast snowfall at each point, with its lowest freezing
    level in the next 48 hours: one row per point."""
    head = "| | " + " | ".join(h for _, h in SNOW_PERIODS) + " | Lowest freezing level |\n"
    head += "|:--|" + "--:|" * (len(SNOW_PERIODS) + 1) + "\n"
    rows = []
    for p, name in points:
        cells = [f"{{{{ states('sensor.{p}_{k}') }}}} {{{{ state_attr('sensor.{p}_{k}', 'unit_of_measurement') or '' }}}}"
                 for k, _ in SNOW_PERIODS]
        cells.append(f"{{{{ states('sensor.{p}_lowest_freezing_level_next_48_hours') | float(0) | round(0) | int }}}} m")
        rows.append(f"| {name} | " + " | ".join(cells) + " |")
    return (head + "\n".join(rows) + "\n\n<small>MeteoSwiss's local forecast; Gemsstock is its point at "
            "Pizzo Centrale (2999 m), next to the summit.</small>")


# ── precipitation range (packages/precipitation_range.yaml) ─────────────────
# An amount in mm: "0", "0.4", "13"; a dash for one MeteoSwiss hasn't published.
MM = ("{%- macro mm(x) -%}{{ '–' if x is none else '0' if x < 0.05 else '%.1f' | format(x) if x < 9.95 "
      "else '%.0f' | format(x) }}{%- endmacro -%}")
NO_RANGE = "MeteoSwiss's precipitation range isn't available right now."


def range_sensor(place_slug: str) -> str:
    return f"sensor.{place_slug}_precipitation_range"


def range_note(place_slug: str, text: str) -> str:
    e = range_sensor(place_slug)
    return ("\n\n<small>" + text + " Forecast run: {{ (states('" + e + "') | as_datetime | as_local)"
            ".strftime('%a %H:%M') }}.</small>")


def daily_range_card(place_slug: str) -> dict[str, Any]:
    """Every forecast day's expected precipitation with its likely low and high."""
    return {"type": "markdown", "grid_options": {"columns": 12}, "content": (
        MM + "{%- set days = (state_attr('" + range_sensor(place_slug) + "', 'daily') or []) "
        "| selectattr('date', 'ge', now().date() | string) | list -%}"
        "{% if days %}| Rain or snow | Expected | Likely range |\n|:--|--:|--:|\n"
        "{% for d in days %}| {{ strptime(d.date, '%Y-%m-%d').strftime('%a %-d %b') }} | {{ mm(d.expected) }} mm "
        "| {{ mm(d.low) }}–{{ mm(d.high) }} mm |\n{% endfor %}"
        + range_note(place_slug, "8 times out of 10 the amount falls within the range. Snow counts as water: "
                                 "1 mm is very roughly 1 cm.")
        + "{% else %}" + NO_RANGE + "{% endif %}")}


def hourly_range_card(place_slug: str) -> dict[str, Any]:
    """The next 12 hours: what is expected, and how wet each could turn."""
    return {"type": "markdown", "grid_options": {"columns": 12}, "content": (
        MM + "{%- set hours = ((state_attr('" + range_sensor(place_slug) + "', 'hourly') or []) "
        "| selectattr('datetime', 'ge', utcnow().strftime('%Y-%m-%dT%H:00:00+00:00')) | list)[:12] -%}"
        "{% if not hours %}" + NO_RANGE +
        "{% elif hours | rejectattr('high', 'eq', 0) | list | count == 0 %}"
        "Dry for the next {{ hours | count }} hours, even at the high end of the forecast."
        "{% else %}| Next hours | Expected | Could reach |\n|:--|--:|--:|\n"
        "{% for h in hours %}| {{ (h.datetime | as_datetime | as_local).strftime('%H:%M') }} | {{ mm(h.expected) }} mm "
        "| {{ mm(h.high) }} mm |\n{% endfor %}"
        + range_note(place_slug, "Only 1 hour in 10 gets wetter than \"could reach\". Don't add these up: "
                                 "not every hour will be that wet.")
        + "{% endif %}")}


def range_comparison(points: list[tuple[str, str]], days: int = 5) -> str:
    """The next days' precipitation at several points: a row per day, a column per point."""
    cells = "".join(
        " {% set d = (state_attr('" + range_sensor(p) + "', 'daily') or []) | selectattr('date', 'eq', day.date() "
        "| string) | list | first | default(none) %}"
        "{% if d %}{{ mm(d.expected) }} ({{ mm(d.low) }}–{{ mm(d.high) }}){% else %}–{% endif %} |"
        for p, _ in points)
    return (MM + "| Rain or snow, mm | " + " | ".join(n for _, n in points) + " |\n|:--|" + "--:|" * len(points) + "\n"
            "{% for i in range(" + str(days) + ") %}{% set day = now() + timedelta(days=i) %}"
            "| {{ day.strftime('%a %-d %b') }} |" + cells + "\n{% endfor %}"
            "\n<small>Expected (likely low–high). Rain and snow together, as water: where it is cold enough, "
            "1 mm is very roughly 1 cm of snow.</small>")


# ── ski days ────────────────────────────────────────────────────────────────
def ski_days_table(day: dict[str, Any], places: list[tuple[str, str]]) -> str:
    """One day at each place, with what is good enough in bold and a tick
    where snow, sun and wind all are."""
    snow, sun, gust = day["sensors"]

    def value(p: str, key: str) -> str:
        return f"states('sensor.{p}_{key}') | float(none)"
    head = ("**{{ (now() + timedelta(days=" + str(day["ahead"]) + ")).strftime('%A') }}**\n\n"
            f"| | {day['snow']} | Sun 9–15 | Gusts 9–15 |\n|:--|--:|--:|--:|\n")
    rows = []
    for p, name in places:
        rows.append(
            "{% set snow = " + value(p, snow) + " -%}{%- set sun = " + value(p, sun) + " -%}"
            "{%- set gust = " + value(p, gust) + " -%}"
            "{%- set ok = [snow is not none and snow >= " + str(day["min_snow"]) + ", sun is not none and sun >= "
            + str(day["min_sun"]) + ", gust is not none and gust < " + str(day["max_gust"]) + "] -%}"
            "| " + name + "{{ ' ✅' if ok | select | list | count == 3 }} "
            "| {{ cell(snow, 'mm', ok[0]) }} | {{ cell(sun, 'h', ok[1]) }} | {{ cell(gust, 'km/h', ok[2]) }} |\n")
    return ("{%- macro cell(x, unit, ok) -%}{%- set b = '**' if ok else '' -%}"
            "{{ '–' if x is none else b ~ (x | round(0) | int if unit != 'h' else x | round(1)) ~ ' ' ~ unit ~ b }}"
            "{%- endmacro -%}" + head + "".join(rows)
            + f"\n<small>Bold is good enough: {day['min_snow']} mm of snow (as water, very roughly "
            f"{day['min_snow']} cm), {day['min_sun']} h of sun, gusts under {day['max_gust']} km/h.</small>")


def ski_days_section() -> dict[str, Any]:
    """How close each mountain is to a bluebird day, tomorrow and the day after."""
    places = [("andermatt", "Andermatt"), *[(m["slug"], m["title"]) for m in MOUNTAINS]]
    return {"type": "grid", "column_span": 4, "cards": [
        {"type": "heading", "heading": "Ski days", "heading_style": "title", "icon": "mdi:ski"},
        *[{"type": "markdown", "grid_options": {"columns": 24}, "content": ski_days_table(d, places)}
          for d in SKI_DAYS]]}


def snow_forecast_section(loc: dict[str, Any]) -> dict[str, Any]:
    """What comes next, from MeteoSwiss and the SLF, and when it last snowed."""
    points = loc["snow_forecast"]

    def slf(x: str) -> str:
        return f"sensor.slf_avalanche_{x}_{loc['slf']}"
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": "Snow forecast", "icon": "mdi:weather-snowy-heavy"},
        tile(slf("new_snow_forecast"), "New snow forecast (SLF)", icon="mdi:snowflake-alert"),
        tile(slf("snowfall_limit"), "Snowfall limit (SLF)", icon="mdi:arrow-collapse-down"),
        tile(slf("new_snow_last_24h"), "New snow 24 h (SLF)", icon="mdi:snowflake"),
        tile(LAST_SNOWFALL, "Last snowfall Gemsstock", icon="mdi:calendar-clock",
             state_content=["state", "new_snow"]),
        {"type": "markdown", "grid_options": {"columns": 12}, "content": snow_forecast_table(points)},
        {"type": "markdown", "grid_options": {"columns": 12}, "content": range_comparison(points)},
        hist([f"sensor.{p}_snow_next_48_hours" for p, _ in points], "Snowfall next 48 h, as forecast (7 days)",
             168)]}


def slf_section(sfx: str) -> dict[str, Any]:
    def e(x: str) -> str:
        return f"sensor.slf_avalanche_{x}_{sfx}"
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": "Avalanche bulletin (SLF)", "icon": "mdi:alert-octagon-outline"},
        tile(e("danger_level"), "Danger level", state_content=["state", "valid_to"]),
        tile(e("region"), "Warning region"),
        *[tile(e(f"problem_{i}"), f"Problem {i}") for i in (1, 2, 3)],
        {"type": "markdown", "content":
            "{% set s = '" + e("danger_level") + "' %}{% if state_attr(s,'active') %}{{ state_attr(s,'danger_text') }}"
            "\n\n<small>Published {{ state_attr(s,'publication_time') }} · next update {{ state_attr(s,'next_update') }}"
            "</small>{% else %}No bulletin issued for {{ state_attr(s,'region') }} at the moment.{% endif %}"},
        hist([e("danger_level")], "Danger level (30 days)", 720)]}


def imis_section(sfx: str) -> dict[str, Any]:
    station = IMIS[sfx]
    pre = f"sensor.slf_imis_{sfx}_"
    have = station["sensors"]
    cards = [{"type": "heading", "heading": f"IMIS {station['name']} · {station['elevation']} m", "icon": "mdi:antenna"}]
    cards += [tile(pre + k, IMIS_NAMES[k]) for k in have]
    if "snow_height" in have:
        cards.append(hist([pre + "snow_height"], "Snow depth (30 days)", 720))
    cards.append(hist([pre + k for k in ("air_temperature", "snow_surface_temperature") if k in have],
                      "Temperature (72 h)", 72))
    cards.append(hist([pre + k for k in ("wind_speed", "wind_gust") if k in have], "Wind & gusts (48 h)"))
    return {"type": "grid", "cards": cards}


def normals_section(loc: dict[str, Any]) -> dict[str, Any]:
    """Today and this month against the station's 1991-2020 normals."""
    def e(key: str) -> str:
        return sensor(loc, key)
    record = e("record_high_for_the_date")
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": "Compared to normal (1991–2020)", "icon": "mdi:chart-bell-curve"},
        tile(e("high_vs_normal"), "Today's high", state_content=["state", "high", "normal_high"]),
        tile(e("low_vs_normal"), "Tonight's low", state_content=["state", "low", "normal_low"]),
        tile(record, "Record high", state_content=["state", "year"]),
        tile(record, "Record low", icon="mdi:thermometer-low", state_content=["record_low", "record_low_year"]),
        tile(e("month_vs_normal"), "Month", state_content=["state", "mean", "normal_mean"]),
        tile(e("month_s_rain_vs_normal"), "Month's rain", icon="mdi:weather-rainy",
             state_content=["state", "rain", "normal_rain"]),
        tile(e("month_s_sunshine_vs_normal"), "Month's sunshine", icon="mdi:weather-sunny",
             state_content=["state", "sunshine", "normal_sunshine"]),
        hist([e("high_vs_normal"), e("low_vs_normal")], "Day against normal (30 days)", 720)]}


def foehn_section(loc: dict[str, Any]) -> dict[str, Any]:
    """MeteoSwiss's measured Föhn index, and the outlook from the pressure across the Alps."""
    s = slug(loc)
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": "Föhn", "icon": "mdi:weather-windy-variant"},
        tile(sensor(loc, "fohn"), "Föhn index (measured)", icon="mdi:weather-windy"),
        tile(f"sensor.{s}_fohn_outlook", "Outlook", icon="mdi:crystal-ball"),
        tile(f"sensor.{s}_fohn_pressure_difference", "Lugano − Kloten", icon="mdi:gauge"),
        {"type": "markdown", "content": "<small>South föhn from 4 hPa more pressure in Lugano than Kloten, strong "
                                        "from 8. Negative values mean north föhn (Ticino side).</small>"},
        hist([f"sensor.{s}_fohn_pressure_difference"], "Pressure difference (48 h)"),
        hist([sensor(loc, "fohn")], "Föhn index (48 h)")]}


def pollen_section(station: str, prefix: str) -> dict[str, Any]:
    """Hourly concentrations (pollen/m³) from the MeteoSwiss pollen station."""
    def e(kind: str) -> str:
        return f"sensor.{prefix}_{kind}"
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": f"Pollen ({station})", "icon": "mdi:flower-pollen"},
        *[tile(e(k), k.capitalize(), icon="mdi:flower-pollen") for k in POLLEN_TYPES],
        {"type": "markdown", "content": "<small>Hourly pollen/m³. MeteoSwiss's 'strong' class starts at 70 for hazel, "
                                        "alder and birch, 50 for grasses, 100 for ash (daily means).</small>"},
        hist([e("birch"), e("grasses"), e("hazel")], "Birch, grasses, hazel (7 days)", 168)]}


def lightning_section(name: str) -> dict[str, Any]:
    """Blitzortung: strikes within its radius (100 km) over its time window (2 h)."""
    def e(x: str) -> str:
        return f"sensor.{name}_lightning_{x}"
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": "Lightning (Blitzortung)", "icon": "mdi:weather-lightning"},
        tile(e("counter"), "Strikes (100 km, 2 h)", icon="mdi:flash"),
        tile(e("distance"), "Last strike", icon="mdi:map-marker-distance"),
        tile(e("azimuth"), "Direction", icon="mdi:compass-outline"),
        hist([e("counter")], "Strikes (48 h)")]}


def river_entity(river: dict[str, Any], condition: str) -> str:
    return f"sensor.{river['slug']}_{condition}"


def danger_level(river: dict[str, Any]) -> str:
    """Template: FOEN's flood danger level (1-5) for the current discharge."""
    return ("{% set q = states('" + river_entity(river, "discharge") + "')|float(0) %}"
            "{% set ns = namespace(l=1) %}{% for t in " + str(river["danger"]) + " %}"
            "{% if q >= t %}{% set ns.l = loop.index + 1 %}{% endif %}{% endfor %}{{ ns.l }}")


def river_trend(river: dict[str, Any]) -> str:
    """Rising, falling or steady: now against the 24-hour mean (FOEN's own attribute)."""
    main = river["conditions"][0]
    e = river_entity(river, main)
    if main == "level":  # a lake: centimetres, not percent
        return ("{% set d = (states('" + e + "')|float(0) - state_attr('" + e + "','mean_24h')|float(0)) * 100 %}"
                "<small>{{ '↗ rising' if d >= 2 else ('↘ falling' if d <= -2 else '→ steady') }} "
                "({{ d|round(0)|int }} cm against the 24 h mean)</small>")
    return ("{% set q = states('" + e + "')|float(0) %}{% set m = state_attr('" + e + "','mean_24h')|float(0) %}"
            "{% set p = ((q / m - 1) * 100) if m > 0 else 0 %}"
            "<small>{{ '↗ rising' if p >= 10 else ('↘ falling' if p <= -10 else '→ steady') }} "
            "({{ '+' if p > 0 }}{{ p|round(0)|int }} % against the 24 h mean of {{ m|round(1) }} m³/s)</small>")


def rivers_section() -> dict[str, Any]:
    cards = [{"type": "heading", "heading": "Rivers (FOEN)", "heading_style": "title", "icon": "mdi:waves"}]
    for r in RIVERS:
        cards.append({"type": "heading", "heading": r["title"], "heading_style": "subtitle", "icon": "mdi:waves-arrow-up"})
        names = {"discharge": "Discharge", "level": "Water level", "temperature": "Water temperature"}
        cards += [tile(river_entity(r, c), names[c], state_content=["state", "max_24h"]) if c == "discharge"
                  else tile(river_entity(r, c), names[c]) for c in r["conditions"]]
        cards.append({"type": "markdown", "content": river_trend(r)})
        if r.get("danger"):
            cards.append({"type": "markdown", "content":
                "<small>Flood danger level " + danger_level(r) +
                " · level 2 from " + str(r["danger"][0]) + " m³/s · yearly mean " + str(r["mean"]) + " m³/s</small>"})
        main = r["conditions"][0]  # discharge, or level for a lake
        cards.append(dict(hist([river_entity(r, main)], f"{r['title']} {main} (7 days)", 168),
                          grid_options={"columns": 12}))
    return {"type": "grid", "column_span": 4, "cards": cards}


def forecast_cards(w: str) -> list[dict[str, Any]]:
    return [{"type": "heading", "heading": "Hourly forecast", "icon": "mdi:clock-outline"},
            {"type": "weather-forecast", "entity": w, "forecast_type": "hourly", "show_current": False,
             "show_forecast": True}]


# ── views ───────────────────────────────────────────────────────────────────
def location_view(loc: dict[str, Any]) -> dict[str, Any]:
    w = loc["weather"]
    return {"title": loc["title"], "path": loc["path"], "icon": loc["icon"], "type": "sections", "max_columns": 4,
            "subview": True, "back_path": f"{BASE}/overview", "sections": [
        {"type": "grid", "cards": [
            {"type": "heading", "heading": f"{loc['title']} – now", "heading_style": "title",
             "icon": "mdi:weather-partly-cloudy"},
            {"type": "markdown", "content": f"<small>Station: {loc['stations_text']}</small>"},
            warn_markdown(slug(loc)),
            {"type": "weather-forecast", "entity": w, "forecast_type": "daily", "show_current": True,
             "show_forecast": False},
            tile(sensor(loc, "temperature"), "Temperature"), tile(sensor(loc, "dew_point"), "Dew point"),
            tile(sensor(loc, "humidity"), "Humidity"), tile(sensor(loc, "pressure_qnh"), "Pressure (QNH)"),
            tile(sensor(loc, "temperature_5_cm_above_ground"), "Ground (5 cm)", icon="mdi:grass"),
            tile(sensor(loc, "snow_depth"), "Snow depth", icon="mdi:snowflake"),
            *([tile(f"sensor.{slug(loc)}_freezing_level", "Freezing level", icon="mdi:snowflake-thermometer")]
              if loc.get("freezing") else [])]},
        {"type": "grid", "cards": today_cards(slug(loc))},
        *([{"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Webcams", "icon": "mdi:webcam"},
            *[cam(c, grid_options={"columns": 12}) for c in loc["cams"]]]}] if loc.get("cams") else []),
        *([slf_section(loc["slf"])] if loc.get("slf") else []),
        *lift_sections(loc),
        *([snow_forecast_section(loc)] if loc.get("snow_forecast") else []),
        *[imis_section(x) for x in loc.get("imis", [])],
        *([lightning_section(loc["lightning"])] if loc.get("lightning") else []),
        normals_section(loc),
        *([foehn_section(loc)] if loc.get("foehn") else []),
        *([pollen_section(*loc["pollen"])] if loc.get("pollen") else []),
        {"type": "grid", "cards": [
            *forecast_cards(w),
            hourly_range_card(slug(loc)),
            {"type": "heading", "heading": "Daily forecast", "icon": "mdi:calendar-week"},
            {"type": "weather-forecast", "entity": w, "forecast_type": "daily", "show_current": False,
             "show_forecast": True},
            daily_range_card(slug(loc))]},
        {"type": "grid", "cards": [
            {"type": "heading", "heading": "Wind", "icon": "mdi:weather-windy"},
            gauge(sensor(loc, "wind_speed"), "Wind", 100, [0, 30, 60, 90]),
            gauge(sensor(loc, "wind_speed_max"), "Gusts", 150, [0, 50, 80, 110]),
            tile(sensor(loc, "wind_direction"), "Direction", icon="mdi:compass-outline"),
            hist([sensor(loc, "wind_speed"), sensor(loc, "wind_speed_max")], "Wind & gusts (48 h)")]},
        {"type": "grid", "cards": [
            {"type": "heading", "heading": "Sun, rain & hail", "icon": "mdi:weather-sunny"},
            radar_loop(slug(loc)),
            tile(sensor(loc, "sun_irradiation"), "Irradiation"), tile(sensor(loc, "10_minute_sun"), "Sun (10 min)"),
            *radar_cards(slug(loc)),
            tile(loc["rain"], f"Rain 10 min ({loc['rain_station']})"),
            {"type": "markdown", "content": "<small>Radar: MeteoSwiss's weather radar every 5 minutes, over this "
                                            "place's square kilometre. It sees rain start first. The rain of the last "
                                            "hour is the radar adjusted to the rain gauges (CombiPrecip); "
                                            f"the {loc['rain_station']} station's 10-minute total is measured.</small>"},
            hist([sensor(loc, "sun_irradiation")], "Irradiation (48 h)"),
            hist([radar(slug(loc), "rain_rate")], "Rain rate, radar (48 h)"),
            hist([radar(slug(loc), "rain_last_hour")], "Rain last hour, radar (48 h)"),
            hist([radar(slug(loc), "hail_probability")], "Hail chance, radar (48 h)"),
            hist([loc["rain"]], f"Rain per 10 min, {loc['rain_station']} (48 h)")]},
        {"type": "grid", "cards": [
            {"type": "heading", "heading": "Trends", "icon": "mdi:chart-line"},
            hist([sensor(loc, "temperature"), sensor(loc, "dew_point"), sensor(loc, "temperature_5_cm_above_ground")],
                 "Temperature, dew point & ground", 72),
            hist([sensor(loc, "snow_depth")], "Snow depth (30 days)", 720),
            hist([sensor(loc, "humidity")], "Humidity", 72),
            hist([sensor(loc, "pressure_qnh"), sensor(loc, "pressure_qff")], "Pressure", 72)]},
    ]}


def _mountain(m: dict[str, Any]) -> dict[str, Any]:
    return dict(m, path=f"mtn-{m['slug'].replace('_', '-')}", weather=f"weather.{m['slug']}",
                freezing=f"sensor.{m['slug']}_freezing_level",
                low_freezing=f"sensor.{m['slug']}_lowest_freezing_level_next_48_hours")


def mountain_section(m: dict[str, Any]) -> dict[str, Any]:
    m = _mountain(m)
    t = nav(m["path"])
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": f"{m['title']} · {m['elevation']} m", "heading_style": "title",
         "icon": m["icon"], "tap_action": t},
        {"type": "weather-forecast", "entity": m["weather"], "forecast_type": "daily", "show_current": True,
         "show_forecast": True, "tap_action": t},
        warn_tile(m["slug"], t),
        today_heading(m["slug"], t),
        tile(m["freezing"], "Freezing level", tap_action=t),
        tile(m["low_freezing"], "Lowest in 48 h", icon="mdi:snowflake-melt", tap_action=t),
        tile(radar(m["slug"], "rain_rate"), "Precipitation now", tap_action=t),
        hail_tile(m["slug"], tap_action=t),
        tile(m["weather"], "Wind / gusts", icon="mdi:weather-windy", state_content=["wind_speed", "wind_gust_speed"],
             tap_action=t),
        *([tile(f"sensor.slf_imis_{m['imis']}_air_temperature", "Measured temp", tap_action=t),
           tile(f"sensor.slf_imis_{m['imis']}_wind_gust", "Measured gusts", tap_action=t)] if m.get("imis") else []),
        details_button(m["title"], t),
    ]}


def mountain_view(m: dict[str, Any]) -> dict[str, Any]:
    m = _mountain(m)
    w = m["weather"]
    return {"title": m["title"], "path": m["path"], "icon": m["icon"], "type": "sections", "max_columns": 3,
            "subview": True, "back_path": f"{BASE}/overview", "sections": [
        {"type": "grid", "cards": [
            {"type": "heading", "heading": f"{m['title']} · {m['elevation']} m", "heading_style": "title",
             "icon": m["icon"]},
            {"type": "markdown",
             "content": "<small>Forecast for the summit altitude; current conditions are forecast, not measured, "
                        "except the radar's precipitation and hail over the summit.</small>"},
            warn_markdown(m["slug"]),
            {"type": "weather-forecast", "entity": w, "forecast_type": "daily", "show_current": True,
             "show_forecast": False},
            tile(m["freezing"], "Freezing level"),
            tile(w, "Temperature", icon="mdi:thermometer", state_content=["temperature"]),
            tile(w, "Wind / gusts", icon="mdi:weather-windy", state_content=["wind_speed", "wind_gust_speed"]),
            tile(w, "Cloud cover", icon="mdi:weather-cloudy", state_content=["cloud_coverage"]),
            radar_loop(m["slug"]),
            *radar_cards(m["slug"]),
            hist([m["freezing"]], "Freezing level (72 h)", 72),
            hist([radar(m["slug"], "rain_rate")], "Precipitation rate, radar (48 h)")]},
        {"type": "grid", "cards": today_cards(m["slug"])},
        *([imis_section(m["imis"])] if m.get("imis") else []),
        {"type": "grid", "cards": forecast_cards(w)},
        {"type": "grid", "cards": [
            {"type": "heading", "heading": "Daily forecast", "icon": "mdi:calendar-week"},
            {"type": "weather-forecast", "entity": w, "forecast_type": "daily", "show_current": False,
             "show_forecast": True},
            daily_range_card(m["slug"])]},
    ]}


def overview() -> dict[str, Any]:
    return {"title": "Overview", "path": "overview", "icon": "mdi:weather-partly-cloudy", "type": "sections",
            "max_columns": 4, "sections": [
        *[overview_section(l) for l in LOCATIONS],
        compare_section(),
        rivers_section(),
        earthquake_section(),
        ski_days_section(),
        {"type": "grid", "column_span": 4, "cards": [
            {"type": "heading", "heading": "Mountains & passes", "heading_style": "title",
             "icon": "mdi:image-filter-hdr"}]},
        *[mountain_section(m) for m in MOUNTAINS],
        {"type": "grid", "column_span": 4, "cards": [
            dict(hist([_mountain(m)["freezing"] for m in MOUNTAINS], "Freezing level (72 h)", 72),
                 grid_options={"columns": 12})]},
        data_section(),
    ]}


def data_section() -> dict[str, Any]:
    """What MeteoSwiss downloads, for all places together, and a switch per place to pause it."""
    first = slug(LOCATIONS[0])
    places = [(slug(l), l["title"]) for l in LOCATIONS] + [(m["slug"], m["title"]) for m in MOUNTAINS]
    return {"type": "grid", "column_span": 4, "cards": [
        {"type": "heading", "heading": "MeteoSwiss data", "heading_style": "title", "icon": "mdi:download-network"},
        dict(tile(f"sensor.{first}_downloaded_last_24_hours", "Downloaded, last 24 h"), grid_options={"columns": 6}),
        dict(tile(f"sensor.{first}_downloaded_this_month", "Downloaded this month"), grid_options={"columns": 6}),
        {"type": "markdown", "content": "<small>For all places together. Turning a place's switch off stops its "
                                        "downloads, warnings and radar included, until it is turned on again.</small>"},
        *[dict(tile(f"switch.{s}_downloads", t, vertical=False, features=[{"type": "toggle"}]),
               grid_options={"columns": 3}) for s, t in places],
        dict(hist([f"sensor.{first}_downloaded_this_month"], "Downloaded this month (30 days)", 720),
             grid_options={"columns": 12})]}


# ── earthquakes (SED) ───────────────────────────────────────────────────────
QUAKES_PATH = "earthquakes"


def quake(kind: str) -> str:
    """One of the SED entry's sensors: count, latest or latest_summary."""
    return f"sensor.{EARTHQUAKES['sensors'].format(kind)}"


# Every quake the entry knows, newest first. Its `time` is UTC without a zone.
_QUAKES = ("{% set qs = states.geo_location | selectattr('attributes.source','eq','" + EARTHQUAKES["source"] + "')"
           " | sort(attribute='attributes.time', reverse=true) | list %}")
_WHEN = "((g.attributes.time ~ '+00:00')|as_datetime|as_local).strftime('%a %d.%m. %H:%M')"
_ROW = ("| {{ " + _WHEN + " }} | {{ '%.1f'|format(g.attributes.magnitude|float(0)) }} | {{ g.attributes.place }} "
        "| {{ g.state|float(0)|round(0)|int }} | {{ g.attributes.depth_km }} |\n")
_HEAD = "| When | M | Where | km away | Depth km |\n|:--|--:|:--|--:|--:|\n"


def quake_table(where: str, limit: int, empty: str) -> str:
    """A markdown table of the quakes that pass `where` (a Jinja test on g), newest first."""
    return (_QUAKES + "{% set ns = namespace(r=[]) %}{% for g in qs if " + where + " %}{% set ns.r = ns.r + [g] %}"
            "{% endfor %}{% if ns.r %}" + _HEAD + "{% for g in ns.r[:" + str(limit) + "] %}" + _ROW +
            "{% endfor %}{% else %}" + empty + "{% endif %}")


def strongest() -> str:
    return ("{% set q = state_attr('" + quake("count") + "','strongest_quake') %}{% if q %}"
            "Strongest in " + str(EARTHQUAKES["days"]) + " days: **M {{ '%.1f'|format(q.magnitude) }}**, "
            "{{ q.place }}, {{ q.distance_km|round(0)|int }} km away, {{ q.depth_km }} km deep, "
            "{{ ((q.time ~ '+00:00')|as_datetime|as_local).strftime('%a %d.%m. %H:%M') }}{% endif %}")


def earthquake_section() -> dict[str, Any]:
    t = nav(QUAKES_PATH)
    return {"type": "grid", "column_span": 4, "cards": [
        {"type": "heading", "heading": "Earthquakes (SED)", "heading_style": "title", "icon": "mdi:vibrate",
         "tap_action": t},
        dict(tile(quake("latest_summary"), "Latest", icon="mdi:map-marker-alert", tap_action=t),
             grid_options={"columns": 6}),
        dict(tile(quake("count"), f"Within {EARTHQUAKES['radius']} km, {EARTHQUAKES['days']} days", tap_action=t),
             grid_options={"columns": 6}),
        {"type": "markdown", "content": "<small>" + strongest() + "</small>"},
        details_button("Earthquake", t)]}


def magnitude_scale() -> str:
    """What a magnitude means, in the integration's own words (SED's reference values)."""
    return ("{% set s = state_attr('" + quake("count") + "','magnitude_scale') or {} %}"
            "| Magnitude | Effect |\n|:--|:--|\n{% for k, v in s.items() if k != 'note' %}| {{ k }} | {{ v }} |\n"
            "{% endfor %}\n<small>{{ s.note }}</small>")


def earthquake_view() -> dict[str, Any]:
    r, d = EARTHQUAKES["radius"], EARTHQUAKES["days"]
    return {"title": "Earthquakes", "path": QUAKES_PATH, "icon": "mdi:vibrate", "type": "sections",
            "max_columns": 3, "subview": True, "back_path": f"{BASE}/overview", "sections": [
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": f"Earthquakes within {r} km", "heading_style": "title",
             "icon": "mdi:vibrate"},
            {"type": "map", "geo_location_sources": [EARTHQUAKES["source"]], "entities": ["zone.home"],
             "default_zoom": 7, "grid_options": {"columns": 12, "rows": 8}},
            {"type": "markdown", "content": "<small>Every quake the Swiss Seismological Service (SED, ETH "
                                            f"Zürich) located within {r} km of home in the last {d} days. "
                                            "From magnitude 3 the SED usually publishes a rapid assessment "
                                            "on seismo.ethz.ch.</small>"}]},
        {"type": "grid", "cards": [
            {"type": "heading", "heading": "Now", "icon": "mdi:clock-alert-outline"},
            tile(quake("latest_summary"), "Latest", icon="mdi:map-marker-alert", grid_options={"columns": 12}),
            tile(quake("latest"), "Latest at", icon="mdi:clock-alert-outline"),
            tile(quake("count"), f"Count ({d} days)"),
            {"type": "markdown", "content": strongest()},
            hist([quake("count")], f"Count ({d} days)", 24 * d)]},
        {"type": "grid", "column_span": 2, "cards": [
            {"type": "heading", "heading": "Magnitude 2 and up", "icon": "mdi:alert"},
            {"type": "markdown", "content": quake_table("g.attributes.magnitude|float(0) >= 2", 50,
                                                        f"None in the last {d} days.")}]},
        {"type": "grid", "cards": [
            {"type": "heading", "heading": "What a magnitude means", "icon": "mdi:information-outline"},
            {"type": "markdown", "content": magnitude_scale()}]},
        {"type": "grid", "column_span": 3, "cards": [
            {"type": "heading", "heading": "Latest 25", "icon": "mdi:format-list-bulleted"},
            {"type": "markdown", "content": quake_table("true", 25, "None located.")}]},
    ]}


def build() -> dict[str, Any]:
    return {"views": [overview(), *[location_view(l) for l in LOCATIONS], *[mountain_view(m) for m in MOUNTAINS],
                      earthquake_view()]}
