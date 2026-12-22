"""The Infrastructure dashboard (`dashboard-infrastructure`): the roads and
tunnels around us. The Gotthard view has the road tunnel; the Roads view the
Axenstrasse and the closures of the A2 and A4, each way; the Passes view the
alpine passes nearby; the Flights view the planes overhead, from FlightRadar24;
the Andermatt view the lifts, slopes, snow and car parks of
Andermatt+Sedrun+Disentis; the Trails view the hiking trails closed near home.

`build()` returns the whole config, owned by the script: a
card added in the UI is gone after the next sync.

Everything on the Gotthard view comes from the Gotthard integration
(github.com/janvt/homeassistant-gotthard): FEDRO's traffic messages for the
tunnel's queues, closures and messages, and the two portal webcams. The north
portal's queue is southbound before Göschenen, the south portal's northbound
before Airolo.

The Passes view comes from the Alpine Passes integration
(github.com/janvt/homeassistant-alpine-passes), which reads alpen-paesse.ch of
IG Alpenpässe.

The Andermatt view comes from the Andermatt Live integration (andermatt-live/
in this repository), which reads the resort's beta Live Dashboard. Its lifts
and slopes are listed by markdown tables built from each sector's device, so
one the site adds shows up without a change here. The resort as a whole comes
from the LiftRadar integration (github.com/janvt/homeassistant-liftradar).

The Trails view comes from the Swiss Trail Closures integration
(github.com/janvt/homeassistant-swiss-trail-closures): FEDRO's closures and
detours of the hiking (and cycling) networks within its radius of home, a
geo_location entity each. They come and go, so the view lists them with
templates over those entities, nearest first; holding one mutes it (a
long-lived closure of a trail never taken), through
scripts/trail_closure_toggle_mute.yaml.
"""
from __future__ import annotations

from typing import Any

DASHBOARD = "dashboard-infrastructure"
TITLE = "Infrastructure"
ICON = "mdi:highway"

TUNNEL = "binary_sensor.gotthard_tunnel"
QUEUE = {"north": "sensor.gotthard_queue_before_the_north_portal",
         "south": "sensor.gotthard_queue_before_the_south_portal"}
DELAY = {"north": "sensor.gotthard_delay_before_the_north_portal",
         "south": "sensor.gotthard_delay_before_the_south_portal"}
CLOSURE = "sensor.gotthard_next_tunnel_closure"
MESSAGES = "sensor.gotthard_traffic_messages"
WEBCAM = {"north": "camera.gotthard_north_portal_goschenen", "south": "camera.gotthard_south_portal_airolo"}
UPDATE = "update.gotthard_update"
# The A2 and A4 closures, the Axenstrasse among them: the integration's
# "National roads" device.
AXENSTRASSE = "binary_sensor.national_roads_axenstrasse"
AXEN_CLOSURE = "sensor.national_roads_next_axenstrasse_closure"
ROADS = {  # road: [(sensor, direction), …], northbound first
    "A2": [("sensor.national_roads_a2_closures_northbound_to_basel", "towards Basel"),
           ("sensor.national_roads_a2_closures_southbound_to_chiasso", "towards Chiasso")],
    "A4": [("sensor.national_roads_a4_closures_northbound_to_schaffhausen", "towards Schaffhausen"),
           ("sensor.national_roads_a4_closures_southbound_to_altdorf", "towards Altdorf")],
}
# The traffic counters (opt in in the integration's options): a device per
# station, from north to south, with traffic, lorries and speed each way.
STATIONS = [("a2_stans", "Stans"), ("a2_buochs", "Buochs"), ("a2_seedorf", "Seedorf"), ("a2_altdorf", "Altdorf"),
            ("a2_amsteg", "Amsteg"), ("a2_gurtnellen", "Gurtnellen"), ("a2_wassen", "Wassen"),
            ("a2_goschenen", "Göschenen"), ("a2_quinto", "Quinto"), ("a4_goldau", "Goldau"), ("a4_schwyz", "Schwyz"),
            ("a4_sisikon_axenstrasse", "Sisikon (Axenstrasse)")]
DIRECTIONS = {"south": "southbound", "north": "northbound"}
KINDS = ("traffic", "lorries", "speed")


def station(key: str, direction: str, kind: str) -> str:
    return f"sensor.{key}_{DIRECTIONS[direction]}_{kind}"


FORMING = {"south": "binary_sensor.gotthard_queue_forming_before_the_north_portal",  # southbound queue
           "north": "binary_sensor.gotthard_queue_forming_before_the_south_portal"}
AXEN_TRAFFIC = "binary_sensor.national_roads_axenstrasse_traffic"
TRAVEL = {"altdorf_goschenen": "Altdorf → Göschenen", "goschenen_altdorf": "Göschenen → Altdorf",
          "altdorf_stans": "Altdorf → Stans", "stans_altdorf": "Stans → Altdorf"}


def travel(route: str) -> str:
    return f"sensor.national_roads_travel_time_{route}"


# The closures (restrictions too, if turned on in the integration's options)
# as calendars.
CALENDARS = {"calendar.gotthard_tunnel_closures": "Gotthard tunnel", "calendar.national_roads_axenstrasse": "Axenstrasse (A4)",
             "calendar.national_roads_gotthard_pass": "Gotthard Pass", "calendar.national_roads_a2": "A2",
             "calendar.national_roads_a4": "A4"}
COUNTED = [*(station(k, d, kind) for k, _ in STATIONS for d in DIRECTIONS for kind in KINDS),
           *FORMING.values(), AXEN_TRAFFIC, *map(travel, TRAVEL)]
# Every entity the integration makes, all of them on the page.
ENTITIES = [TUNNEL, *QUEUE.values(), *DELAY.values(), CLOSURE, MESSAGES, *WEBCAM.values(), UPDATE,
            AXENSTRASSE, AXEN_CLOSURE, *(sensor for directions in ROADS.values() for sensor, _ in directions),
            *COUNTED, *CALENDARS]

# The passes within about 40 km of home, nearest first, as the Alpine Passes
# integration names them (its entry has the same passes).
PASSES = {"klausenpass": "Klausenpass", "ibergereggpass": "Ibergereggpass", "sustenpass": "Sustenpass",
          "pragelpass": "Pragelpass", "oberalppass": "Oberalppass", "gotthardpass": "Gotthardpass",
          "lukmanierpass": "Lukmanierpass", "furkapass": "Furkapass"}
PASS_ENTITY = {"status": "sensor.{}_status", "since": "sensor.{}_status_since",
               "temperature": "sensor.{}_temperature", "weather": "sensor.{}_weather",
               "open": "binary_sensor.{}_open", "chains": "binary_sensor.{}_snow_chains_required",
               "trucks": "binary_sensor.{}_truck_restrictions"}
# Every entity of the passes, all of them on the page.
PASS_ENTITIES = [entity.format(slug) for slug in PASSES for entity in PASS_ENTITY.values()]
# When the integration last read the site: old if the site cannot be read.
PASSES_LAST_UPDATE = "sensor.alpine_passes_last_update"
WEATHER = {"clear": "clear", "clouds": "cloudy", "atmosphere": "misty", "drizzle": "drizzle",
           "rain": "rain", "snow": "snow", "thunderstorm": "thunderstorms"}

PORTALS = {"north": ("North portal, southbound", "Göschenen"),
           "south": ("South portal, northbound", "Airolo")}

# The messages, without their "Freigegeben:" and with when they end.
MESSAGE_LIST = ("{% for m in state_attr('" + MESSAGES + "', 'messages') or [] %}"
                "- {{ m.text | regex_replace('^\\\\w+: ', '') }}"
                "{{ ' _(until ' ~ as_timestamp(m.end) | timestamp_custom('%d.%m. %H:%M') ~ ')_' if m.end }}\n"
                "{% else %}No messages about the Gotthard.{% endfor %}")
CLOSURE_LIST = ("{% for c in state_attr('" + CLOSURE + "', 'closures') or [] %}"
                "- **{{ as_timestamp(c.start) | timestamp_custom('%a %d.%m. %H:%M') }}"
                "{{ ' to ' ~ as_timestamp(c.end) | timestamp_custom('%H:%M') if c.end }}**: "
                "{{ c.text | regex_replace('^\\\\w+: ', '') }}\n"
                "{% else %}No closures of the tunnel announced.{% endfor %}")


def heading(text: str, icon: str, style: str = "title") -> dict[str, Any]:
    return {"type": "heading", "heading": text, "heading_style": style, "icon": icon}


def tile(entity: str, name: str, columns: int = 6, **extra: Any) -> dict[str, Any]:
    return {"type": "tile", "entity": entity, "name": name, "vertical": True,
            "grid_options": {"columns": columns}, **extra}


def hist(entities: dict[str, str], title: str, hours: int = 24) -> dict[str, Any]:
    return {"type": "history-graph", "title": title, "hours_to_show": hours,
            "entities": [{"entity": e, "name": n} for e, n in entities.items()]}


def now_section() -> dict[str, Any]:
    cards = [heading("Gotthard road tunnel", "mdi:tunnel"), tile(TUNNEL, "Tunnel", 4),
             tile(CLOSURE, "Next closure", 4), tile(AXENSTRASSE, "Axenstrasse (A4)", 4)]
    for portal, (name, town) in PORTALS.items():
        cards += [heading(f"{name} ({town})", "mdi:car-multiple", "subtitle"),
                  tile(QUEUE[portal], "Queue"), tile(DELAY[portal], "Delay")]
    return {"type": "grid", "cards": cards}


def webcam_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Webcams", "mdi:webcam"),
        *({"type": "picture-entity", "entity": WEBCAM[portal], "name": f"{town} ({name.split(',')[0]})",
           "camera_view": "auto", "show_state": False, "grid_options": {"columns": "full"}}
          for portal, (name, town) in PORTALS.items()),
    ]}


def messages_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Traffic messages", "mdi:message-alert"),
        {"type": "markdown", "content": MESSAGE_LIST, "grid_options": {"columns": "full"}},
        heading("Tunnel closures announced", "mdi:calendar-alert", "subtitle"),
        {"type": "markdown", "content": CLOSURE_LIST, "grid_options": {"columns": "full"}},
        tile(UPDATE, "Gotthard integration", 12, vertical=False),
        {"type": "markdown", "content":
            "<small>Data: FEDRO (ASTRA) via opentransportdata.swiss, every 5 minutes. A queue with no "
            "length in its message shows as unknown. Webcams on the A2, updated every 5 minutes.</small>",
         "grid_options": {"columns": "full"}},
    ]}


def history_section() -> dict[str, Any]:
    names = {portal: town for portal, (_, town) in PORTALS.items()}
    return {"type": "grid", "column_span": 3, "cards": [
        heading("History", "mdi:chart-timeline-variant"),
        dict(hist({QUEUE[p]: n for p, n in names.items()}, "Queue, last 24 hours (km)"),
             grid_options={"columns": 6}),
        dict(hist({DELAY[p]: n for p, n in names.items()}, "Delay, last 24 hours (min)"),
             grid_options={"columns": 6}),
        dict(hist({TUNNEL: "Tunnel"}, "Tunnel open, last 7 days", hours=168), grid_options={"columns": 12}),
        {"type": "statistics-graph", "title": "Longest delay per day (30 days)", "stat_types": ["max"],
         "entities": [{"entity": DELAY[p], "name": n} for p, n in names.items()],
         "period": "day", "days_to_show": 30, "chart_type": "bar", "grid_options": {"columns": 12}},
    ]}


def calendar_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 3, "cards": [
        heading("Closures to come", "mdi:calendar-alert"),
        # A week's list needs the height: at the default, it shows a day or two.
        {"type": "calendar", "initial_view": "listWeek", "grid_options": {"columns": "full", "rows": 10},
         "entities": list(CALENDARS)},
    ]}


def axenstrasse_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Axenstrasse (A4)", "mdi:road-variant"),
        tile(AXENSTRASSE, "Axenstrasse (A4)", 4), tile(AXEN_TRAFFIC, "Traffic counted", 4),
        tile(AXEN_CLOSURE, "Next closure", 4),
        {"type": "markdown", "grid_options": {"columns": "full"}, "content":
            "{{ '<small>The traffic messages say closed, but vehicles are counted at Sisikon, so it shows as '"
            "'open.</small>' if state_attr('" + AXENSTRASSE + "', 'traffic_flowing') and state_attr('" + AXENSTRASSE + "', 'closures') }}"},
    ]}


def road_section(road: str) -> dict[str, Any]:
    """How many closures each way now. What they are, and those to come, are
    in the calendar above: lists here repeated it, and each other, as a
    closure both ways is on both directions."""
    return {"type": "grid", "cards": [
        heading(f"{road} closures now", "mdi:highway"),
        *(tile(sensor, direction.capitalize(), 6) for sensor, direction in ROADS[road]),
    ]}


def roads_history_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 3, "cards": [
        heading("History", "mdi:chart-timeline-variant"),
        dict(hist({AXENSTRASSE: "Axenstrasse (A4)", TUNNEL: "Gotthard tunnel"}, "Open, last 7 days", hours=168),
             grid_options={"columns": 12}),
    ]}


def station_table() -> str:
    """Every station now: vehicles and speed each way, and lorries."""
    def cell(key: str, direction: str, kind: str, digits: int = 0) -> str:
        e = station(key, direction, kind)
        return ("{{ states('" + e + "') | float(0) | round(" + str(digits) + ") | int "
                "if states('" + e + "') | is_number else '–' }}")
    # The columns in KINDS order: traffic, lorries, speed.
    head = ("| Station | " + " | ".join(f"{arrow} {unit}" for arrow in "↓↑" for unit in ("veh/h", "lorries", "km/h"))
            + " |\n|:--|--:|--:|--:|--:|--:|--:|\n")
    rows = "".join(f"| {name} | " + " | ".join(cell(key, d, kind) for d in DIRECTIONS for kind in KINDS) + " |\n"
                   for key, name in STATIONS)
    return head + rows + "\n<small>↓ southbound, ↑ northbound; averaged over the last 10 minutes.</small>"


def traffic_gotthard_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Gotthard approach", "mdi:tunnel"),
        tile(FORMING["south"], "Queue forming, southbound", 6), tile(FORMING["north"], "Queue forming, northbound", 6),
        *(tile(travel(route), name, 6) for route, name in TRAVEL.items()),
        heading("Speed before the portals", "mdi:speedometer", "subtitle"),
        dict(hist({station(k, "south", "speed"): n for k, n in STATIONS[4:8]}, "Southbound (km/h)"),
             grid_options={"columns": "full"}),
        dict(hist({station("a2_quinto", "north", "speed"): "Quinto", station("a2_goschenen", "north", "speed"): "Göschenen"},
                  "Northbound (km/h)"), grid_options={"columns": "full"}),
    ]}


def traffic_map_section() -> dict[str, Any]:
    def speed_map(direction: str) -> dict[str, Any]:
        return {"type": "map", "title": f"{DIRECTIONS[direction].capitalize()} speed", "default_zoom": 9,
                "hours_to_show": 0, "theme_mode": "auto", "grid_options": {"columns": "full", "rows": 6},
                "entities": [{"entity": station(k, direction, "speed"), "label_mode": "state"} for k, _ in STATIONS]}
    return {"type": "grid", "cards": [heading("Map", "mdi:map"), speed_map("south"), speed_map("north")]}


def traffic_table_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Every station now", "mdi:table"),
        {"type": "markdown", "content": station_table(), "grid_options": {"columns": "full"}},
        tile(AXEN_TRAFFIC, "Axenstrasse (A4) traffic", 12, vertical=False),
    ]}


def traffic_history_section() -> dict[str, Any]:
    def per_hour(entities: dict[str, str], title: str) -> dict[str, Any]:
        return {"type": "statistics-graph", "title": title, "stat_types": ["mean"], "period": "hour", "days_to_show": 7,
                "chart_type": "line", "entities": [{"entity": e, "name": n} for e, n in entities.items()],
                "grid_options": {"columns": 6}}
    return {"type": "grid", "column_span": 3, "cards": [
        heading("Per hour, last 7 days", "mdi:chart-bell-curve"),
        per_hour({station("a2_goschenen", "south", "traffic"): "Southbound",
                  station("a2_goschenen", "north", "traffic"): "Northbound"}, "Göschenen, vehicles per hour"),
        per_hour({station("a4_sisikon_axenstrasse", "south", "traffic"): "Southbound",
                  station("a4_sisikon_axenstrasse", "north", "traffic"): "Northbound"}, "Axenstrasse (A4), vehicles per hour"),
        per_hour({station("a2_goschenen", "south", "lorries"): "Southbound",
                  station("a2_goschenen", "north", "lorries"): "Northbound"}, "Göschenen, lorries per hour"),
        per_hour({travel(r): n for r, n in TRAVEL.items()}, "Travel times (min)"),
        dict(hist({station(k, "south", "traffic"): n for k, n in STATIONS[:9]}, "A2 southbound, last 24 hours (veh/h)"),
             grid_options={"columns": 12}),
    ]}


def pass_entity(slug: str, kind: str) -> str:
    return PASS_ENTITY[kind].format(slug)


def conditions_table() -> str:
    """A row per pass: the site's own words for its status (with snow chains
    and truck limits), when that last changed, the temperature and weather."""
    rows = ["| Pass | Status | Since | °C | Weather |", "|---|---|---|---|---|"]
    for slug, name in PASSES.items():
        e = {kind: pass_entity(slug, kind) for kind in PASS_ENTITY}
        rows.append(
            f"| {name} "
            f"| {{{{ state_attr('{e['status']}', 'status') or states('{e['status']}') }}}}"
            f"{{{{ ' · snow chains' if is_state('{e['chains']}', 'on') }}}}"
            f"{{{{ ' · truck limits' if is_state('{e['trucks']}', 'on') }}}} "
            f"| {{% set t = as_timestamp(states('{e['since']}'), None) %}}"
            f"{{{{ t | timestamp_custom('%d.%m. %H:%M') if t else '–' }}}} "
            f"| {{{{ states('{e['temperature']}') | float | round | int if is_number(states('{e['temperature']}')) "
            f"else '–' }}}} "
            f"| {{{{ {WEATHER!r}.get(states('{e['weather']}'), '–') }}}} |")
    return "\n".join(rows)


def notices_list() -> str:
    """Each pass's notices (night closures, weight limits, ...), one per line
    on the site; passes without any are left out."""
    template = "{% set ns = namespace(any=false) %}"
    for slug, name in PASSES.items():
        status = pass_entity(slug, "status")
        template += (f"{{% set n = state_attr('{status}', 'notes') %}}{{% if n %}}{{% set ns.any = true %}}"
                     f"**{name}**{{{{ ', ' ~ state_attr('{status}', 'route') if state_attr('{status}', 'route') }}}}\n"
                     "{% for line in n.split('\\n') %}- {{ line }}\n{% endfor %}\n{% endif %}")
    return template + "{% if not ns.any %}No notices.{% endif %}"


# How each status looks on the pass cards: (icon, Mushroom color).
# Restrictions are mostly snow on the road; a closure for the winter looks
# like any other (the second line says which).
PASS_LOOK = {"open": ("mdi:check-circle", "green"), "restricted": ("mdi:snowflake", "amber"),
             "partially_open": ("mdi:circle-half-full", "orange"), "closed": ("mdi:cancel", "red"),
             "winter_closure": ("mdi:cancel", "red")}
UNKNOWN_LOOK = ("mdi:help-circle", "grey")


def by_status(status: str, index: int) -> str:
    """The icon (0) or color (1) for a status sensor's state, as a template."""
    looks = {state: look[index] for state, look in PASS_LOOK.items()}
    return f"{{{{ {looks!r}.get(states('{status}'), '{UNKNOWN_LOOK[index]}') }}}}"


def pass_secondary(slug: str) -> str:
    """The status in words, the temperature, and since when: the time if it
    changed today, else the date."""
    status, temperature, since = (pass_entity(slug, kind) for kind in ("status", "temperature", "since"))
    return (f"{{% set t = states('{temperature}') %}}{{% set s = as_timestamp(states('{since}'), None) %}}"
            f"{{{{ state_translated('{status}') }}}}"
            "{{ ' · ' ~ (t | float | round | int) ~ ' °C' if is_number(t) }}"
            "{{ ' · since ' ~ (s | timestamp_custom('%H:%M') if s | timestamp_custom('%Y-%m-%d') == "
            "now().strftime('%Y-%m-%d') else s | timestamp_custom('%d.%m.')) if s }}")


def pass_badge(slug: str) -> str:
    """Snow chains or truck limits, as a badge on the icon."""
    chains, trucks = pass_entity(slug, "chains"), pass_entity(slug, "trucks")
    return (f"{{{{ 'mdi:link-variant' if is_state('{chains}', 'on') else "
            f"'mdi:truck-remove' if is_state('{trucks}', 'on') else '' }}}}")


def pass_card(slug: str, name: str) -> dict[str, Any]:
    """A Mushroom template card: the status's icon and color, and a second
    line with the status, temperature and since when."""
    status = pass_entity(slug, "status")
    return {"type": "custom:mushroom-template-card", "entity": status, "primary": name,
            "secondary": pass_secondary(slug), "icon": by_status(status, 0), "color": by_status(status, 1),
            "badge_icon": pass_badge(slug), "badge_color": "amber",
            "tap_action": {"action": "more-info"}, "grid_options": {"columns": 6}}


def passes_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Passes nearby", "mdi:image-filter-hdr"),
        *(pass_card(slug, name) for slug, name in PASSES.items()),
    ]}


def conditions_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Conditions", "mdi:thermometer"),
        tile(PASSES_LAST_UPDATE, "Last update from alpen-paesse.ch", 12, vertical=False),
        {"type": "markdown", "content": conditions_table(), "grid_options": {"columns": "full"}},
        {"type": "markdown", "content":
            "<small>Data: IG Alpenpässe (alpen-paesse.ch), every 30 minutes. \"Since\" is when the site "
            "last changed the pass's status.</small>",
         "grid_options": {"columns": "full"}},
    ]}


def notices_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Notices", "mdi:message-alert"),
        {"type": "markdown", "content": notices_list(), "grid_options": {"columns": "full"}},
    ]}


def passes_history_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 3, "cards": [
        heading("History", "mdi:chart-timeline-variant"),
        dict(hist({pass_entity(slug, "open"): name for slug, name in PASSES.items()},
                  "Open, last 7 days", hours=168), grid_options={"columns": 12}),
        dict(hist({pass_entity(slug, "temperature"): name for slug, name in PASSES.items()},
                  "Temperature, last 48 hours (°C)", hours=48), grid_options={"columns": 12}),
    ]}


# The Flights view: the FlightRadar24 integration
# (github.com/AlexandrErohin/home-assistant-flightradar24, HACS). Its area is
# a circle round home, set in its options; each sensor counts flights and has
# them in a `flights` attribute.
FR24 = "flightradar24"
IN_AREA = f"sensor.{FR24}_current_in_area"
ENTERED = f"sensor.{FR24}_entered_area"
EXITED = f"sensor.{FR24}_exited_area"
TRACKED = f"sensor.{FR24}_additional_tracked"
MOST_TRACKED = f"switch.{FR24}_most_tracked"  # a switch: on fetches the list, the list is its attribute
FETCHING = f"switch.{FR24}_api_data_fetching"
ADD_TRACK, REMOVE_TRACK = f"text.{FR24}_add_to_track", f"text.{FR24}_remove_from_track"
CLEAR_TRACKED = f"button.{FR24}_clear_additional_tracked"
FR24_UPDATE = f"update.{FR24}_update"
# The airport's sensors stay unavailable until an airport code is in this.
AIRPORT_TRACK = f"text.{FR24}_airport_track"
BOARDS = {"arrivals": f"sensor.{FR24}_airport_arrivals", "departures": f"sensor.{FR24}_airport_departures"}
# (direction, kind): sensor. Mind the integration's names: only some have
# "airport" in them.
AIRPORT_STATS = {
    ("arrivals", "on_time"): f"sensor.{FR24}_airport_arrivals_on_time",
    ("arrivals", "delayed"): f"sensor.{FR24}_airport_arrivals_delayed",
    ("arrivals", "canceled"): f"sensor.{FR24}_arrivals_canceled",
    ("arrivals", "delay_average"): f"sensor.{FR24}_arrivals_delay_average",
    ("arrivals", "delay_index"): f"sensor.{FR24}_arrivals_delay_index",
    ("departures", "on_time"): f"sensor.{FR24}_departures_on_time",
    ("departures", "delayed"): f"sensor.{FR24}_departures_delayed",
    ("departures", "canceled"): f"sensor.{FR24}_departures_canceled",
    ("departures", "delay_average"): f"sensor.{FR24}_departures_delay_average",
    ("departures", "delay_index"): f"sensor.{FR24}_departures_delay_index",
}
STAT_NAMES = {"on_time": "On time", "delayed": "Delayed", "canceled": "Canceled",
              "delay_average": "Average delay", "delay_index": "Delay index"}
# Every entity the integration makes, all of them on the page.
FLIGHT_ENTITIES = [IN_AREA, ENTERED, EXITED, TRACKED, MOST_TRACKED, FETCHING, ADD_TRACK, REMOVE_TRACK,
                   CLEAR_TRACKED, FR24_UPDATE, AIRPORT_TRACK, *BOARDS.values(), *AIRPORT_STATS.values()]

# FlightRadar24 gives feet and knots; here they're metres and km/h.
FLIGHT_UNITS = {"altitude": "m", "distance": "km", "ground_speed": "kmh"}


# For the two custom cards: the map card asks the sections grid for a fixed
# five rows (~300 px), but draws its map at 16:10 across the section and the
# flight list under it, so it ran over the cards below; the flight card asks
# for nothing. "auto" makes the grid follow what they actually draw.
AUTO_HEIGHT = {"columns": "full", "rows": "auto"}


def _route(origin: str, destination: str) -> str:
    """'Bern → Athens', with a ? for an end FlightRadar24 doesn't know."""
    return (f"{{{{ f.get('{origin}') or '?' }}}} → {{{{ f.get('{destination}') or '?' }}}}")


# The flights tracked outside the area: live or scheduled, with their route.
TRACKED_LIST = ("{% for f in state_attr('" + TRACKED + "', 'flights') or [] %}"
                "- **{{ f.get('flight_number') or f.get('callsign') or f.get('aircraft_registration') or '?' }}** "
                + _route("airport_origin_city", "airport_destination_city") +
                "{{ ' · ' ~ f.aircraft_model if f.get('aircraft_model') }}"
                "{{ ' · _' ~ f.tracked_type ~ '_' if f.get('tracked_type') }}\n"
                "{% else %}No flights tracked. Add one by its flight number, callsign or registration."
                "{% endfor %}")
# The ten flights most watched on FlightRadar24 worldwide.
MOST_TRACKED_TABLE = ("{% set flights = state_attr('" + MOST_TRACKED + "', 'flights') or [] %}"
                      "{% if flights %}| | Flight | Route | Aircraft | Watching |\n|--:|:--|:--|:--|--:|\n"
                      "{% for f in flights %}| {{ loop.index }} "
                      "| {{ f.get('flight_number') or f.get('callsign') or '–' }} "
                      "| " + _route("airport_origin_city", "airport_destination_city") +
                      " | {{ f.get('aircraft_model') or f.get('aircraft_code') or '–' }} "
                      "| {{ f.get('clicks') or '–' }} |\n{% endfor %}"
                      "{% else %}Not fetched: the Most tracked switch is off.{% endif %}")


def airport_board(direction: str) -> str:
    """The next flights in or out: the time, where from or to, the flight,
    and its status ("Delayed 17:02")."""
    time = "time_scheduled_arrival" if direction == "arrivals" else "time_scheduled_departure"
    place = "From" if direction == "arrivals" else "To"
    return ("{% set flights = (state_attr('" + BOARDS[direction] + "', 'flights') or [])[:15] %}"
            f"{{% if flights %}}| Time | {place} | Flight | Status |\n|:--|:--|:--|:--|\n"
            "{% for f in flights %}"
            f"| {{{{ f.{time} | timestamp_custom('%H:%M') if f.get('{time}') else '--:--' }}}} "
            "| {{ f.get('airport_city') or '–' }} | {{ f.get('flight_number') or f.get('callsign') or '–' }} "
            "| {{ f.get('status_text') or '–' }} |\n{% endfor %}"
            f"{{% else %}}No {direction}.{{% endif %}}")


def flights_now_section() -> dict[str, Any]:
    """The integration's own map card, with the flights overhead listed
    under it; it only takes the Current in area sensor."""
    return {"type": "grid", "column_span": 2, "cards": [
        heading("Overhead now", "mdi:airplane-marker"),
        tile(IN_AREA, "In the area", 4), tile(ENTERED, "Just entered", 4), tile(EXITED, "Just left", 4),
        {"type": "custom:flightradar24-card", "entity": IN_AREA, "show_header": False, "show_flights": True,
         "show_tracks": True, "map_style": "topo", "altitude_unit": "m", "distance_unit": "km",
         "speed_unit": "km/h", "grid_options": AUTO_HEIGHT},
    ]}


def flight_card_section() -> dict[str, Any]:
    """A card per flight overhead, with its photo and route; with none
    overhead, the flights tracked elsewhere."""
    return {"type": "grid", "cards": [
        heading("Flight", "mdi:airplane"),
        {"type": "custom:flightradar-flight-card", "grid_options": AUTO_HEIGHT,
         "entities": [{"entity_id": IN_AREA, "title": "Overhead"}, {"entity_id": TRACKED, "title": "Tracked"}],
         "units": FLIGHT_UNITS, "show_distance": "closest", "show_country_flags": "emoji",
         "carousel": {"enable": True, "show_controls": True, "loop": True}},
    ]}


def tracked_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Tracked flights", "mdi:airplane-search"),
        tile(TRACKED, "Tracked", 12, vertical=False),
        {"type": "markdown", "content": TRACKED_LIST, "grid_options": {"columns": "full"}},
        {"type": "entities", "grid_options": {"columns": "full"}, "entities": [
            {"entity": ADD_TRACK, "name": "Track a flight"},
            {"entity": REMOVE_TRACK, "name": "Stop tracking"},
            {"entity": CLEAR_TRACKED, "name": "Stop tracking all"},
        ]},
    ]}


def most_tracked_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Most watched worldwide", "mdi:fire"),
        {"type": "markdown", "content": MOST_TRACKED_TABLE, "grid_options": {"columns": "full"}},
        tile(MOST_TRACKED, "Fetch the most watched", 12, vertical=False),
    ]}


def airport_section() -> dict[str, Any]:
    """The airport typed in above: its boards and today's punctuality. Until
    one is, the sensors are unavailable and only a hint shows."""
    tracking = {"condition": "state", "entity": BOARDS["arrivals"], "state_not": "unavailable"}
    cards: list[dict[str, Any]] = [
        heading("Airport", "mdi:airport"),
        {"type": "entities", "grid_options": {"columns": "full"},
         "entities": [{"entity": AIRPORT_TRACK, "name": "Airport (IATA or ICAO, e.g. ZRH)"}]},
        {"type": "markdown", "grid_options": {"columns": "full"},
         "visibility": [{"condition": "state", "entity": BOARDS["arrivals"], "state": "unavailable"}],
         "content": "<small>Type an airport's code above for its arrivals, departures and delays today; "
                    "empty it to stop.</small>"},
    ]
    for direction in BOARDS:
        cards += [dict(heading(direction.capitalize(), f"mdi:airplane-{'landing' if direction == 'arrivals' else 'takeoff'}",
                               "subtitle"), visibility=[tracking]),
                  *(dict(tile(AIRPORT_STATS[(direction, kind)], name, 4), visibility=[tracking])
                    for kind, name in STAT_NAMES.items() if kind != "delay_index"),
                  dict(tile(AIRPORT_STATS[(direction, "delay_index")], STAT_NAMES["delay_index"], 6),
                       visibility=[tracking]),
                  dict(tile(BOARDS[direction], f"Next {direction}", 6), visibility=[tracking]),
                  {"type": "markdown", "content": airport_board(direction), "visibility": [tracking],
                   "grid_options": {"columns": "full"}}]
    return {"type": "grid", "cards": cards}


def flights_history_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 3, "cards": [
        heading("History", "mdi:chart-timeline-variant"),
        dict(hist({IN_AREA: "In the area"}, "Flights overhead, last 24 hours"), grid_options={"columns": 12}),
        tile(FETCHING, "Fetching from FlightRadar24", 6, vertical=False),
        tile(FR24_UPDATE, "FlightRadar24 integration", 6, vertical=False),
        {"type": "markdown", "grid_options": {"columns": "full"}, "content":
            "<small>Data: FlightRadar24, through the FlightRadar24 integration. After a restart the area "
            "can show too few flights for a few minutes. Turning off fetching stops every call to "
            "FlightRadar24, the map included.</small>"},
    ]}


# ── Andermatt ───────────────────────────────────────────────────────────────
# The Andermatt Live sectors: entity prefix, name, car parks (entity suffixes).
SECTORS = {"gemsstock": ("Gemsstock", ["pp_gemsstock_nordic"]),
           "andermatt_oberalppass": ("Andermatt-Oberalppass", ["pp_andermatt", "pp_rossstall", "pp_reuss"]),
           "oberalppass_dieni": ("Oberalppass-Dieni", []),
           "sedrun": ("Sedrun", []),
           "disentis": ("Disentis", [])}
SECTOR_SENSORS = ("lifts_open", "slopes_open", "slopes_open_length", "snow_depth", "new_snow_24_h")


def sector_open(k: str) -> str:
    return f"binary_sensor.{k}_open"


def sector_sensor(k: str, kind: str) -> str:
    return f"sensor.{k}_{kind}"


# Every entity of a sector apart from its lifts and slopes, all on the page.
SKI_ENTITIES = [e for k, (_, parks) in SECTORS.items()
                for e in (sector_open(k), *(sector_sensor(k, s) for s in SECTOR_SENSORS),
                          *(f"sensor.{k}_{p}" for p in parks))]
# The resort as a whole, from LiftRadar: about three reads a day, so behind the
# sectors, but with the valley's snow and the avalanche danger too.
RESORT = "andermatt_sedrun_disentis"
RESORT_OPEN = f"binary_sensor.{RESORT}_open"
RESORT_SENSORS = ("status", "open_lifts", "open_slopes", "open_slope_length", "snow_on_the_mountain",
                  "snow_in_the_valley", "fresh_snow", "avalanche_danger", "last_snowfall", "snow_condition",
                  "resort_s_report", "last_checked")
RESORT_ENTITIES = [RESORT_OPEN, *(f"sensor.{RESORT}_{s}" for s in RESORT_SENSORS)]
DIFFICULTY = {"blue": "🔵", "red": "🔴", "black": "⚫", "freeride": "🟡"}


def _dot(entity: str) -> str:
    """Open, closed or unknown, as a template."""
    return (f"{{{{ '🟢' if is_state({entity}, 'on') else '❔' if states({entity}) in ['unavailable', 'unknown'] "
            "else '⚪' }}")


# A lift's or slope's status attribute, as the site has it.
STATUS_DOT = {"open": "🟢", "preparing": "🟠", "closed": "⚪"}


def _status_dot(entity: str) -> str:
    """Open, in preparation, closed or unknown, from the status attribute:
    the binary sensor's off is both closed and in preparation."""
    return (f"{{{{ '❔' if states({entity}) in ['unavailable', 'unknown'] "
            f"else {STATUS_DOT!r}.get(state_attr({entity}, 'status'), '❔') }}}}")


def _members(k: str, attribute: str) -> str:
    """The sector's lifts (attribute 'kind') or slopes ('difficulty'), in the
    site's order, as a template loop over the device's entities."""
    return (f"{{% for e in device_entities(device_id('{sector_open(k)}')) | select('match', 'binary_sensor\\\\.') "
            f"if state_attr(e, '{attribute}') is not none %}}")


def _name(entity: str) -> str:
    """The lift's or slope's own name, without the sector's in front."""
    return f"{{{{ state_attr({entity}, 'friendly_name').split(' ', 1)[1] }}}}"


def lifts_table(k: str) -> str:
    return ("| | Lift | Type | First | Last |\n|:-:|---|---|:-:|:-:|\n"
            + _members(k, "kind")
            + f"| {_status_dot('e')} | **{_name('e')}** | {{{{ state_attr(e, 'kind') }}}} "
              "| {{ state_attr(e, 'first_ride') or '–' }} | {{ state_attr(e, 'last_ride') or '–' }} |\n"
              "{% else %}| | No lifts listed | | | |\n{% endfor %}")


def slopes_table(k: str) -> str:
    colours = repr(DIFFICULTY)
    return ("| | | Slope | Length |\n|:-:|:-:|---|--:|\n"
            + _members(k, "difficulty")
            + f"| {_status_dot('e')} | {{{{ {colours}.get(state_attr(e, 'difficulty'), '') }}}} | {_name('e')} "
              "| {{ (state_attr(e, 'length') / 1000) | round(1) ~ ' km' if state_attr(e, 'length') else '–' }} |\n"
              "{% else %}| | | No slopes listed | |\n{% endfor %}")


def sectors_table() -> str:
    """A row per sector: open, lifts and slopes open of all, km, snow."""
    rows = ["| Sector | | Lifts | Slopes | km open | Snow | New 24 h |", "|---|:-:|:-:|:-:|--:|--:|--:|"]
    for k, (name, _) in SECTORS.items():
        def v(kind: str) -> str:
            return f"states('{sector_sensor(k, kind)}')"

        def total(kind: str) -> str:
            return f"state_attr('{sector_sensor(k, kind)}', 'total')"

        def count(kind: str) -> str:
            """"3 / 4", "3 / 4 · 1 🟠" with one in preparation, or "–" while
            the sector can't be read."""
            preparing = f"state_attr('{sector_sensor(k, kind)}', 'preparing')"
            return (f"{{{{ {v(kind)} ~ ' / ' ~ {total(kind)} ~ (' · ' ~ {preparing} ~ ' 🟠' if {preparing} else '') "
                    f"if is_number({v(kind)}) and {total(kind)} is not none else '–' }}}}")
        rows.append(
            f"| **{name}** | {_dot(repr(sector_open(k)))} "
            f"| {count('lifts_open')} | {count('slopes_open')} "
            f"| {{{{ {v('slopes_open_length')} | float(0) | round(1) if is_number({v('slopes_open_length')}) else '–' }}}} "
            f"| {{{{ {v('snow_depth')} | float(0) | round | int ~ ' cm' if is_number({v('snow_depth')}) else '–' }}}} "
            f"| {{{{ {v('new_snow_24_h')} | float(0) | round | int ~ ' cm' if is_number({v('new_snow_24_h')}) else '–' }}}} |")
    return "\n".join(rows)


def ski_overview_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 3, "cards": [
        heading("Andermatt+Sedrun+Disentis", "mdi:gondola"),
        {"type": "markdown", "content": sectors_table(), "grid_options": {"columns": "full"}},
        {"type": "markdown", "grid_options": {"columns": "full"}, "content":
            "<small>Data: the resort's A+S+D Live Dashboard, through Andermatt Live, every 10 minutes. "
            "🟢 open · 🟠 in preparation · ⚪ closed · ❔ unknown. Slopes: 🔵 blue · 🔴 red · ⚫ black · 🟡 freeride.</small>"},
    ]}


def resort_section() -> dict[str, Any]:
    """The resort as a whole, from LiftRadar. The last snowfall and the snow's
    condition hide while the resort doesn't publish them, as in December 2026."""
    s = lambda kind: f"sensor.{RESORT}_{kind}"  # noqa: E731

    def if_known(kind: str, name: str) -> dict[str, Any]:
        return tile(s(kind), name, 6, visibility=[
            {"condition": "state", "entity": s(kind), "state_not": ["unknown", "unavailable"]}])
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": "Whole resort", "heading_style": "title", "icon": "mdi:ski",
         "badges": [{"type": "entity", "entity": RESORT_OPEN, "show_state": True, "show_icon": True}]},
        tile(s("open_lifts"), "Lifts open", 4, state_content=["state", "total"]),
        tile(s("open_slopes"), "Slopes open", 4, state_content=["state", "total"]),
        tile(s("open_slope_length"), "Open", 4),
        tile(s("snow_on_the_mountain"), "Snow, mountain", 4),
        tile(s("snow_in_the_valley"), "Snow, valley", 4),
        tile(s("fresh_snow"), "Fresh snow", 4),
        tile(s("status"), "Status"),
        tile(s("avalanche_danger"), "Avalanche danger", state_content=["state", "danger"]),
        if_known("last_snowfall", "Last snowfall"),
        if_known("snow_condition", "Snow condition"),
        tile(s("resort_s_report"), "Resort's report"),
        tile(s("last_checked"), "Read by LiftRadar"),
        {"type": "markdown", "grid_options": {"columns": "full"}, "content":
            f"<small>{{{{ state_attr('{RESORT_OPEN}', 'attribution') or 'Data: LiftRadar (liftradar.eu), CC BY 4.0' }}}}. "
            "Read about three times a day, the last at 13:40.</small>"},
    ]}


def sector_section(k: str) -> dict[str, Any]:
    name, parks = SECTORS[k]
    s = lambda kind: sector_sensor(k, kind)  # noqa: E731
    return {"type": "grid", "cards": [
        {"type": "heading", "heading": name, "heading_style": "title", "icon": "mdi:ski",
         "badges": [{"type": "entity", "entity": sector_open(k), "show_state": True, "show_icon": True}]},
        tile(s("lifts_open"), "Lifts open", 4, state_content=["state", "total"]),
        tile(s("slopes_open"), "Slopes open", 4, state_content=["state", "total"]),
        tile(s("slopes_open_length"), "Open", 4),
        tile(s("snow_depth"), "Snow depth", 6),
        tile(s("new_snow_24_h"), "New snow 24 h", 6),
        # The car park's own name, "PP Andermatt", from the integration.
        *({"type": "tile", "entity": f"sensor.{k}_{p}", "vertical": True, "grid_options": {"columns": 6}}
          for p in parks),
        heading("Lifts", "mdi:gondola", "subtitle"),
        {"type": "markdown", "content": lifts_table(k), "grid_options": {"columns": "full"}},
        heading("Slopes", "mdi:ski", "subtitle"),
        {"type": "markdown", "content": slopes_table(k), "grid_options": {"columns": "full"}},
    ]}


def ski_history_section() -> dict[str, Any]:
    def per_sector(kind: str) -> dict[str, str]:
        return {sector_sensor(k, kind): name for k, (name, _) in SECTORS.items()}
    return {"type": "grid", "column_span": 3, "cards": [
        heading("History", "mdi:chart-timeline-variant"),
        dict(hist(per_sector("lifts_open"), "Lifts open, last 7 days", 168), grid_options={"columns": 12}),
        dict(hist(per_sector("slopes_open_length"), "Slopes open (km), last 7 days", 168), grid_options={"columns": 12}),
        dict(hist(per_sector("snow_depth"), "Snow depth, last 30 days", 720), grid_options={"columns": 12}),
    ]}


# Swiss Trail Closures. The sensor counts the closures in force, the muted
# ones left out; its id has the area of the integration's device in front.
TRAILS = "sensor.outside_trail_closures_near_schmatzhome"
TRAILS_SOURCE = "swiss_trail_closures"
TRAILS_PATH = "trails"
TRAILS_MUTE = "script.trail_closure_toggle_mute"
# How many closures there are, muted and announced ones too: Mushroom's
# template chip doesn't hide when empty, so each chip sits in a conditional
# chip on this, as the alert pills' row does. A UI template helper, created by
# sync.py.
TRAILS_LISTED = "sensor.trail_closures_listed"
TRAIL_ENTITIES = [TRAILS, TRAILS_MUTE, TRAILS_LISTED]
# How many closures the chips can hold: there are 7 within 10 km at most so
# far. The list under them has every one.
TRAIL_CHIPS = 12
# The closures, nearest first, as `closures`. The state is the distance as a
# string, which sorts "10.2" before "2.4": hence the dicts. The mute script
# picks the closure held by its place in this same list.
TRAIL_CLOSURES = ("{% set ns = namespace(c=[]) %}"
                  f"{{% for g in states.geo_location | selectattr('attributes.source', 'eq', '{TRAILS_SOURCE}') %}}"
                  "{% set ns.c = ns.c + [{'d': g.state | float(999), 'g': g}] %}{% endfor %}"
                  "{% set closures = ns.c | sort(attribute='d') | map(attribute='g') | list %}")


# The UI template helpers sync.py makes: entity, kind, name, template.
TEMPLATES = [dict(entity=TRAILS_LISTED, kind="sensor", name="Trail closures listed",
                  tmpl=f"{{{{ states.geo_location | selectattr('attributes.source', 'eq', '{TRAILS_SOURCE}') "
                       "| list | count }}")]


def _trail_date(value: str) -> str:
    """An ISO date attribute as "17 Dec"."""
    return f"strptime({value}, '%Y-%m-%d').strftime('%-d %b')"


def _listed_from(index: int) -> list[dict[str, Any]]:
    """While more than `index` closures are listed. Mushroom's conditional chip
    matches states, not ranges: "more than i" is the list of counts above."""
    return [{"condition": "state", "entity": TRAILS_LISTED, "state": [str(n) for n in range(index + 1, 100)]}]


def trail_chip(index: int) -> dict[str, Any]:
    """The closure at this place: red when in force, amber when to come, grey
    and silenced when muted; shown only while there is one at this place.
    Attributes without a value are left out of the state, hence .get."""
    at = TRAIL_CLOSURES + f"{{% set g = closures[{index}] if closures | count > {index} else none %}}"
    return {"type": "conditional", "conditions": _listed_from(index), "chip": {"type": "template",
            "icon": at + "{% if g %}{{ 'mdi:volume-off' if g.attributes.get('muted') else "
                         "g.attributes.get('icon') or 'mdi:sign-direction-remove' }}{% endif %}",
            "icon_color": at + "{% if g %}{{ 'grey' if g.attributes.get('muted') else 'red' if "
                               "g.attributes.get('started') else 'amber' }}{% endif %}",
            "content": at + "{% if g %}{{ g.name }} · {{ g.state }} km{% endif %}",
            "tap_action": {"action": "none"},
            "hold_action": {"action": "perform-action", "perform_action": TRAILS_MUTE,
                            "data": {"index": index}}}}


def trails_list() -> str:
    """Each closure, nearest first: why, until when, the detour, and what the
    site says, in the integration's language."""
    return (TRAIL_CLOSURES + "{% for g in closures %}{% set a = g.attributes %}"
            "**{{ g.name }}** · {{ g.state }} km{{ ' · 🔇 muted' if a.get('muted') }}\n"
            "{{ a.get('reason_text') or 'Closed' }}"
            "{{ ' · from ' ~ " + _trail_date("a.starts") + " if not a.get('started') and a.get('starts') }}"
            "{{ ' · until ' ~ " + _trail_date("a.ends") + " if a.get('ends') }}"
            "{{ ' · ' ~ a.duration if not a.get('ends') and not a.get('starts') and a.get('duration') }}"
            " · {{ 'detour signposted' if a.get('detour') else 'no detour' }}\n"
            "<small>{{ a.get('description') or '' }}"
            "{{ ' [More](' ~ a.link ~ ')' if a.get('link') }}</small>\n\n"
            "{% else %}No closures within the radius.{% endfor %}")


def trails_now_section() -> dict[str, Any]:
    return {"type": "grid", "cards": [
        heading("Trail closures", "mdi:sign-direction-remove"),
        tile(TRAILS, "In force", icon="mdi:sign-direction-remove"),
        {"type": "markdown", "grid_options": {"columns": 6},
         "content": f"{{{{ state_attr('{TRAILS}', 'upcoming') | count }}}} to come · "
                    f"{{{{ state_attr('{TRAILS}', 'muted') | count }}}} muted · "
                    f"within {{{{ state_attr('{TRAILS}', 'radius_km') }}}} km"},
        {"type": "custom:mushroom-chips-card", "chips": [trail_chip(i) for i in range(TRAIL_CHIPS)],
         "visibility": _listed_from(0)},
        {"type": "markdown", "content": "<small>Red: closed now. Amber: announced. Grey: muted, left out of "
                                        "the count, the pill and the notifications. Hold one to mute or "
                                        "unmute it.</small>"},
    ]}


def trails_map_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 2, "cards": [
        heading("Map", "mdi:map-marker-path"),
        {"type": "map", "geo_location_sources": [TRAILS_SOURCE], "entities": ["zone.home"],
         "default_zoom": 12, "grid_options": {"columns": 12, "rows": 8}},
    ]}


def trails_list_section() -> dict[str, Any]:
    return {"type": "grid", "column_span": 2, "cards": [
        heading("Every closure", "mdi:format-list-bulleted"),
        {"type": "markdown", "content": trails_list()},
        {"type": "markdown", "content": "<small>From FEDRO (ASTRA), as SchweizMobil shows them; the cantons "
                                        "report them. Read every 4 hours.</small>"},
        hist({TRAILS: "In force"}, "Closures in force, last 30 days", 720),
    ]}


def build() -> dict[str, Any]:
    return {"views": [
        {"title": "Gotthard", "path": "gotthard", "icon": "mdi:tunnel", "type": "sections", "max_columns": 3,
         "sections": [now_section(), webcam_section(), messages_section(), history_section()]},
        {"title": "Roads", "path": "roads", "icon": "mdi:highway", "type": "sections", "max_columns": 3,
         "sections": [calendar_section(), axenstrasse_section(), road_section("A2"), road_section("A4"), roads_history_section()]},
        {"title": "Passes", "path": "passes", "icon": "mdi:image-filter-hdr", "type": "sections", "max_columns": 3,
         "sections": [passes_section(), conditions_section(), notices_section(), passes_history_section()]},
        {"title": "Traffic", "path": "traffic", "icon": "mdi:car-multiple", "type": "sections", "max_columns": 3,
         "sections": [traffic_gotthard_section(), traffic_map_section(), traffic_table_section(),
                      traffic_history_section()]},
        {"title": "Flights", "path": "flights", "icon": "mdi:airplane", "type": "sections", "max_columns": 3,
         "sections": [flights_now_section(), flight_card_section(), tracked_section(), most_tracked_section(),
                      airport_section(), flights_history_section()]},
        {"title": "Andermatt", "path": "andermatt", "icon": "mdi:gondola", "type": "sections", "max_columns": 3,
         "sections": [ski_overview_section(), resort_section(), *(sector_section(k) for k in SECTORS), ski_history_section()]},
        {"title": "Trails", "path": TRAILS_PATH, "icon": "mdi:hiking", "type": "sections", "max_columns": 3,
         "sections": [trails_now_section(), trails_map_section(), trails_list_section()]},
    ]}
