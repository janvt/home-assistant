"""The Weather dashboard (`dashboards/weather/`).

`build.py` writes the whole dashboard, so the failures to guard against are
the ones a dashboard shows as an empty or dead card rather than an error: a
"details" button or back arrow pointing at a view that isn't there, a place
left out of the comparison graphs, an IMIS station with no description, a
template that doesn't parse.
"""
from __future__ import annotations

import importlib.util
import json
import sys

import pytest
import yaml

from conftest import ROOT

HERE = ROOT / "dashboards" / "weather"


def _load(name: str):
    sys.path.insert(0, str(HERE))
    try:
        spec = importlib.util.spec_from_file_location(f"weather_{name}", HERE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(HERE))


build = _load("build")
CONFIG = build.build()
VIEWS = CONFIG["views"]


def _walk(node, key):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from _walk(v, key)
    elif isinstance(node, list):
        for item in node:
            yield from _walk(item, key)


def test_view_paths_are_unique_and_overview_comes_first() -> None:
    """The first view is what the dashboard opens on."""
    paths = [v["path"] for v in VIEWS]
    assert len(paths) == len(set(paths))
    assert paths[0] == "overview" and not VIEWS[0].get("subview")
    assert all(v.get("subview") for v in VIEWS[1:]), "only the Overview belongs in the top bar"


def test_every_link_lands_on_a_view() -> None:
    """A details button, a tapped tile or a back arrow to a missing path just
    shows an empty page."""
    paths = {f"{build.BASE}/{v['path']}" for v in VIEWS}
    targets = set(_walk(CONFIG, "navigation_path")) | set(_walk(CONFIG, "back_path"))
    assert targets, "no links found: the walk is broken"
    assert targets <= paths, f"links to nowhere: {sorted(targets - paths)}"


def test_every_place_has_a_page_and_an_overview_section() -> None:
    linked = set(_walk(VIEWS[0], "navigation_path"))
    for place in [*build.LOCATIONS, *[build._mountain(m) for m in build.MOUNTAINS]]:
        assert f"{build.BASE}/{place['path']}" in linked, place["title"]


def test_comparison_graphs_cover_every_location() -> None:
    compare = build.compare_section()
    for graph in compare["cards"][1:]:
        assert len(graph["entities"]) == len(build.LOCATIONS), graph["title"]


def test_imis_stations_are_described() -> None:
    """An IMIS suffix without an entry in IMIS would crash the build; one
    with an unknown sensor name would show a tile without a label."""
    used = [s for l in build.LOCATIONS for s in l.get("imis", [])] + \
           [m["imis"] for m in build.MOUNTAINS if m.get("imis")]
    assert used
    for sfx in used:
        station = build.IMIS[sfx]
        assert set(station["sensors"]) <= set(build.IMIS_NAMES), sfx
        assert station["name"] and station["elevation"] > 1000, sfx


def test_templates_parse() -> None:
    jinja2 = pytest.importorskip("jinja2")
    env = jinja2.Environment()
    for name in ("as_datetime", "as_local"):
        env.filters.setdefault(name, lambda value, *args: value)
    for content in _walk(CONFIG, "content"):
        try:
            env.parse(content)
        except jinja2.TemplateSyntaxError as err:
            pytest.fail(f"{err}: {content[:80]}")


def test_build_is_plain_json() -> None:
    """HA stores the config as JSON: a stray tuple or set would not survive."""
    assert json.loads(json.dumps(CONFIG)) == CONFIG


def test_rivers_are_well_formed() -> None:
    """The weather sync renames river sensors by unique id <station>_<condition>,
    so a condition HA doesn't know never gets a sensor, and a slug used twice
    would rename two stations onto one entity id. Danger thresholds must rise
    or the computed flood level is wrong."""
    slugs = [r["slug"] for r in build.RIVERS]
    assert len(slugs) == len(set(slugs))
    for r in build.RIVERS:
        assert r["conditions"] and set(r["conditions"]) <= {"discharge", "level", "temperature"}, r["title"]
        if r.get("danger"):
            assert r["danger"] == sorted(r["danger"]) and "discharge" in r["conditions"], r["title"]


def test_every_page_has_its_radar_loop() -> None:
    """Each place's page shows its own entry's radar loop, not another's."""
    pages = {v["path"]: v for v in VIEWS[1:]}
    places = [*build.LOCATIONS, *[build._mountain(m) for m in build.MOUNTAINS]]
    for place in places:
        entities = set(_walk(pages[place["path"]], "entity"))
        assert f"image.{place['weather'].split('.')[1]}_radar_loop" in entities, place["title"]


def test_earthquake_page_is_reachable_and_reads_the_entry() -> None:
    """The page sits behind the Overview's details button; its map finds the
    quakes by the entry's source, so a wrong source is an empty map, not an error."""
    linked = set(_walk(VIEWS[0], "navigation_path"))
    assert f"{build.BASE}/{build.QUAKES_PATH}" in linked
    page = next(v for v in VIEWS if v["path"] == build.QUAKES_PATH)
    maps = [c for c in _walk(page, "geo_location_sources")]
    assert maps == [[build.EARTHQUAKES["source"]]]


def test_earthquake_pill_matches_the_page() -> None:
    """The pill and the page are two files naming the same SED entry: re-adding
    the entry renames its sensors, and the pill's Details button opens the page.
    Changing one without the other leaves an unavailable row or a dead button."""
    import runpy
    pills = runpy.run_path(str(ROOT / "dashboards" / "mobile-alerts" / "pills.py"))
    assert pills["QUAKE"] == "sensor." + build.EARTHQUAKES["sensors"]
    assert pills["QUAKES_LINK"] == f"{build.BASE}/{build.QUAKES_PATH}"
    assert f"'{build.EARTHQUAKES['source']}'" in pills["FELT"]
    pill = next(p for p in pills["ALERTS"] if p["key"] == "earthquake_felt")
    assert pill["link"] == pills["QUAKES_LINK"]


# ── Snow forecast and last snowfall (in place of Bergfex) ───────────────────
def _snowfall() -> dict:
    return yaml.safe_load((ROOT / "packages" / "snowfall.yaml").read_text())["template"][0]


def _slugify(name: str) -> str:
    return "_".join(name.lower().split())


def test_last_snowfall_tile_reads_the_package_sensor() -> None:
    """The dashboard names the sensor by entity id, the package by its name:
    rename one and the tile shows 'Entity not available' for good."""
    sensor = _snowfall()["sensor"][0]
    assert build.LAST_SNOWFALL == f"sensor.{_slugify(sensor['name'])}"
    assert build.LAST_SNOWFALL in set(_walk(CONFIG, "entity"))


def test_last_snowfall_listens_to_a_sector_on_the_dashboard() -> None:
    """The trigger reads an Andermatt Live sector's new snow: a sector dropped
    from the dashboard (or renamed) leaves the date frozen, with no error."""
    trigger = _snowfall()["triggers"][0]
    sectors = {f"sensor.{k}_new_snow_24_h" for l in build.LOCATIONS for k, _ in l.get("lifts", [])}
    assert trigger["entity_id"] in sectors
    assert {"unavailable", "unknown"} <= set(trigger["not_from"]) & set(trigger["not_to"]), \
        "an outage would stamp today as a snowfall"


@pytest.mark.parametrize(("before", "after", "counts"), [
    ("0", "15", True),     # a fresh report of new snow
    ("2", "15", True),     # a new, different amount
    ("15", "15", False),   # an attribute-only change: not a new report
    ("2", "0", False),     # the report goes back to no new snow
    ("0", "0", False),
])
def test_only_a_new_report_of_new_snow_counts(before: str, after: str, counts: bool) -> None:
    """The resort repeats its last report for days: only a change to an amount
    above 0 is a snowfall, or the date would move every day."""
    jinja2 = pytest.importorskip("jinja2")
    cond = _snowfall()["conditions"][0]["value_template"]
    out = jinja2.Environment().from_string(cond).render(
        trigger={"to_state": {"state": after}, "from_state": {"state": before}})
    assert out.strip() == str(counts)


def test_snow_forecast_points_are_meteoswiss_entries() -> None:
    """Each row of the forecast table reads a MeteoSwiss entry's sensors by its
    slug: one that isn't a location or mountain is a row of 'unknown'."""
    known = {build.slug(l) for l in build.LOCATIONS} | {m["slug"] for m in build.MOUNTAINS}
    points = [p for l in build.LOCATIONS for p, _ in l.get("snow_forecast", [])]
    assert points
    assert set(points) <= known


# ── Precipitation range and ski days ────────────────────────────────────────
def _range_package() -> dict:
    return yaml.safe_load((ROOT / "packages" / "precipitation_range.yaml").read_text())["template"][0]


def _render(content: str, states: dict | None = None, attrs: dict | None = None) -> str:
    """The card's own template, with the parts of Home Assistant it uses."""
    jinja2 = pytest.importorskip("jinja2")
    import datetime as dt
    now = dt.datetime(2026, 12, 30, 19, 20, tzinfo=dt.timezone.utc)

    def to_float(value, default=0.0):
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
    env = jinja2.Environment()
    env.filters.update(float=to_float, as_datetime=dt.datetime.fromisoformat, as_local=lambda d: d)
    env.globals.update(now=lambda: now, utcnow=lambda: now, timedelta=dt.timedelta, strptime=dt.datetime.strptime,
                       states=lambda e: (states or {}).get(e, "unavailable"),
                       state_attr=lambda e, a: (attrs or {}).get((e, a)))
    return env.from_string(content).render()


def test_the_package_makes_every_range_sensor_the_cards_read() -> None:
    """A place on the dashboard without its sensor in the package only says
    "not available", for good. Each sensor has to read its own place's answer."""
    package = _range_package()
    slugs = {build.slug(l) for l in build.LOCATIONS} | {m["slug"] for m in build.MOUNTAINS}
    asked = {a["response_variable"]: a for a in package["actions"]}
    assert set(asked) == slugs
    for place, action in asked.items():
        assert f"config_entry_id('weather.{place}')" in action["data"]["config_entry_id"]
        assert action["continue_on_error"] is True, "one place failing would stop the others"
    made = {f"sensor.{_slugify(s['name'])}": s for s in package["sensor"]}
    assert set(made) == {build.range_sensor(p) for p in slugs}
    for place in slugs:
        sensor = made[build.range_sensor(place)]
        assert f"{place} is defined" in sensor["availability"]
        assert f"{place}.run" in sensor["state"]
        assert f"{place}.daily" in sensor["attributes"]["daily"]
        assert f"{place}.hourly" in sensor["attributes"]["hourly"]


def test_the_range_is_downloaded_once_an_hour() -> None:
    """`minutes: 30` is once an hour; `/30` would be twice, at 150 kB a place. Too
    early in the hour, and the integration still answers from the last run: it looks
    for the new one, out about 3 past, every 15 minutes, on a 5 or 10 minute update."""
    pattern = [t for t in _range_package()["triggers"] if t["trigger"] == "time_pattern"]
    assert len(pattern) == 1 and isinstance(pattern[0]["minutes"], int) and "hours" not in pattern[0]
    assert pattern[0]["minutes"] >= 3 + 15 + 10


def test_every_page_shows_its_own_range() -> None:
    pages = {v["path"]: "\n".join(_walk(v, "content")) for v in VIEWS[1:]}
    for place in [*build.LOCATIONS, *[build._mountain(m) for m in build.MOUNTAINS]]:
        e = build.range_sensor(place["weather"].split(".")[1])
        assert f"state_attr('{e}', 'daily')" in pages[place["path"]], place["title"]
    for loc in build.LOCATIONS:
        assert f"state_attr('{build.range_sensor(build.slug(loc))}', 'hourly')" in pages[loc["path"]], loc["title"]


def test_daily_range_drops_past_days_and_unpublished_amounts() -> None:
    """Between midnight and the next run, the first day is yesterday."""
    e = build.range_sensor("andermatt")
    out = _render(build.daily_range_card("andermatt")["content"], {e: "2026-12-30T18:00:00+00:00"}, {(e, "daily"): [
        {"date": "2026-12-29", "low": 9.0, "expected": 9.0, "high": 9.0},
        {"date": "2026-12-30", "low": 0.0, "expected": 0.5, "high": 12.8},
        {"date": "2026-12-31", "low": None, "expected": 2.3, "high": None}]})
    rows = [l for l in out.splitlines() if l.startswith("|")]
    assert rows[2:] == ["| Wed 30 Dec | 0.5 mm | 0–13 mm |", "| Thu 31 Dec | 2.3 mm | ––– mm |"]


def test_hourly_range_starts_now_and_says_when_it_is_dry() -> None:
    e = build.range_sensor("andermatt")
    content = build.hourly_range_card("andermatt")["content"]

    def hours(high: float) -> dict:
        return {(e, "hourly"): [{"datetime": f"2026-12-30T{h:02}:00:00+00:00", "low": 0.0, "expected": 0.0,
                                 "high": high} for h in range(18, 24)]}
    state = {e: "2026-12-30T18:00:00+00:00"}
    wet = [l for l in _render(content, state, hours(0.7)).splitlines() if l.startswith("|")]
    assert wet[2] == "| 19:00 | 0 mm | 0.7 mm |" and len(wet) == 2 + 5
    assert _render(content, state, hours(0.0)).startswith("Dry for the next 5 hours")


def test_range_cards_say_so_when_the_sensor_is_unavailable() -> None:
    for card in (build.daily_range_card, build.hourly_range_card):
        assert _render(card("andermatt")["content"]) == build.NO_RANGE


def test_range_comparison_has_a_cell_per_point_and_day() -> None:
    points = [("andermatt", "Andermatt"), ("oberalppass", "Oberalppass")]
    attrs = {(build.range_sensor("oberalppass"), "daily"): [
        {"date": "2026-12-31", "low": 6.0, "expected": 12.7, "high": 22.0}]}
    rows = [l for l in _render(build.range_comparison(points), attrs=attrs).splitlines() if l.startswith("|")]
    assert len(rows) == 2 + 5 and {r.count("|") for r in rows} == {4}
    assert " ".join(rows[3].split()) == "| Thu 31 Dec | – | 13 (6.0–22) |"


def test_ski_days_use_the_pills_limits() -> None:
    """The table shows how close a day is to turning a pill on: other limits
    and it says bold while the pill stays off."""
    import runpy
    alerts = {p["key"]: p for p in runpy.run_path(
        str(ROOT / "dashboards" / "mobile-alerts" / "pills.py"))["ALERTS"]}
    for key, day in zip(("bluebird_tomorrow", "ptarmigan"), build.SKI_DAYS, strict=True):
        tmpl = alerts[key]["tmpl"]
        for suffix, limit in zip(day["sensors"], (f">= {day['min_snow']} and", f">= {day['min_sun']} and",
                                                  f"< {day['max_gust']} "), strict=True):
            assert suffix in tmpl and limit in tmpl, (key, suffix, limit)


@pytest.mark.parametrize(("snow", "sun", "gust", "row"), [
    ("20", "4.5", "39.6", "| Andermatt ✅ | **20 mm** | **4.5 h** | **40 km/h** |"),
    ("6.4", "5", "40", "| Andermatt | 6 mm | **5.0 h** | 40 km/h |"),
    ("unavailable", "0.1", "12", "| Andermatt | – | 0.1 h | **12 km/h** |"),
])
def test_a_ski_day_needs_snow_sun_and_little_wind(snow: str, sun: str, gust: str, row: str) -> None:
    day = build.SKI_DAYS[0]
    states = {f"sensor.andermatt_{k}": v for k, v in zip(day["sensors"], (snow, sun, gust), strict=True)}
    out = _render(build.ski_days_table(day, [("andermatt", "Andermatt")]), states)
    assert out.startswith("**Thursday**")
    assert row in out.splitlines()
