"""The alert pills on the Mobile dashboard: one entry per pill, in priority order.

Each pill is a UI template helper `binary_sensor.pill_<key>` whose state is
`tmpl`. The dashboard's alert row shows the icons of the active pills in this
order, so the first entries win when more are active than the row has places.

Every pill except those in CRITICAL can be dismissed on the Alerts page: it then
stays hidden until it turns off and on again.

`color_from` (optional) names one or more enum sensors whose highest
yellow/orange/red state overrides `color` in the row and on the Alerts page.

`content` (optional) is a template shown next to the icon in the row, e.g. a count.

`secondary`, `rule`, `data`, `hist` and the optional `summary` (a line that
always shows in the pill's section, on or off) only feed the Alerts sub-page.
`link` (optional) is a dashboard path the pill's card opens there instead of
the entity's more-info. Thresholds live
in `tmpl`; change them here and run `sync.py`, not in the HA UI, or the next
sync puts them back.
"""
f=lambda e,d=0:f"states('{e}')|float({d})"
def since(e,sec):
    return f"(now() - states.{e}.last_changed).total_seconds() > {sec}"
# Entities and devices with this HA label are left out of the low battery,
# device offline, guest down and updates waiting pills. Add or remove it on the phone, in the
# entity's or the device's settings. sync.py creates the label the first time,
# with IGNORED_AT_FIRST in it (the phones, which drain and charge every day);
# after that it's yours: the sync never touches who has it.
IGNORE_LABEL="no_alert_pills"
IGNORE_LABEL_NAME="No alert pills"
IGNORED_AT_FIRST=["sensor.iphone_battery_level","sensor.jans_ipad_battery_level","sensor.silvs_iphone_battery_level"]
SKIP=("{% set skip = label_entities('"+IGNORE_LABEL+"') + (label_devices('"+IGNORE_LABEL+"') | map('device_entities') | sum(start=[])) %}")
LOWBAT=(SKIP+
        "{% set low = states.sensor | selectattr('attributes.device_class','defined') | selectattr('attributes.device_class','eq','battery')"
        " | rejectattr('entity_id','in',skip) | rejectattr('state','in',['unknown','unavailable']) | selectattr('state','is_number')"
        " | map(attribute='state') | map('float') | select('lt',20) | list %}"
        "{% set crit = states.binary_sensor | selectattr('attributes.device_class','defined') | selectattr('attributes.device_class','eq','battery')"
        " | rejectattr('entity_id','in',skip) | selectattr('state','eq','on') | list %}")
LOWBAT_LIST=(SKIP+
        "{% set low = states.sensor | selectattr('attributes.device_class','defined') | selectattr('attributes.device_class','eq','battery')"
        " | rejectattr('entity_id','in',skip) | selectattr('state','is_number') | list %}"
        "{% for s in low if s.state|float < 20 %}{{ s.name }} {{ s.state|round(0) }} %{{ ', ' if not loop.last }}{% else %}All above 20 %{% endfor %}")
# Spook's health checks that fail, from the `failed` list of each of its Happiness
# sensors. Left out: what another pill already says (batteries, updates, repairs),
# an integration retrying (any device switched off does that), and tidiness.
SPOOK_HEALTH=["sensor.spook_happiness_"+k for k in ("reliable","recoverable","secure","system","up_to_date")]
SPOOK_SKIP=["low_batteries","home_assistant_age","repairs_from_integrations","integration_retrying","unused_custom_integrations"]
SPOOK_FAILED=("{% set bad = "+str(SPOOK_HEALTH)+" | map('state_attr','failed') | select | sum(start=[])"
        " | reject('in',"+str(SPOOK_SKIP)+") | map('replace','_',' ') | map('capitalize') | list %}")
REPAIRS="sensor.active_issues"
UPDATES=(SKIP+"{% set ups = states.update | selectattr('state','eq','on') | rejectattr('entity_id','in',skip) | list %}")
TOMORROW="(now() + timedelta(days=1)).date()|string"
WASTE="calendar.waste_collection_schedule_zaku_entsorgung"
WASTE_DAY="(state_attr('"+WASTE+"','start_time') or '')[:10]"
# A plane counts as overhead when it's at least 45° up in the sky (ground
# distance under its altitude) or within 3 km, whichever reaches further, up to
# the integration's 10 km radius. FR24's `distance` is along the ground. A flat
# 3 km let a cruising jet cross in one 20 s update or slip between two, so only
# slow, low planes showed up; a jet at 10 km now stays on for over a minute.
FLIGHTS=("{% set ns = namespace(f=[]) %}{% for f in state_attr('sensor.flightradar24_current_in_area','flights') or [] %}"
         "{% if f.distance is number and f.distance < [3, [(f.altitude|float(0)) * 0.0003048, 10]|min]|max %}"
         "{% set ns.f = ns.f + [f] %}{% endif %}{% endfor %}{% set fl = ns.f | sort(attribute='distance') %}")
TRAIN="sensor.altdorf_zurich"
def hhmm(e): return "(states('"+e+"')|as_datetime|as_local).strftime('%H:%M') if states('"+e+"') not in ['unknown','unavailable']"
NEXT_TRAINS=("{{ "+hhmm(TRAIN+"_departure")+" else '–' }} ({{ states('"+TRAIN+"_line') }}, platform {{ states('"+TRAIN+"_platform') }}"
             "{{ ', +' ~ states('"+TRAIN+"_delay') ~ ' min' if states('"+TRAIN+"_delay')|int(0) > 0 }})"
             " · then {{ "+hhmm(TRAIN+"_departure_1")+" else '–' }} and {{ "+hhmm(TRAIN+"_departure_2")+" else '–' }}"
             " · {{ (states('"+TRAIN+"_trip_duration')|float(0) * 60)|round(0)|int }} min to Zürich"
             "{{ ', ' ~ states('"+TRAIN+"_transfers') ~ ' change(s)' if states('"+TRAIN+"_transfers')|int(0) > 0 }}")
WORKDAY_UR="binary_sensor.workday_sensor_ch_ur"
WORKDAY_ZH="binary_sensor.workday_sensor_ch_zh"
CALENDARS=["calendar.home","calendar.jan_vanthoor_copebit_ch"]
# Calendar start_time is a local "YYYY-MM-DD HH:MM:SS" string without a zone,
# so it is compared as a string against local now() formatted the same way.
SOON=("{% set a = now().strftime('%Y-%m-%d %H:%M:%S') %}{% set b = (now() + timedelta(minutes=60)).strftime('%Y-%m-%d %H:%M:%S') %}"
      "{% set ns = namespace(ev=[]) %}{% for c in "+str(CALENDARS)+" %}{% set s = state_attr(c,'start_time') or '' %}"
      "{% if not state_attr(c,'all_day') and a < s <= b %}{% set ns.ev = ns.ev + [{'t': s, 'm': state_attr(c,'message'), 'c': state_attr(c,'friendly_name')}] %}{% endif %}{% endfor %}"
      "{% set ev = ns.ev | sort(attribute='t') %}")
# Ping integration sensors along the way out: UniFi → Salt Box (10.69.1.1) →
# Salt's first hop past it (10.124.118.1) → Cloudflare (1.1.1.1). Which one
# goes quiet says where the line broke.
SALT_BOX="binary_sensor.salt_box_ping"
SALT_LINE="binary_sensor.salt_line_ping"
INTERNET="binary_sensor.internet_ping"
# Pings can pass while nothing else does (Salt, 2026-11-18: two hours of no web
# with all three pings green). These two go unavailable when a name lookup
# (DNS IP integration: www.google.com via 1.1.1.1) or a page load (Scrape:
# https://www.google.com/) fails.
DNS_CHECK="sensor.dns_check"
WEB_CHECK="sensor.web_check"
DNS_BAD="(states('"+DNS_CHECK+"') in ['unavailable','unknown'] and "+since(DNS_CHECK,300)+")"
WEB_BAD="(states('"+WEB_CHECK+"') in ['unavailable','unknown'] and "+since(WEB_CHECK,300)+")"
OFFLINE=[("camera.g4_instant_high_resolution_channel","G4 Instant camera"),
         ("binary_sensor.athom_smart_plug_fridge_status","Fridge plug"),("binary_sensor.aqara_fridge","Fridge door sensor"),
         ("sensor.aqara_fridge_temp_temperature","Fridge thermometer"),("binary_sensor.aquara_smoke_acn03","Smoke detector"),
         ("sensor.ultimatesensor_scd41_co2","ultimatesensor"),("light.home_gym_dig_quad","Home gym WLED"),
         ("lock.schmatzknauf","Nuki lock"),("sensor.schmatzrouter_state","Router")]
DOWN=(SKIP+"{% set ns = namespace(d=[]) %}{% for e, n in "+str([list(x) for x in OFFLINE])+" if e not in skip %}"
      "{% if states(e) in ['unavailable','unknown'] or (e.endswith(('_status','_connected')) and is_state(e,'off')) %}{% set ns.d = ns.d + [n] %}{% endif %}{% endfor %}")
CLIMATES=["climate.smart_thermostat_mts200b_main_channel","climate.meross_bedroom_mts200b_main_channel","climate.meross_guest_bedroom_mts200b_main_channel_2"]
HEATING="(expand("+str(CLIMATES)+") | selectattr('attributes.hvac_action','defined') | selectattr('attributes.hvac_action','eq','heating') | list)"
PLAYERS=["media_player.living_room","media_player.unnamed_room","media_player.unnamed_room_4","media_player.spotify_jan_van_thoor"]
PLAYING="(expand("+str(PLAYERS)+") | selectattr('state','eq','playing') | list)"
WARN_HOME="sensor.altdorf_ur_weather_warning_next_24_hours"
WARN_MOUNTAINS=["sensor.andermatt_weather_warning_next_24_hours","sensor.oberalppass_weather_warning_next_24_hours"]
LEVEL_RANK="{'none': 0, 'yellow': 1, 'orange': 2, 'red': 3}"
def warn_lines(entities):
    """One line per MeteoSwiss warning: event, level, and when it starts or ends."""
    return ("{% set ns = namespace(seen=[]) %}{% for s in "+str(entities)+" %}{% for w in state_attr(s,'warnings') or [] %}"
            "{% set id = w.event ~ w.region %}{% if id not in ns.seen %}{% set ns.seen = ns.seen + [id] %}"
            "{% set on = w.onset|as_datetime|as_local %}{% set off = w.expires|as_datetime|as_local %}"
            "{{ ' · ' if ns.seen|count > 1 }}{{ w.event }} ({{ w.level }}, {{ w.region }}) "
            "{{ ('until ' ~ off.strftime('%a %H:%M')) if on <= now() else ('from ' ~ on.strftime('%a %H:%M') ~ ' to ' ~ off.strftime('%a %H:%M')) }}"
            "{% endif %}{% endfor %}{% endfor %}")
LIGHTNING="sensor.altdorf_lightning"
COMPASS=("{% set az = states('"+LIGHTNING+"_azimuth')|float(-1) %}"
         "{{ ['N','NE','E','SE','S','SW','W','NW'][((az + 22.5) // 45)|int % 8] if az >= 0 else '' }}")
# MeteoSwiss's weather radar at home, every 5 minutes (the fork's optional
# Radar sensors). Below 0.3 mm/h it's drizzle the radar sees but that barely
# wets anything.
RADAR_RAIN="sensor.altdorf_ur_radar_rain_rate"
RADAR_HAIL="sensor.altdorf_ur_radar_hail_probability"
RADAR_HAIL_SIZE="sensor.altdorf_ur_radar_hail_size"
RAINING="("+f(RADAR_RAIN)+" >= 0.3)"
RADAR_TIME="' (' ~ (state_attr('"+RADAR_RAIN+"','time')|as_datetime|as_local).strftime('%H:%M') ~ ')' if state_attr('"+RADAR_RAIN+"','time')"
REUSS="sensor.reuss_seedorf"
REUSS_LIMIT="input_number.reuss_seedorf_dog_walk_limit"
# MeteoSwiss: what the integration downloaded this month (all places together,
# in MB), the limit you set for it, and each place's switch that pauses its
# downloads. A paused place gets no forecasts, warnings or radar.
METEO_MONTH="sensor.altdorf_ur_downloaded_this_month"
METEO_LIMIT="input_number.meteoswiss_monthly_data_limit"
METEO_SWITCHES=["switch.altdorf_ur_downloads","switch.andermatt_downloads","switch.schlieren_downloads",
                "switch.uri_rotstock_downloads","switch.gross_windgallen_downloads","switch.bristen_downloads",
                "switch.oberalppass_downloads"]
METEO_PAUSED="("+str(METEO_SWITCHES)+" | select('is_state','off') | list)"
# The Altdorf station: the ground 5 cm up, and the snow depth.
GROUND="sensor.altdorf_temperature_5_cm_above_ground"
SNOW_DEPTH="sensor.altdorf_snow_depth"
RADAR_LAST_HOUR="sensor.altdorf_ur_radar_rain_last_hour"
ANDERMATT_LOW_FREEZING="sensor.andermatt_lowest_freezing_level_next_48_hours"
# Helpers the pills read that sync.py creates when missing. Their value is
# yours to change on the Alerts page; sync never resets it.
NUMBERS=[dict(entity=REUSS_LIMIT, name="Reuss Seedorf dog walk limit", min=50, max=700, step=10, initial=150,
              unit_of_measurement="m³/s", icon="mdi:dog-side", mode="box"),
         dict(entity=METEO_LIMIT, name="MeteoSwiss monthly data limit", min=100, max=50000, step=100, initial=3000,
              unit_of_measurement="MB", icon="mdi:download-network", mode="box"),
         dict(entity="input_number.gotthard_jam_limit", name="Gotthard jam limit", min=5, max=180, step=5, initial=30,
              unit_of_measurement="min", icon="mdi:car-multiple", mode="box")]
# Template and History stats helpers sync.py creates and keeps up to date.
# None at the moment.
TEMPLATES=[]
HISTORY_STATS=[]
# The kitchen CO2 strip's 10-minute mean (packages/kitchen_co2.yaml) and the
# level where the strip turns orange: "Air is stuffy" shares both, so the pill
# and the strip agree on when the air is bad.
CO2_MEAN="sensor.kitchen_co2_10min_mean"
CO2_STUFFY=1200
RAIN_24H="sensor.altdorf_rain_24_h"
# The router's CPU temperature jumps several degrees every few seconds, so the
# pill reads a 5-minute mean. The raw sensor stands in while that has no value.
ROUTER_TEMP="sensor.schmatzrouter_cpu_temperature_2"
# HA puts the source's device (SchmatzRouter) in front of the helper's name.
ROUTER_TEMP_5MIN="sensor.schmatzrouter_cpu_temperature_5_min"
ROUTER_HOT=(85, 82)  # on above, off at or below: between them the pill keeps its state
# The Salt Fiber Box's optical transceiver (the salt_fiber integration, salt-fiber/).
# It idles at 67-68 °C in the closed cupboard; common optics are rated to 70 °C.
FIBER_TEMP="sensor.salt_fiber_box_transceiver_temperature"
FIBER_SINCE="sensor.salt_fiber_box_connected_since"
FIBER_LINK="binary_sensor.salt_fiber_box_fiber_link"
FIBER_HOT=(72, 70)  # on above, off at or below
# Statistics helpers the pills read; sync.py creates them when missing.
STATISTICS=[dict(entity=RAIN_24H, name="Altdorf rain 24 h", source="sensor.altdorf_10_minute_rain",
                 characteristic="sum", max_age={"hours": 24, "minutes": 0, "seconds": 0},
                 sampling_size=300, precision=1),
            dict(entity=ROUTER_TEMP_5MIN, name="CPU temperature 5 min", source=ROUTER_TEMP,
                 characteristic="mean", max_age={"hours": 0, "minutes": 5, "seconds": 0},
                 sampling_size=600, precision=1)]
SCHACHEN="sensor.schachen_burglen"
BRUNNEN="sensor.vierwaldstattersee_brunnen_level"
GLETSCH="sensor.rhone_gletsch_discharge"
WARN_ALL=[WARN_HOME]+WARN_MOUNTAINS
# MeteoSwiss puts the snowfall limit in the description of rain and snow
# warnings: "Snowfall limit: 2500 - 1200 m (sinking)". The lowest number wins.
SNOWLINE=("{% set ns = namespace(low=99999) %}{% for s in "+str(WARN_ALL)+" %}{% for w in state_attr(s,'warnings') or [] %}"
          "{% for m in (w.description or '') | regex_findall('Snowfall limit:[^\\n]*') %}"
          "{% for n in m | regex_findall('[0-9]{3,4}') %}{% if n|int < ns.low %}{% set ns.low = n|int %}{% endif %}{% endfor %}"
          "{% endfor %}{% endfor %}{% endfor %}")
# MeteoSwiss's "strong" class (pollen/m³, meant for daily means; these are hourly).
POLLEN_STRONG={"alder": 70, "ash": 100, "beech": 70, "birch": 70, "grasses": 50, "hazel": 70, "oak": 70}
POLLEN="sensor.luzern_pollen"
POLLEN_HIGH=("{% set ns = namespace(hi=[]) %}{% for k, lim in "+str(POLLEN_STRONG)+".items() %}"
             "{% set v = states('"+POLLEN+"_' ~ k)|float(0) %}{% if v >= lim %}{% set ns.hi = ns.hi + [k ~ ' ' ~ (v|round(0)|int)] %}{% endif %}{% endfor %}")
PROX="sensor.1_node_prox"
# Proxmox guests and storages, found by entity id so new ones are picked up
# without editing this file: sensor.3_ct_<name>_<id>_status, sensor.4_vm_…,
# sensor.5_storage_<name>_usage.
GUESTS="states.sensor | selectattr('entity_id','match','sensor\\\\.(3_ct|4_vm)_.+_status$') | list"
GUEST_NAME="| regex_replace('^[0-9]+\\\\. (CT|VM): ','') | regex_replace(' Status$','') | replace('-(',' (')"
DOWN_GUESTS=(SKIP+"{% set ns = namespace(d=[]) %}{% for g in "+GUESTS+" if g.entity_id not in skip %}"
             "{% if g.attributes.expected_state == 'running' and g.state|lower != 'running' and g.state not in ['unknown','unavailable'] %}"
             "{% set ns.d = ns.d + [(g.name "+GUEST_NAME+") ~ ': ' ~ g.state] %}{% endif %}{% endfor %}")
STORAGES="states.sensor | selectattr('entity_id','match','sensor\\\\.5_storage_.+_usage$') | list"
FULL_STORAGES=("{% set ns = namespace(f=[]) %}{% for s in "+STORAGES+" %}{% if s.state|float(0) > 85 %}"
               "{% set ns.f = ns.f + [(s.name | regex_replace('^5\\\\. Storage: ','') | regex_replace(' Usage$','')) ~ ' ' ~ (s.state|float|round(0)|int) ~ ' %'] %}{% endif %}{% endfor %}")
GUEST_TABLE=("| Guest | Status | CPU | RAM |\n|:--|:--|--:|--:|\n{% for g in "+GUESTS+" | sort(attribute='entity_id') %}{% set b = g.entity_id[:-7] %}"
             "| {{ g.name "+GUEST_NAME+" }} | {{ g.state }} | {{ states(b ~ '_cpu_usage')|float(0)|round(1) }} % "
             "| {{ states(b ~ '_ram_used')|float(0)|round(1) }} / {{ states(b ~ '_ram_total')|float(0)|round(1) }} GB |\n{% endfor %}")
STORAGE_TABLE=("| Storage | Used | Of | |\n|:--|--:|--:|--:|\n{% for s in "+STORAGES+" | sort(attribute='entity_id') %}{% set b = s.entity_id[:-6] %}"
               "| {{ s.name | regex_replace('^5\\\\. Storage: ','') | regex_replace(' Usage$','') }} | {{ states(b ~ '_used')|float(0)|round(0)|int }} GB "
               "| {{ states(b ~ '_total')|float(0)|round(0)|int }} GB | {{ s.state|float(0)|round(0)|int }} % |\n{% endfor %}")
FOHN_DIFF="sensor.altdorf_ur_fohn_pressure_difference"
FOHN_OUTLOOK="sensor.altdorf_ur_fohn_outlook"
CLIM="sensor.altdorf"
MONTH_DAYS="state_attr('"+CLIM+"_month_vs_normal','days')|int(0) >= 15"
def month_pill(key,name,icon,color,cond,secondary,rule):
    return dict(key=key,group="Climate",name=name,icon=icon,color=color,tmpl="{{ "+MONTH_DAYS+" and "+cond+" }}",
                secondary=secondary,rule=rule+" Counted from the 15th of the month, so one odd day at the start can't trigger it.",
                data=[(CLIM+"_month_vs_normal","Temperature vs normal"),(CLIM+"_month_s_rain_vs_normal","Rain vs normal"),
                      (CLIM+"_month_s_sunshine_vs_normal","Sunshine vs normal")],hist=[])
RAIN_PCT="states('"+CLIM+"_month_s_rain_vs_normal')|float(100)"
SUN_PCT="states('"+CLIM+"_month_s_sunshine_vs_normal')|float(100)"
MONTH_T="states('"+CLIM+"_month_vs_normal')|float(0)"
MONTH_TEXT=("{{ state_attr('"+CLIM+"_month_vs_normal','days') }} days: {{ '%+.1f'|format("+MONTH_T+") }} °C, "
            "{{ "+RAIN_PCT+"|round(0)|int }} % of normal rain ({{ state_attr('"+CLIM+"_month_s_rain_vs_normal','rain') }} of {{ state_attr('"+CLIM+"_month_s_rain_vs_normal','normal_rain') }} mm), "
            "{{ "+SUN_PCT+"|round(0)|int }} % of normal sunshine")
HIGH="state_attr('"+CLIM+"_high_vs_normal','high')"
LOW="state_attr('"+CLIM+"_low_vs_normal','low')"
RECORD="sensor.altdorf_record_high_for_the_date"
# The WireGuard VPN on AWS, pushed in by the wg-vpn Terraform stack's
# EventBridge webhook (automation "WG VPN: receive AWS EventBridge"). The free
# allowance is AWS's 100 GB of free egress a month; the bill is the whole AWS
# account's month to date.
VPN="input_number.wg_vpn_"
VPN_LINK="/dashboard-vpn/usage"  # dashboards/vpn/build.py LINK
VPN_USED=f(VPN+"free_allowance_used")
VPN_BILL=VPN+"aws_bill_month_to_date"
VPN_PEERS=[(VPN+"mac_egress_month_to_date","Mac"),(VPN+"denise_egress_month_to_date","Denise"),(VPN+"phone_egress_month_to_date","Phone")]
VPN_LINE=("{{ "+f(VPN+"egress_month_to_date")+"|round(1) }} GB out this month, {{ "+VPN_USED+"|round(0)|int }} % of the free 100 GB · "
          +", ".join(n+" {{ "+f(e)+"|round(1) }} GB" for e,n in VPN_PEERS))
def vpn_pill(key,name,icon,color,lo,hi,rule):
    """One step of the free allowance. Only one step is on at a time, so each
    new step shows up again even when the one before was dismissed."""
    cond=VPN_USED+" >= "+str(lo)+(" and "+VPN_USED+" < "+str(hi) if hi else "")
    return dict(key=key,group="VPN",name=name,icon=icon,color=color,tmpl="{{ "+cond+" }}",
                content="{{ "+VPN_USED+"|round(0)|int }}%",secondary=VPN_LINE,summary=VPN_LINE,rule=rule,
                data=[(VPN+"free_allowance_used","Free allowance used"),(VPN+"egress_month_to_date","Egress this month")]+VPN_PEERS,
                hist=[VPN+"free_allowance_used"],link=VPN_LINK)
# The Gotthard integration (github.com/janvt/homeassistant-gotthard): FEDRO's
# traffic messages for the tunnel's queues and closures, and the Axenstrasse.
# The open/closed sensors list what closes them in `closures`.
GOTTHARD_TUNNEL="binary_sensor.gotthard_tunnel"
AXENSTRASSE="binary_sensor.national_roads_axenstrasse"
ROADS_LINK="/dashboard-infrastructure/roads"  # dashboards/infrastructure/build.py
GOTTHARD_LINK="/dashboard-infrastructure/gotthard"
GOTTHARD_DELAY={"north":"sensor.gotthard_delay_before_the_north_portal","south":"sensor.gotthard_delay_before_the_south_portal"}
GOTTHARD_QUEUE={"north":"sensor.gotthard_queue_before_the_north_portal","south":"sensor.gotthard_queue_before_the_south_portal"}
GOTTHARD_JAM_LIMIT="input_number.gotthard_jam_limit"
# From the traffic counters, opt in in the integration: speeds below 40 km/h
# at the stations before a portal, and vehicles counted on the Axenstrasse.
# Without the counters these entities don't exist and the pills ignore them.
QUEUE_FORMING={"south":"binary_sensor.gotthard_queue_forming_before_the_north_portal",
               "north":"binary_sensor.gotthard_queue_forming_before_the_south_portal"}
AXEN_TRAFFIC="binary_sensor.national_roads_axenstrasse_traffic"
TRAFFIC_LINK="/dashboard-infrastructure/traffic"
def speed(key,direction): return f"sensor.{key}_{direction}bound_speed"
APPROACH_SPEEDS=("Southbound: Wassen {{ "+f(speed("a2_wassen","south"))+"|round(0)|int }}, Göschenen {{ "+f(speed("a2_goschenen","south"))+"|round(0)|int }} km/h"
                 " · northbound: Quinto {{ "+f(speed("a2_quinto","north"))+"|round(0)|int }} km/h")
GOTTHARD_WORST="["+f(GOTTHARD_DELAY["north"])+", "+f(GOTTHARD_DELAY["south"])+"]|max"
def closed_line(e):
    """What closes it, without the message's "Freigegeben:", and until when."""
    return ("{% set c = state_attr('"+e+"','closures') or [] %}"
            "{% if c %}{{ c[0].text | regex_replace('^[^:]+: ', '') | truncate(160) }}"
            "{{ ' · until ' ~ (as_timestamp(c[0].get('until')) | timestamp_custom('%a %H:%M')) if c[0].get('until') }}"
            "{{ ' (+' ~ (c|count - 1) ~ ' more)' if c|count > 1 }}{% else %}Open{% endif %}")
GOTTHARD_QUEUES=" · ".join(f"{side} before {town}: "
                           "{{ '%.1f km, '|format("+f(GOTTHARD_QUEUE[p])+") if "+f(GOTTHARD_QUEUE[p])+" > 0 }}"
                           "{{ "+f(GOTTHARD_DELAY[p])+"|int }} min"
                           for p,side,town in (("north","Southbound","Göschenen"),("south","Northbound","Airolo")))
# The Anker 757 as the home lab's UPS. It has no data interface, so mains is
# inferred: binary_sensor.mains_power goes off when the Home Lab plug (in front
# of the 757) and the fridge plug are both gone for a minute. The charge is a
# time-based estimate from when the outage started, and
# automation.home_lab_ups_mains_power_alerts runs script.home_lab_graceful_shutdown
# when it stays below input_number.ups_shutdown_threshold for 2 minutes: every
# container except HA (nicely, then forced), then the Synology. Proxmox and HA
# keep running; shutting the host down is a manual script.
# SED earthquakes: every quake within 150 km is a geo_location entity (state:
# km from home; `time`: UTC without a zone). "Felt here" is rough: M 2.5 is
# felt near the epicentre, M 3.5 for some 100 km round it (SED's scale). The
# sensor ids carry the config entry's tail: keep them in step with EARTHQUAKES
# in dashboards/weather/locations.py.
QUAKE="sensor.sed_earthquakes_{}_150km_cmbz"
QUAKES_LINK="/dashboard-weather/earthquakes"  # dashboards/weather/build.py QUAKES_PATH
# Where a pill's card opens when it explains more than its own sensor: the
# view that shows its data, rather than the sensor's more-info.  The paths
# are the views' in dashboards/weather/locations.py, dashboards/infrastructure
# and the Mobile dashboard's rooms.
WEATHER_LINK="/dashboard-weather/{}"
ALTDORF_LINK=WEATHER_LINK.format("altdorf")       # home: radar, lightning, normals, pollen, Föhn
ANDERMATT_LINK=WEATHER_LINK.format("andermatt")   # SLF bulletin, IMIS, snow, warnings
RIVERS_LINK=WEATHER_LINK.format("overview")       # the rivers section
WINDGALLEN_LINK=WEATHER_LINK.format("mtn-gross-windgallen")
OBERALPPASS_LINK=WEATHER_LINK.format("mtn-oberalppass")
FLIGHTS_LINK="/dashboard-infrastructure/flights"
SKI_LINK="/dashboard-infrastructure/andermatt"     # Andermatt Live and LiftRadar: lifts, slopes, snow
# LiftRadar's entities of Andermatt+Sedrun+Disentis. Keep in step with RESORT
# in dashboards/infrastructure/build.py.
RESORT="sensor.andermatt_sedrun_disentis_"
RESORT_OPEN="binary_sensor.andermatt_sedrun_disentis_open"
TRAILS_LINK="/dashboard-infrastructure/trails"     # Swiss Trail Closures: map, list, mute
MOBILE_LINK="/dashboard-mobile/{}"
FELT=("{% set ns = namespace(q=[]) %}{% for g in states.geo_location | selectattr('attributes.source','eq','sed_earthquakes') %}"
      "{% set m = g.attributes.magnitude|float(0) %}{% set d = g.state|float(999) %}"
      "{% set t = ((g.attributes.time or '') ~ '+00:00')|as_datetime(none) %}"
      "{% if t and now() - t < timedelta(hours=24) and (m >= 3.5 or (m >= 2.5 and d <= 50)) %}{% set ns.q = ns.q + [g] %}{% endif %}"
      "{% endfor %}{% set felt = ns.q | sort(attribute='attributes.magnitude', reverse=true) %}")
# Swiss Trail Closures: the hiking trails closed within its radius of home.
# The sensor counts those in force, the muted ones left out (mute them on the
# Trails view); `closures` lists them, nearest first, without `ends` when
# the site gives no date. Keep in step with TRAILS
# in dashboards/infrastructure/build.py.
TRAILS="sensor.outside_trail_closures_near_schmatzhome"
TRAILS_LIST=("{% for c in state_attr('"+TRAILS+"','closures') or [] %}{{ c.title }} {{ c.distance_km }} km"
             "{{ ' (until ' ~ strptime(c.ends, '%Y-%m-%d').strftime('%-d %b') ~ ')' if c.get('ends') }}{{ ', ' if not loop.last }}"
             "{% else %}None in force{% endfor %}")
MAINS="binary_sensor.mains_power"
UPS_PCT="sensor.anker_757_battery_estimate"
UPS_LOAD="input_number.anker_757_load_on_battery"
UPS_CAP="input_number.anker_757_usable_capacity"
OUTAGE_START="input_datetime.mains_outage_started"
SHUTDOWN="script.home_lab_graceful_shutdown"
UPS_THRESHOLD="input_number.ups_shutdown_threshold"
UPS_HOURS="(("+f(UPS_PCT)+" - "+f(UPS_THRESHOLD,50)+") / 100 * "+f(UPS_CAP,1040)+" / "+f(UPS_LOAD,75)+")"
def no_data(e,what,line):
    """`line`, or a plain "no reading" when the pill's source is gone or silent:
    a pill on a dead entity is off, which reads as "all fine"."""
    return ("{% if states('"+e+"') in ['unknown','unavailable'] %}**No reading:** "+what+" isn't reporting, so this alert can't turn on."
            "{% else %}"+line+"{% endif %}")
# Pills you clear by acting (closing a door, checking the fridge) rather than
# by acknowledging them. These can't be dismissed on the Alerts page.
CRITICAL={"smoke_or_co","front_door_open","unlocked_nobody_home","fridge_open","fridge_not_cooling","heating_while_away"}
ALERTS=[
 # --- safety
 dict(key="smoke_or_co",link=MOBILE_LINK.format("hallway"),group="Safety",name="Smoke or CO alarm",icon="mdi:smoke-detector-alert",color="red",
   tmpl="{{ is_state('binary_sensor.aquara_smoke_acn03','on') or is_state('binary_sensor.g4_instant_co_alarm_detected','on') }}",
   secondary="Smoke {{ states('binary_sensor.aquara_smoke_acn03') }} · CO {{ states('binary_sensor.g4_instant_co_alarm_detected') }}",
   rule="On when the Aqara smoke detector or the G4 Instant CO detector raises an alarm.",
   data=[("binary_sensor.aquara_smoke_acn03","Smoke detector"),("binary_sensor.g4_instant_co_alarm_detected","CO detector"),("sensor.aquara_smoke_acn03_battery","Smoke detector battery")],hist=[]),
 dict(key="front_door_open",link=MOBILE_LINK.format("hallway"),group="Safety",name="Front door open",icon="mdi:door-open",color="red",
   tmpl="{{ is_state('binary_sensor.schmatzknauf_door_sensor','on') and "+since("binary_sensor.schmatzknauf_door_sensor",120)+" }}",
   secondary="Open since {{ states.binary_sensor.schmatzknauf_door_sensor.last_changed | as_local | relative_time }}",
   rule="On when the front door has been open for more than 2 minutes.",
   data=[("binary_sensor.schmatzknauf_door_sensor","Door"),("lock.schmatzknauf","Lock")],hist=[]),
 dict(key="unlocked_nobody_home",link=MOBILE_LINK.format("hallway"),group="Safety",name="Unlocked, nobody home",icon="mdi:lock-open-alert",color="red",
   tmpl="{{ not is_state('lock.schmatzknauf','locked') and states('lock.schmatzknauf') not in ['unknown','unavailable'] and states.person | selectattr('state','eq','home') | list | count == 0 }}",
   secondary="Lock is {{ states('lock.schmatzknauf') }} and everyone is away",
   rule="On when the Nuki lock isn't locked while nobody is home.",
   data=[("lock.schmatzknauf","Lock"),("person.jan","Jan"),("person.silvia","Silvia"),("sensor.schmatzknauf_battery","Lock battery")],hist=[]),
 # --- home lab power
 dict(key="home_lab_shutting_down",group="Proxmox",name="Home lab shutting down",icon="mdi:power",color="red",
   tmpl="{{ is_state('"+SHUTDOWN+"','on') }}",
   secondary="Stopping the containers, then the Synology. Proxmox and Home Assistant keep running",
   rule="On while the UPS shutdown script runs: it asks every container except Home Assistant to shut down, force-stops any still up after 60 s, then shuts down the Synology. It takes seconds. Proxmox and Home Assistant stay on the 757.",
   data=[(SHUTDOWN,"Shutdown script"),(UPS_PCT,"757 estimate"),(MAINS,"Mains")],hist=[]),
 dict(key="on_battery",group="Proxmox",name="Home lab on battery",icon="mdi:transmission-tower-off",color="orange",
   tmpl="{{ is_state('"+MAINS+"','off') }}",
   content="{{ "+f(UPS_PCT)+"|int }}%",
   secondary="Mains off since {{ (state_attr('"+OUTAGE_START+"','timestamp')|timestamp_local)[11:16] if state_attr('"+OUTAGE_START+"','timestamp') }}"
             " · 757 ~{{ "+f(UPS_PCT)+"|int }} % (estimate) · Synology off at {{ "+f(UPS_THRESHOLD,50)+"|int }} % in ~{{ [0, "+UPS_HOURS+"]|max|round(1) }} h",
   rule="On while mains power is off: the Home Lab plug (in front of the Anker 757) and the fridge plug have both been offline for a minute. "
        "The 757 has no data interface, so its charge is estimated from the time since the outage started, the load and the usable capacity set here. "
        "Below the threshold set here (held for 2 minutes) the containers and the Synology shut down gracefully; Proxmox and Home Assistant keep running.",
   data=[(MAINS,"Mains"),(UPS_PCT,"757 estimate"),(OUTAGE_START,"Outage started"),(UPS_THRESHOLD,"Shutdown threshold"),(UPS_LOAD,"Load on battery"),(UPS_CAP,"Usable capacity"),
         ("binary_sensor.hallway_smart_plug_home_lab_status","Home Lab plug online"),("binary_sensor.athom_smart_plug_fridge_status","Fridge plug online")],
   hist=[MAINS,"sensor.hallway_smart_plug_home_lab_power"]),
 # --- kitchen
 dict(key="heating_while_away",group="Home",name="Heating while away",icon="mdi:radiator",color="deep-orange",
   tmpl="{{ "+HEATING+" | count > 0 and states.person | selectattr('state','eq','home') | list | count == 0 }}",
   secondary="{{ "+HEATING+" | map(attribute='name') | join(', ') }} heating, nobody home",
   rule="On when a Meross thermostat is actively heating while nobody is home.",
   data=[(c,n) for c,n in zip(CLIMATES,["Living area","Bedroom","Guest bedroom"])]+[("person.jan","Jan"),("person.silvia","Silvia")],hist=[]),
 dict(key="fridge_not_cooling",link=MOBILE_LINK.format("kitchen"),group="Kitchen",name="Fridge not cooling",icon="mdi:fridge-alert",color="red",
   tmpl="{{ "+f("sensor.athom_smart_plug_fridge_power",99)+" < 1 and "+since("sensor.athom_smart_plug_fridge_power",7200)+" }}",
   secondary="0 W since {{ states.sensor.athom_smart_plug_fridge_power.last_changed | as_local | relative_time }} · inside {{ states('sensor.aqara_fridge_temp_temperature') }} °C",
   rule="On when the fridge plug has drawn no power for more than 2 hours (the compressor normally cycles every hour or so).",
   data=[("sensor.athom_smart_plug_fridge_power","Fridge power"),("sensor.aqara_fridge_temp_temperature","Inside temperature"),("binary_sensor.athom_smart_plug_fridge_status","Plug online")],
   hist=["sensor.athom_smart_plug_fridge_power"]),
 dict(key="fridge_open",link=MOBILE_LINK.format("kitchen"),group="Kitchen",name="Fridge open",icon="mdi:fridge-industrial-alert-outline",color="orange",
   tmpl="{{ is_state('binary_sensor.aqara_fridge','on') and "+since("binary_sensor.aqara_fridge",60)+" }}",
   secondary="Open since {{ states.binary_sensor.aqara_fridge.last_changed | as_local | relative_time }}",
   rule="On when the fridge door has been open for more than 60 seconds.",
   data=[("binary_sensor.aqara_fridge","Fridge door"),("sensor.aqara_fridge_temp_temperature","Inside temperature")],hist=[]),
 dict(key="fridge_too_warm",link=MOBILE_LINK.format("kitchen"),group="Kitchen",name="Fridge too warm",icon="mdi:thermometer-alert",color="orange",
   tmpl="{{ "+f("sensor.aqara_fridge_temp_temperature",0)+" > 8 and "+since("sensor.aqara_fridge_temp_temperature",900)+" }}",
   secondary="{{ states('sensor.aqara_fridge_temp_temperature') }} °C inside",
   rule="On when the fridge thermometer has read above 8 °C for 15 minutes. It usually sits around 7 °C, which is warm; 4–5 °C is ideal.",
   data=[("sensor.aqara_fridge_temp_temperature","Inside temperature"),("sensor.aqara_fridge_temp_humidity","Inside humidity"),("sensor.aqara_fridge_temp_battery","Thermometer battery")],
   hist=["sensor.aqara_fridge_temp_temperature"]),
 # --- weather now (existing helpers)
 dict(key="device_offline",group="Maintenance",name="Device offline",icon="mdi:lan-disconnect",color="red",
   tmpl=DOWN+"{{ ns.d | count > 0 }}",
   secondary=DOWN+"{{ ns.d | join(', ') }} offline",
   summary=DOWN+"{{ (ns.d | join(', ') ~ ' offline') if ns.d else 'All key devices are online.' }}",
   rule="On when one of the key devices (camera, Nuki lock, fridge plug and sensors, smoke detector, ultimatesensor, home gym WLED, router) is unavailable or reports itself disconnected. Anything labelled \"No alert pills\" (the entity or its device) is left out.",
   data=OFFLINE[:6],hist=[]),
 dict(key="salt_box_down",group="Maintenance",name="Salt Box down",icon="mdi:router-wireless-off",color="red",
   tmpl="{{ is_state('"+SALT_BOX+"','off') }}",
   secondary="Not answering for {{ states."+SALT_BOX+".last_changed | as_local | relative_time }} · restart the Salt Box",
   rule="On while the Salt Box (10.69.1.1, between the UniFi router and the fibre) doesn't answer pings. Everything past it is unreachable then too.",
   data=[(SALT_BOX,"Salt Box"),(SALT_LINE,"Salt line"),(INTERNET,"Internet")],hist=[SALT_BOX,INTERNET]),
 dict(key="internet_down",group="Maintenance",name="Internet down",icon="mdi:web-off",color="red",
   tmpl="{{ is_state('"+INTERNET+"','off') and is_state('"+SALT_BOX+"','on') }}",
   secondary="{% if is_state('"+SALT_LINE+"','off') %}Salt Box answers, Salt's line doesn't: the fibre or Salt{% else %}Salt's line answers, 1.1.1.1 doesn't: further out{% endif %}"
             " · down for {{ states."+INTERNET+".last_changed | as_local | relative_time }}",
   rule="On when 1.1.1.1 stops answering pings while the Salt Box still does. If Salt's first hop past the box (10.124.118.1) is quiet too, the break is the line or Salt; if it answers, it's further out.",
   data=[(INTERNET,"Internet (1.1.1.1)"),(SALT_LINE,"Salt line (10.124.118.1)"),(SALT_BOX,"Salt Box (10.69.1.1)")],hist=[INTERNET,SALT_LINE,SALT_BOX]),
 dict(key="internet_broken",group="Maintenance",name="Internet broken",icon="mdi:web-remove",color="red",
   tmpl="{{ is_state('"+INTERNET+"','on') and ("+DNS_BAD+" or "+WEB_BAD+") }}",
   secondary="Pings get through, {% if "+DNS_BAD+" and "+WEB_BAD+" %}name lookups and web pages don't{% elif "+DNS_BAD+" %}name lookups don't{% else %}web pages don't{% endif %}"
             " · since {{ (states."+DNS_CHECK+".last_changed if "+DNS_BAD+" else states."+WEB_CHECK+".last_changed) | as_local | relative_time }}",
   rule="On when 1.1.1.1 still answers pings but, for 5 minutes or more, a name lookup (www.google.com via 1.1.1.1) or loading https://www.google.com/ fails. The line is up for pings only, so the other internet pills stay off.",
   data=[(DNS_CHECK,"Name lookup"),(WEB_CHECK,"Web page"),(INTERNET,"Internet (1.1.1.1)")],hist=[DNS_CHECK,WEB_CHECK,INTERNET]),
# The bedroom blinds' Shelly 2PM sits in the tightest wall box in the flat,
# right where the motor cable's conduit comes in from the cold blind housing.
# Its predecessor died of condensate corrosion (Nov 2026): first the radio,
# then everything. A weakening signal is the early warning, dropping off the
# network the late one. The dew point and the conduit margin (outside minus
# the bedroom's dew point, below 0 the outer end of the conduit can condense)
# are UI template helpers, only shown here as context.
 dict(key="bedroom_shades_relay",link=MOBILE_LINK.format("bedroom"),group="Maintenance",name="Bedroom shades relay unwell",icon="mdi:blinds-horizontal-closed",color="orange",
   tmpl="{{ (is_state('cover.bedroom_shades','unavailable') and "+since("cover.bedroom_shades",600)+")"
        " or "+f("sensor.bedroom_bedroom_shades_signal_strength",0)+" < -75 }}",
   secondary="{{ 'Offline since ' ~ (states.cover.bedroom_shades.last_changed|as_local).strftime('%a %H:%M') if is_state('cover.bedroom_shades','unavailable')"
             " else 'Wi-Fi at ' ~ states('sensor.bedroom_bedroom_shades_signal_strength') ~ ' dBm (usually around -63)' }}",
   summary="{{ 'Wi-Fi ' ~ states('sensor.bedroom_bedroom_shades_signal_strength') ~ ' dBm' }}"
           " · {{ 'up since ' ~ (states('sensor.bedroom_bedroom_shades_uptime')|as_datetime|as_local).strftime('%a %d.%m. %H:%M') if states('sensor.bedroom_bedroom_shades_uptime') not in ['unknown','unavailable'] else 'uptime unknown' }}"
           " · conduit margin {{ states('sensor.bedroom_conduit_condensation_margin') }} °C",
   rule="On when the bedroom blinds' Shelly has been offline for 10 minutes, or its Wi-Fi drops below -75 dBm. Its box is the one where condensate from the blind conduit killed the last one; a fading signal is the first sign of corrosion near the radio.",
   data=[("sensor.bedroom_bedroom_shades_signal_strength","Wi-Fi signal"),("sensor.bedroom_bedroom_shades_uptime","Up since"),
         ("sensor.bedroom_bedroom_shades_temperature","Chip temperature"),("sensor.bedroom_dew_point","Bedroom dew point"),
         ("sensor.bedroom_conduit_condensation_margin","Conduit margin")],
   hist=["sensor.bedroom_bedroom_shades_signal_strength","sensor.bedroom_conduit_condensation_margin"]),
# The same box, from the weather side. The margin is outside air minus the
# bedroom's dew point, so it assumes the conduit's outer end sits at outside
# temperature: a pessimistic stand-in that is on for most of a cold week, and
# it can't see whether plugging the conduit helped (nothing about the conduit
# goes into it). Shown anyway as a data point; dismiss it when it's noise.
# The risk sensor is a UI Threshold helper on the margin (below 0, 0.5 °C hysteresis).
 dict(key="conduit_condensation",link=MOBILE_LINK.format("bedroom"),group="Maintenance",name="Bedroom conduit can condense",icon="mdi:water-alert-outline",color="blue",
   tmpl="{{ is_state('binary_sensor.bedroom_conduit_condensation_risk','on') }}",
   secondary="Outside {{ states('sensor.ruuvi_outside_temperature')|float(0)|round(1) }} °C, bedroom dew point {{ states('sensor.bedroom_dew_point') }} °C"
             " · margin {{ states('sensor.bedroom_conduit_condensation_margin') }} °C",
   summary="{{ 'Margin ' ~ states('sensor.bedroom_conduit_condensation_margin') ~ ' °C' }}",
   rule="On when the outside air is colder than the bedroom's dew point (the margin below 0 °C, off again above 0.5 °C), so the outer end of the blind conduit into the bedroom shades' box could condense. A worst case: the conduit is never quite as cold as the outside air, and the number doesn't change if the conduit is plugged.",
   data=[("sensor.bedroom_conduit_condensation_margin","Conduit margin"),("sensor.ruuvi_outside_temperature","Outside"),
         ("sensor.bedroom_dew_point","Bedroom dew point"),("sensor.bedroom_bedroom_shades_temperature","Relay chip temperature")],
   hist=["sensor.bedroom_conduit_condensation_margin"]),
# Every Shelly relay in a wall box (and the hallway Pro 1PM in the board).
# Both sensors are UI helpers: a Min/max (max) over the relays' chip
# temperatures with a Threshold on it (above 70 °C, 3 °C hysteresis), and a
# binary sensor group of their overheating/overpowering/overvoltage/overcurrent flags.
 dict(key="relay_protection",group="Maintenance",name="Relay protection tripped",icon="mdi:flash-alert",color="red",
   tmpl="{{ is_state('binary_sensor.wall_relay_protection_tripped','on') }}",
   secondary="{{ expand('binary_sensor.wall_relay_protection_tripped') | selectattr('state','eq','on') | map(attribute='name') | join(', ') }}",
   rule="On when any wall relay's own protection trips: overheating, overpowering, overvoltage or overcurrent.",
   data=[("binary_sensor.wall_relay_protection_tripped","Any relay tripped"),("sensor.wall_relay_hottest_temperature","Hottest relay")],
   hist=["binary_sensor.wall_relay_protection_tripped"]),
 dict(key="relay_hot",group="Maintenance",name="Wall relay running hot",icon="mdi:fire-alert",color="orange",
   tmpl="{{ is_state('binary_sensor.wall_relay_running_hot','on') }}",
   secondary="{{ state_attr(state_attr('sensor.wall_relay_hottest_temperature','max_entity_id'),'friendly_name') or 'A relay' }} at {{ states('sensor.wall_relay_hottest_temperature') }} °C",
   summary="{{ 'Hottest ' ~ states('sensor.wall_relay_hottest_temperature') ~ ' °C' }}",
   rule="On when the hottest wall relay's chip is above 70 °C, until it falls to 67 °C. At idle the Plus 2PMs sit around 50–55 °C, the Gen4s around 43–45 °C.",
   data=[("sensor.wall_relay_hottest_temperature","Hottest relay"),("sensor.kitchen_spots_switch_0_device_temperature","Kitchen spots"),
         ("sensor.shellyplus2pm_cc7b5c894ba4_device_temperature","Kitchen shades"),("sensor.guest_bedroom_shades_device_temperature","Guest bedroom shades"),
         ("sensor.bedroom_bedroom_shades_temperature","Bedroom shades"),("sensor.shelly2pmg4_58e6c53c1f54_temperature","Living room shades"),
         ("sensor.bathroom_spot_temperature","Bathroom lights"),("sensor.hallway_spots_switch_0_device_temperature","Hallway spots")],
   hist=["sensor.wall_relay_hottest_temperature"]),
 dict(key="guest_down",group="Proxmox",name="Guest down",icon="mdi:server-remove",color="red",
   tmpl=DOWN_GUESTS+"{{ ns.d | count > 0 }}",
   secondary=DOWN_GUESTS+"{{ ns.d | join(', ') }}",
   summary=GUEST_TABLE,
   rule="On when a VM or container that is set to start at boot isn't running. Guests you stopped on purpose (not started at boot) don't count. New guests are picked up automatically. Anything labelled \"No alert pills\" (the entity or its device) is left out.",
   data=[("sensor.4_vm_haos_100_status","Home Assistant VM")],hist=[]),
 dict(key="meteoswiss_paused",group="Maintenance",name="MeteoSwiss paused",icon="mdi:download-off",color="red",
   tmpl="{{ "+METEO_PAUSED+" | count > 0 }}",
   secondary="Paused: {{ "+METEO_PAUSED+" | map('state_attr','friendly_name') | map('replace',' Downloads','') | join(', ') }} · no forecasts, warnings or radar for them",
   rule="On while a MeteoSwiss place's Downloads switch is off. A paused place keeps its last values but gets no new forecasts, measurements, warnings or radar, so a warning would be missed.",
   data=[(e,e.split('.')[1].replace('_downloads','').replace('_',' ').title()) for e in METEO_SWITCHES],hist=[]),
 dict(key="meteoswiss_data_allowance",group="Maintenance",name="MeteoSwiss data nearly used",icon="mdi:download-network",color="orange",
   tmpl="{% set lim = states('"+METEO_LIMIT+"')|float(0) %}{{ lim > 0 and "+f(METEO_MONTH)+" >= lim * 0.8 }}",
   secondary="{{ "+f(METEO_MONTH)+"|round(0)|int }} of {{ states('"+METEO_LIMIT+"')|int }} MB this month, all places together",
   rule="On when MeteoSwiss has downloaded 80 % of your monthly limit this month. It counts from the first of the month (local time), for all places together.",
   data=[(METEO_MONTH,"This month"),(METEO_LIMIT,"Your limit"),("sensor.altdorf_ur_downloaded_last_24_hours","Last 24 h")],hist=[METEO_MONTH]),
 dict(key="earthquake_felt",group="Earthquakes",name="Earthquake",icon="mdi:vibrate",color="deep-orange",
   tmpl=FELT+"{{ felt | count > 0 }}",
   secondary=FELT+"{% if felt %}{% set g = felt[0] %}{% set t = (g.attributes.time ~ '+00:00')|as_datetime %}M {{ '%.1f'|format(g.attributes.magnitude|float(0)) }} · {{ g.attributes.place }}, {{ g.state|float(0)|round(0)|int }} km away, {{ g.attributes.depth_km }} km deep · {{ (t|as_local).strftime('%H:%M') }} ({{ relative_time(t) }} ago){{ ' · ' ~ (felt|count - 1) ~ ' more' if felt|count > 1 }}{% else %}None felt in the last 24 h{% endif %}",
   summary="Latest: {{ states('"+QUAKE.format("latest_summary")+"') }}",
   rule="On for 24 hours after an earthquake that may have been felt at home, from the Swiss Seismological Service (SED): magnitude 2.5 or more within 50 km, or 3.5 or more within 150 km. From magnitude 3 the SED usually publishes a rapid assessment.",
   data=[(QUAKE.format("latest_summary"),"Latest"),(QUAKE.format("count"),"Earthquakes (150 km, 30 days)")],
   hist=[QUAKE.format("count")],link=QUAKES_LINK),
 dict(key="hail",link=ALTDORF_LINK,group="Weather now",name="Hail",icon="mdi:weather-hail",color="red",
   tmpl="{{ "+f(RADAR_HAIL)+" >= 50 }}",
   secondary="{{ "+f(RADAR_HAIL)+"|round(0)|int }} % chance of hail at home on the radar{{ ', stones up to ' ~ "+f(RADAR_HAIL_SIZE)+"|round(0)|int ~ ' mm' if "+f(RADAR_HAIL_SIZE)+" > 0 }}",
   rule="On when MeteoSwiss's radar gives a 50 % chance of hail or more over the home's square kilometre. Hail size reads 0 below 20 mm.",
   data=[(RADAR_HAIL,"Hail probability"),(RADAR_HAIL_SIZE,"Largest hail"),(RADAR_RAIN,"Rain rate")],hist=[RADAR_HAIL]),
 dict(key="downpour",link=ALTDORF_LINK,group="Weather now",name="Downpour",icon="mdi:weather-pouring",color="indigo",
   tmpl="{{ "+f(RADAR_LAST_HOUR)+" >= 10 }}",
   secondary="{{ "+f(RADAR_LAST_HOUR)+"|round(1) }} mm at home in the last hour (radar) · check the gutters and the cellar",
   rule="On when MeteoSwiss's radar, adjusted to the rain gauges (CombiPrecip), puts 10 mm or more of rain over the home in the last hour.",
   data=[(RADAR_LAST_HOUR,"Rain last hour (radar)"),(RADAR_RAIN,"Rain rate now (radar)"),("sensor.altdorf_10_minute_rain","Rain 10 min (station)")],hist=[RADAR_LAST_HOUR]),
 dict(key="storm_on_the_summits",link=WINDGALLEN_LINK,tmpl="{{ [states('sensor.slf_imis_sca1_spjp_wind_gust')|float(0), states('sensor.slf_imis_urs1_prsf_wind_gust')|float(0)]|max >= 100 }}",group="Weather now",name="Summit storm",icon="mdi:weather-hurricane",color="red",
   secondary="{{ ["+f('sensor.slf_imis_sca1_spjp_wind_gust')+","+f('sensor.slf_imis_urs1_prsf_wind_gust')+"]|max|round(0) }} km/h gusts measured (Gross Windgällen {{ "+f('sensor.slf_imis_sca1_spjp_wind_gust')+"|round(0) }}, Gross Schijen {{ "+f('sensor.slf_imis_urs1_prsf_wind_gust')+"|round(0) }})",
   rule="On when gusts measured at Gross Windgällen or Gross Schijen reach 100 km/h.",
   data=[("sensor.slf_imis_sca1_spjp_wind_gust","Gusts Gross Windgällen"),("sensor.slf_imis_urs1_prsf_wind_gust","Gusts Gross Schijen")],
   hist=["sensor.slf_imis_sca1_spjp_wind_gust","sensor.slf_imis_urs1_prsf_wind_gust"]),
 dict(key="lightning_nearby",link=ALTDORF_LINK,group="Weather now",name="Lightning nearby",icon="mdi:weather-lightning",color="yellow",
   tmpl="{{ states('"+LIGHTNING+"_counter')|int(0) > 0 and states('"+LIGHTNING+"_distance')|float(999) <= 20 and now() - states."+LIGHTNING+"_counter.last_changed < timedelta(minutes=30) }}",
   secondary="Last strike {{ states('"+LIGHTNING+"_distance')|float(0)|round(0)|int }} km "+COMPASS+" of Altdorf, {{ ((now() - states."+LIGHTNING+"_counter.last_changed).total_seconds() // 60)|int }} min ago · {{ states('"+LIGHTNING+"_counter') }} strikes within 100 km",
   rule="On when Blitzortung has seen a strike within 20 km of Altdorf in the last 30 minutes.",
   data=[(LIGHTNING+"_distance","Last strike distance"),(LIGHTNING+"_azimuth","Direction"),(LIGHTNING+"_counter","Strikes (100 km, 2 h)")],
   hist=[LIGHTNING+"_counter"]),
 dict(key="raining_now",link=ALTDORF_LINK,group="Weather now",name="Raining now",icon="mdi:weather-rainy",color="blue",
   tmpl="{{ "+RAINING+" }}",
   secondary="{{ "+f(RADAR_RAIN)+"|round(1) }} mm/h at home on the radar{{ "+RADAR_TIME+" }}",
   rule="On while MeteoSwiss's radar shows at least 0.3 mm/h of rain over the home's square kilometre. It sees rain start within a minute or two; the Altdorf station's 10-minute total comes 10 minutes later.",
   data=[(RADAR_RAIN,"Rain rate (radar)"),("sensor.altdorf_10_minute_rain","Rain 10 min (station)")],hist=[RADAR_RAIN]),
 dict(key="ground_frost",link=ALTDORF_LINK,group="Weather now",name="Ground frost",icon="mdi:snowflake-alert",color="cyan",
   tmpl="{{ states('"+GROUND+"') not in ['unknown','unavailable'] and "+f(GROUND,9)+" <= 0 }}",
   secondary="{{ "+f(GROUND)+"|round(1) }} °C on the ground, {{ "+f("sensor.altdorf_temperature")+"|round(1) }} °C in the air in Altdorf{{ ' · frost before the air shows it' if "+f("sensor.altdorf_temperature")+" > 0 }}",
   rule="On when the Altdorf station measures 0 °C or less 5 cm above the grass: icy paths and windscreens, and plants to cover. On clear nights it freezes there hours before the 2 m temperature drops below zero.",
   data=[(GROUND,"Ground (5 cm)"),("sensor.altdorf_temperature","Air (2 m)")],hist=[GROUND,"sensor.altdorf_temperature"]),
 dict(key="snow_in_altdorf",link=ALTDORF_LINK,group="Weather now",name="Snow in Altdorf",icon="mdi:snowflake",color="light-blue",
   tmpl="{{ "+f(SNOW_DEPTH)+" > 0 }}",
   content="{{ "+f(SNOW_DEPTH)+"|round(0)|int }}",
   secondary="{{ "+f(SNOW_DEPTH)+"|round(0)|int }} cm of snow on the ground in Altdorf",
   rule="On while the Altdorf station measures snow on the ground; the row shows the depth in cm.",
   data=[(SNOW_DEPTH,"Snow depth"),("sensor.andermatt_snow_depth","Andermatt")],hist=[SNOW_DEPTH]),
 dict(key="weather_warning",link=ALTDORF_LINK,group="Weather now",name="Weather warning",icon="mdi:alert-octagram",color="amber",color_from=WARN_HOME,
   tmpl="{{ states('"+WARN_HOME+"') in ['yellow','orange','red'] }}",
   secondary=warn_lines([WARN_HOME]),
   rule="On while MeteoSwiss has, or expects within 24 hours, a warning for Altdorf's region (Flüelen-Unterschächen). The icon takes the warning's colour: yellow, orange or red.",
   data=[("sensor.altdorf_ur_weather_warning","Altdorf now"),(WARN_HOME,"Altdorf next 24 h")],hist=["sensor.altdorf_ur_weather_warning"]),
 dict(key="avalanche_danger_high",link=ANDERMATT_LINK,tmpl="{{ [states('sensor.slf_avalanche_danger_level_altdorf_9r5z')|int(0), states('sensor.slf_avalanche_danger_level_andermatt_9pb7')|int(0)]|max >= 3 }}",group="Mountains",name="Avalanche danger",icon="mdi:alert",color="deep-orange",
   secondary="Level {{ ["+f('sensor.slf_avalanche_danger_level_altdorf_9r5z')+","+f('sensor.slf_avalanche_danger_level_andermatt_9pb7')+"]|max|int }} · Schächental {{ states('sensor.slf_avalanche_danger_level_altdorf_9r5z') }}, Nördliche Urseren {{ states('sensor.slf_avalanche_danger_level_andermatt_9pb7') }}",
   rule="On when the SLF danger level for Altdorf or Andermatt is 3 (considerable) or higher.",
   data=[("sensor.slf_avalanche_danger_level_altdorf_9r5z","Altdorf (Schächental)"),("sensor.slf_avalanche_danger_level_andermatt_9pb7","Andermatt (Nördliche Urseren)")],
   hist=["sensor.slf_avalanche_danger_level_altdorf_9r5z","sensor.slf_avalanche_danger_level_andermatt_9pb7"]),
 dict(key="remote_access_down",group="Home",name="Remote access down",icon="mdi:cloud-off-outline",color="orange",
   tmpl="{{ is_state('binary_sensor.remote_ui','off') }}",
   secondary="Nabu Casa remote UI is offline · ha.janvt.dev won't load away from home",
   rule="On when the Nabu Casa remote UI is disconnected.",
   data=[("binary_sensor.remote_ui","Remote UI")],hist=["binary_sensor.remote_ui"]),
 dict(key="backup_overdue",group="Maintenance",name="Backup overdue",icon="mdi:backup-restore",color="orange",
   tmpl="{{ states('sensor.backup_last_successful_automatic_backup') not in ['unknown','unavailable'] and now() - as_datetime(states('sensor.backup_last_successful_automatic_backup')) > timedelta(days=2) }}",
   secondary="Last good backup {{ as_datetime(states('sensor.backup_last_successful_automatic_backup')) | relative_time }} ago · next {{ (states('sensor.backup_next_scheduled_automatic_backup')|as_datetime|as_local).strftime('%a %H:%M') if states('sensor.backup_next_scheduled_automatic_backup') not in ['unknown','unavailable'] }}",
   rule="On when the last successful automatic backup is more than 2 days old.",
   data=[("sensor.backup_last_successful_automatic_backup","Last successful"),("sensor.backup_last_attempted_automatic_backup","Last attempted"),
         ("sensor.backup_next_scheduled_automatic_backup","Next scheduled"),("sensor.backup_backup_manager_state","Backup manager")],hist=[]),
 dict(key="air_stuffy",link=MOBILE_LINK.format("kitchen"),group="Home",name="Air is stuffy",icon="mdi:molecule-co2",color="orange",
   tmpl="{{ "+f(CO2_MEAN,0)+" >= "+str(CO2_STUFFY)+" or "+f("sensor.ultimatesensor_voc_index",0)+" > 250 }}",
   secondary="CO₂ {{ states('"+CO2_MEAN+"')|round(0) }} ppm (10 min mean) · VOC index {{ states('sensor.ultimatesensor_voc_index')|round(0) }} · open a window",
   rule="On when the 10-minute mean of CO₂ is "+str(CO2_STUFFY)+" ppm or more (where the kitchen strip turns orange) or the VOC index above 250.",
   data=[(CO2_MEAN,"CO₂, 10 min mean"),("sensor.ultimatesensor_scd41_co2","CO₂ now"),("sensor.ultimatesensor_voc_index","VOC index"),("sensor.ultimatesensor_nox_index","NOx index"),("sensor.ultimatesensor_pm_2_5mm_weight_concentration","PM2.5")],
   hist=[CO2_MEAN,"sensor.ultimatesensor_scd41_co2"]),
 # --- forecast
 dict(key="trail_closed",link=TRAILS_LINK,group="Rivers",name="Trail closed nearby",icon="mdi:sign-direction-remove",color="orange",
   tmpl="{{ states('"+TRAILS+"')|int(0) > 0 }}",
   content="{{ states('"+TRAILS+"')|int(0) }}",
   secondary=TRAILS_LIST,
   summary="{{ states('"+TRAILS+"')|int(0) }} in force, {{ (state_attr('"+TRAILS+"','upcoming') or [])|count }} announced, {{ (state_attr('"+TRAILS+"','muted') or [])|count }} muted, within {{ state_attr('"+TRAILS+"','radius_km') }} km.",
   rule="On while a hiking trail within the Swiss Trail Closures radius of home is closed (FEDRO, as SchweizMobil shows it), the ones you muted on the Trails view left out. Hold a closure there to mute a trail you never take.",
   data=[(TRAILS,"Closures in force")],hist=[TRAILS]),
 dict(key="reuss_high",link=RIVERS_LINK,group="Rivers",name="Reuss too high for the dog walk",icon="mdi:dog-side",color="blue",
   tmpl="{{ states('"+REUSS+"_discharge') not in ['unknown','unavailable'] and states('"+REUSS+"_discharge')|float(0) >= states('"+REUSS_LIMIT+"')|float(9999) }}",
   secondary="{{ states('"+REUSS+"_discharge')|float(0)|round(0)|int }} m³/s at Seedorf (your limit {{ states('"+REUSS_LIMIT+"')|int }}) · 24 h max {{ state_attr('"+REUSS+"_discharge','max_24h')|float(0)|round(0)|int }} · level {{ states('"+REUSS+"_level') }} m",
   summary="{% set q = states('"+REUSS+"_discharge') %}{{ ('Now ' ~ (q|float(0)|round(0)|int) ~ ' m³/s, your limit ' ~ states('"+REUSS_LIMIT+"')|int ~ ' m³/s. FOEN flood danger level 2 starts at 280 m³/s; the yearly mean is 43.') if q not in ['unknown','unavailable'] else 'No reading from the Seedorf station yet.' }}",
   rule="On when the Reuss at Seedorf carries at least your dog walk limit (change it below; it starts at 150 m³/s).",
   data=[(REUSS+"_discharge","Discharge"),(REUSS_LIMIT,"Your limit"),(REUSS+"_level","Water level"),(REUSS+"_temperature","Water temperature")],
   hist=[REUSS+"_discharge"]),
 dict(key="reuss_rising",link=RIVERS_LINK,group="Rivers",name="Reuss rising fast",icon="mdi:trending-up",color="blue",
   tmpl="{% set q = states('"+REUSS+"_discharge')|float(0) %}{% set m = state_attr('"+REUSS+"_discharge','mean_24h')|float(0) %}{{ m > 0 and q >= 1.5 * m and q - m >= 15 }}",
   secondary="{{ states('"+REUSS+"_discharge')|float(0)|round(0)|int }} m³/s at Seedorf, {{ ((states('"+REUSS+"_discharge')|float(0) / (state_attr('"+REUSS+"_discharge','mean_24h')|float(1))) * 100 - 100)|round(0)|int }} % above its 24 h mean · your limit {{ states('"+REUSS_LIMIT+"')|int }}",
   rule="On when the Reuss at Seedorf runs at least 1.5 times its 24-hour mean and at least 15 m³/s above it: the early sign before your dog walk limit.",
   data=[(REUSS+"_discharge","Seedorf now"),(REUSS_LIMIT,"Your limit")],hist=[REUSS+"_discharge"]),
 dict(key="schachen_spate",link=RIVERS_LINK,group="Rivers",name="Schächen in spate",icon="mdi:waves-arrow-up",color="blue",
   tmpl="{% set q = states('"+SCHACHEN+"_discharge')|float(0) %}{% set m = state_attr('"+SCHACHEN+"_discharge','mean_24h')|float(0) %}{{ q >= 20 or (m > 0 and q >= 4 * m and q >= 5) }}",
   secondary="{{ states('"+SCHACHEN+"_discharge')|float(0)|round(1) }} m³/s at Bürglen (24 h mean {{ state_attr('"+SCHACHEN+"_discharge','mean_24h')|float(0)|round(1) }}, June mean 10)",
   rule="On when the Schächen at Bürglen carries 20 m³/s or more, or four times its 24-hour mean (at least 5 m³/s). FOEN publishes no danger levels for it; it averages 4.4 m³/s, 10 in June. A jump here usually comes before the Reuss.",
   data=[(SCHACHEN+"_discharge","Discharge"),(SCHACHEN+"_level","Level")],hist=[SCHACHEN+"_discharge"]),
 dict(key="lake_high",link=RIVERS_LINK,group="Rivers",name="Lake Lucerne high",icon="mdi:waves",color="blue",
   tmpl="{{ states('"+BRUNNEN+"')|float(0) >= 434.0 }}",
   secondary="{{ states('"+BRUNNEN+"') }} m at Brunnen, {{ ((states('"+BRUNNEN+"')|float(0) - 433.57) * 100)|round(0)|int }} cm above its long-term mean",
   rule="On when Lake Lucerne at Brunnen reaches 434.0 m, about 40 cm above its long-term mean of 433.57 m. FOEN publishes no danger levels for this station, so the threshold is a judgement call.",
   data=[(BRUNNEN,"Level at Brunnen")],hist=[BRUNNEN]),
 dict(key="gotthard_tunnel_closed",group="Travel",name="Gotthard tunnel closed",icon="mdi:boom-gate",color="red",
   tmpl="{{ is_state('"+GOTTHARD_TUNNEL+"','off') }}",
   secondary=closed_line(GOTTHARD_TUNNEL),
   rule="On while the Gotthard road tunnel is closed in either direction, from FEDRO's traffic messages: a night closure, a special transport, a broken-down car. A lane or a ramp closed doesn't count.",
   data=[(GOTTHARD_TUNNEL,"Tunnel"),("sensor.gotthard_next_tunnel_closure","Next closure")],hist=[GOTTHARD_TUNNEL],link=GOTTHARD_LINK),
 dict(key="axenstrasse_closed",group="Travel",name="Axenstrasse (A4) closed",icon="mdi:boom-gate",color="orange",
   tmpl="{{ is_state('"+AXENSTRASSE+"','off') }}",
   secondary=closed_line(AXENSTRASSE),
   rule="On while the Axenstrasse (A4, between Brunnen and Flüelen) is closed, from FEDRO's traffic messages: rockfall, works, a night closure. A lane or a ramp closed doesn't count. The integration keeps it open while vehicles are counted at Sisikon, and drops a message with no end at midnight.",
   data=[(AXENSTRASSE,"Axenstrasse (A4)"),(AXEN_TRAFFIC,"Traffic counted at Sisikon"),("sensor.national_roads_next_axenstrasse_closure","Next closure")],hist=[AXENSTRASSE,AXEN_TRAFFIC],link=ROADS_LINK),
 dict(key="gotthard_queue_forming",group="Travel",name="Gotthard queue forming",icon="mdi:car-clock",color="amber",
   tmpl="{{ is_state('"+QUEUE_FORMING["south"]+"','on') or is_state('"+QUEUE_FORMING["north"]+"','on') }}",
   content="{{ '↓' if is_state('"+QUEUE_FORMING["south"]+"','on') }}{{ '↑' if is_state('"+QUEUE_FORMING["north"]+"','on') }}",
   secondary=APPROACH_SPEEDS,summary=APPROACH_SPEEDS,
   rule="On when the traffic counted before a Gotthard portal slows below 40 km/h (Wassen or Göschenen southbound, Quinto northbound), often before FEDRO reports a queue. Averaged over 10 minutes. Needs the integration's traffic counters.",
   data=[(QUEUE_FORMING["south"],"Southbound, before Göschenen"),(QUEUE_FORMING["north"],"Northbound, before Airolo"),
         (speed("a2_wassen","south"),"Wassen southbound"),(speed("a2_goschenen","south"),"Göschenen southbound"),(speed("a2_quinto","north"),"Quinto northbound")],
   hist=list(QUEUE_FORMING.values()),link=TRAFFIC_LINK),
 dict(key="gotthard_jam",group="Travel",name="Gotthard jam",icon="mdi:car-multiple",color="deep-orange",
   tmpl="{{ "+GOTTHARD_WORST+" >= "+f(GOTTHARD_JAM_LIMIT,30)+" }}",
   content="{{ ("+GOTTHARD_WORST+")|int }}′",
   secondary=GOTTHARD_QUEUES,summary=GOTTHARD_QUEUES,
   rule="On when the queue before either portal of the Gotthard road tunnel costs at least the time set here, as FEDRO reports it. The row shows the longer of the two.",
   data=[(GOTTHARD_DELAY["north"],"Delay southbound (Göschenen)"),(GOTTHARD_QUEUE["north"],"Queue southbound"),
         (GOTTHARD_DELAY["south"],"Delay northbound (Airolo)"),(GOTTHARD_QUEUE["south"],"Queue northbound"),(GOTTHARD_JAM_LIMIT,"Limit")],
   hist=list(GOTTHARD_DELAY.values()),link=GOTTHARD_LINK),
 dict(key="train_delayed",group="Travel",name="Train delayed",icon="mdi:train-variant",color="deep-orange",
   tmpl="{{ is_state('"+WORKDAY_UR+"','on') and states('"+TRAIN+"_delay')|int(0) >= 5 }}",
   secondary=NEXT_TRAINS,
   summary="Next trains to Zürich: "+NEXT_TRAINS,
   rule="On on Uri workdays when the next train from Altdorf to Zürich is running at least 5 minutes late.",
   data=[(WORKDAY_UR,"Workday in Uri"),(TRAIN+"_departure","Next departure"),(TRAIN+"_delay","Delay"),(TRAIN+"_line","Line"),(TRAIN+"_platform","Platform"),
         (TRAIN+"_departure_1","Then"),(TRAIN+"_departure_2","And then"),(TRAIN+"_trip_duration","Trip time"),(TRAIN+"_transfers","Changes")],
   hist=[TRAIN+"_delay"]),
 dict(key="event_soon",group="Calendar",name="Event soon",icon="mdi:calendar-clock",color="indigo",
   tmpl=SOON+"{{ ev | count > 0 }}",
   secondary=SOON+"{% for e in ev %}{{ e.m }} at {{ e.t[11:16] }} ({{ e.c }}){{ ' · ' if not loop.last }}{% endfor %}",
   rule="On when an event in the iCloud Home or copebit calendar starts within the next hour (all-day events excluded).",
   data=[("calendar.home","Home (iCloud)"),("calendar.jan_vanthoor_copebit_ch","copebit")],hist=[]),
 dict(key="rain_next_hour",link=ALTDORF_LINK,group="Forecast",name="Rain next hour",icon="mdi:umbrella",color="blue",
   tmpl="{{ "+f("sensor.altdorf_ur_chance_of_rain_next_hour",0)+" >= 60 and "+f("sensor.altdorf_ur_precipitation_next_hour",0)+" >= 0.3 }}",
   secondary="{{ states('sensor.altdorf_ur_chance_of_rain_next_hour')|round(0) }} % chance, {{ states('sensor.altdorf_ur_precipitation_next_hour') }} mm in Altdorf",
   rule="On when Altdorf's forecast gives at least a 60 % chance of rain and 0.3 mm or more in the next hour.",
   data=[("sensor.altdorf_ur_chance_of_rain_next_hour","Chance of rain"),("sensor.altdorf_ur_precipitation_next_hour","Precipitation"),("sensor.altdorf_10_minute_rain","Rain now (Altdorf)")],hist=[]),
 dict(key="frost_tonight",link=ALTDORF_LINK,group="Forecast",name="Frost tonight",icon="mdi:snowflake-thermometer",color="cyan",
   tmpl="{{ states('sensor.altdorf_ur_lowest_temperature_tonight') not in ['unknown','unavailable'] and "+f("sensor.altdorf_ur_lowest_temperature_tonight",9)+" <= 0 }}",
   secondary="Down to {{ states('sensor.altdorf_ur_lowest_temperature_tonight') }} °C in Altdorf tonight",
   rule="On when Altdorf's lowest forecast temperature between 18:00 and 08:00 is 0 °C or below.",
   data=[("sensor.altdorf_ur_lowest_temperature_tonight","Lowest tonight"),("sensor.ruuvi_outside_temperature","Outside now")],hist=[]),
 dict(key="bluebird_tomorrow",link=ANDERMATT_LINK,group="Forecast",name="Bluebird tomorrow",icon="mdi:bird",color="light-blue",
   tmpl="{{ "+f("sensor.gross_windgallen_snow_tonight",0)+" >= 20 and "+f("sensor.andermatt_sunshine_tomorrow_9_15",0)+" >= 4.5 and "+f("sensor.gross_windgallen_strongest_gust_tomorrow_9_15",99)+" < 40 }}",
   secondary="About {{ states('sensor.gross_windgallen_snow_tonight')|float(0)|round(0)|int }} cm of fresh snow tonight, {{ states('sensor.andermatt_sunshine_tomorrow_9_15') }} h of sun 9–15, gusts to {{ states('sensor.gross_windgallen_strongest_gust_tomorrow_9_15')|round(0) }} km/h",
   rule="On when at least 20 mm of snow (as water) falls tonight on Gross Windgällen, roughly 20 cm of fresh powder, Andermatt gets at least 4.5 h of sun between 09:00 and 15:00 tomorrow, and gusts on Gross Windgällen stay under 40 km/h. After midnight, 'tomorrow' means the following day.",
   data=[("sensor.gross_windgallen_snow_tonight","Snow tonight (Gross Windgällen)"),("sensor.andermatt_sunshine_tomorrow_9_15","Sun tomorrow 9–15 (Andermatt)"),
         ("sensor.gross_windgallen_strongest_gust_tomorrow_9_15","Gusts tomorrow 9–15 (Gross Windgällen)"),("sensor.oberalppass_snow_tonight","Snow tonight (Oberalppass)")],hist=[]),
# Two days out, looser than Bluebird: the snow of today, tomorrow and that night
# together, and the sun of the sunniest of three places, as the valley often
# stays grey while the peaks get some.
dict(key="ptarmigan",link=ANDERMATT_LINK,group="Forecast",name="Ptarmigan",icon="mdi:turkey",color="grey",
   content="{{ (now() + timedelta(days=2)).strftime('%a') }}",
   tmpl="{{ "+f("sensor.gross_windgallen_snow_until_the_day_after_tomorrow",0)+" >= 15 and ["+f("sensor.andermatt_sunshine_day_after_tomorrow_9_15",0)+","+f("sensor.oberalppass_sunshine_day_after_tomorrow_9_15",0)+","+f("sensor.gross_windgallen_sunshine_day_after_tomorrow_9_15",0)+"]|max >= 2 and "+f("sensor.gross_windgallen_strongest_gust_day_after_tomorrow_9_15",99)+" < 40 }}",
   secondary="{{ (now() + timedelta(days=2)).strftime('%A') }} could be a bluebird: about {{ states('sensor.gross_windgallen_snow_until_the_day_after_tomorrow')|float(0)|round(0)|int }} cm of fresh snow, up to {{ ["+f("sensor.andermatt_sunshine_day_after_tomorrow_9_15",0)+","+f("sensor.oberalppass_sunshine_day_after_tomorrow_9_15",0)+","+f("sensor.gross_windgallen_sunshine_day_after_tomorrow_9_15",0)+"]|max }} h of sun 9–15, gusts to {{ states('sensor.gross_windgallen_strongest_gust_day_after_tomorrow_9_15')|round(0) }} km/h",
   rule="Looks two days ahead, looser than Bluebird. On when at least 15 mm of snow (as water) falls on Gross Windgällen from today's midnight to 08:00 the day after tomorrow, roughly 15 cm of fresh powder; the sunniest of Andermatt, Oberalppass and Gross Windgällen gets at least 2 h of sun between 09:00 and 15:00 that day; and gusts on Gross Windgällen stay under 40 km/h then.",
   data=[("sensor.gross_windgallen_snow_until_the_day_after_tomorrow","Snow until then (Gross Windgällen)"),("sensor.andermatt_sunshine_day_after_tomorrow_9_15","Sun 9–15 (Andermatt)"),
         ("sensor.oberalppass_sunshine_day_after_tomorrow_9_15","Sun 9–15 (Oberalppass)"),("sensor.gross_windgallen_sunshine_day_after_tomorrow_9_15","Sun 9–15 (Gross Windgällen)"),
         ("sensor.gross_windgallen_strongest_gust_day_after_tomorrow_9_15","Gusts 9–15 (Gross Windgällen)")],hist=[]),
 dict(key="snow_coming",link=ANDERMATT_LINK,group="Forecast",name="Snow coming",icon="mdi:weather-snowy-heavy",color="blue",
   tmpl="{{ ["+f("sensor.andermatt_snow_next_24_hours")+","+f("sensor.altdorf_ur_snow_next_24_hours")+"]|max >= 5 }}",
   secondary="Next 24 h: Andermatt {{ states('sensor.andermatt_snow_next_24_hours') }} mm, Altdorf {{ states('sensor.altdorf_ur_snow_next_24_hours') }} mm · 48 h: Andermatt {{ states('sensor.andermatt_snow_next_48_hours') }} mm",
   rule="On when at least 5 mm of snow (water equivalent, very roughly 5 cm) is forecast within 24 hours in Andermatt or Altdorf.",
   data=[("sensor.andermatt_snow_next_24_hours","Andermatt 24 h"),("sensor.andermatt_snow_next_48_hours","Andermatt 48 h"),
         ("sensor.altdorf_ur_snow_next_24_hours","Altdorf 24 h"),("sensor.altdorf_ur_snow_next_48_hours","Altdorf 48 h")],hist=[]),
 # --- mountains / weather now (existing)
 dict(key="mountain_warning",link=ANDERMATT_LINK,group="Mountains",name="Mountain warning",icon="mdi:alert-octagram-outline",color="amber",color_from=WARN_MOUNTAINS,
   tmpl="{{ "+str(WARN_MOUNTAINS)+" | map('states') | select('in',['yellow','orange','red']) | list | count > 0 }}",
   secondary=warn_lines(WARN_MOUNTAINS),
   rule="On while MeteoSwiss has, or expects within 24 hours, a warning for Andermatt (Urserntal) or Oberalppass (Nördliches Tavetsch).",
   data=[("sensor.andermatt_weather_warning","Andermatt now"),(WARN_MOUNTAINS[0],"Andermatt next 24 h"),
         ("sensor.oberalppass_weather_warning","Oberalppass now"),(WARN_MOUNTAINS[1],"Oberalppass next 24 h")],hist=[]),
 dict(key="snow_line_low",link=ANDERMATT_LINK,group="Mountains",name="Snow line coming down",icon="mdi:snowflake-melt",color="cyan",
   tmpl=SNOWLINE+"{{ ns.low <= 1500 }}",
   secondary=SNOWLINE+"Snow down to {{ ns.low }} m according to MeteoSwiss's warnings (Andermatt lies at 1440 m)",
   rule="On when a MeteoSwiss warning for Altdorf, Andermatt or Oberalppass puts the snowfall limit at 1500 m or lower.",
   data=[(WARN_HOME,"Altdorf warnings"),(WARN_MOUNTAINS[0],"Andermatt warnings"),(WARN_MOUNTAINS[1],"Oberalppass warnings")],hist=[]),
 dict(key="snow_line_andermatt",link=ANDERMATT_LINK,group="Mountains",name="Snow line at Andermatt",icon="mdi:snowflake-melt",color="cyan",
   tmpl="{{ states('"+ANDERMATT_LOW_FREEZING+"') not in ['unknown','unavailable'] and "+f(ANDERMATT_LOW_FREEZING,9999)+" <= 1600 }}",
   secondary="Freezing level down to {{ "+f(ANDERMATT_LOW_FREEZING)+"|round(-1)|int }} m{{ ' ' ~ (state_attr('"+ANDERMATT_LOW_FREEZING+"','at')|as_datetime|as_local).strftime('%a %H:%M') if state_attr('"+ANDERMATT_LOW_FREEZING+"','at') }} (Andermatt lies at 1440 m)",
   rule="On when MeteoSwiss's forecast brings the freezing level at Andermatt down to 1600 m or lower within the next 48 hours. 'Snow line coming down' reads the warnings instead; this one reads the forecast.",
   data=[(ANDERMATT_LOW_FREEZING,"Lowest in 48 h"),("sensor.andermatt_freezing_level","Now")],hist=["sensor.andermatt_freezing_level"]),
 dict(key="fresh_snow_measured",link=ANDERMATT_LINK,tmpl="{{ [states('sensor.slf_imis_gos3_zwja_new_snow_1d')|float(0), states('sensor.slf_imis_tuj2_mr82_new_snow_1d')|float(0)]|max >= 5 }}",group="Mountains",name="Fresh snow",icon="mdi:snowflake",color="blue",
   secondary="+{{ ["+f('sensor.slf_imis_gos3_zwja_new_snow_1d')+","+f('sensor.slf_imis_tuj2_mr82_new_snow_1d')+"]|max|round(0) }} cm in 24 h · Gütsch {{ "+f('sensor.slf_imis_gos3_zwja_snow_height')+"|round(0) }} cm, Culmatsch {{ "+f('sensor.slf_imis_tuj2_mr82_snow_height')+"|round(0) }} cm total",
   rule="On when Gütsch or Culmatsch measure at least 5 cm of new snow in 24 hours.",
   data=[("sensor.slf_imis_gos3_zwja_new_snow_1d","New snow Gütsch"),("sensor.slf_imis_tuj2_mr82_new_snow_1d","New snow Culmatsch"),
         ("sensor.slf_imis_gos3_zwja_snow_height","Snow depth Gütsch"),("sensor.slf_imis_tuj2_mr82_snow_height","Snow depth Culmatsch")],
   hist=["sensor.slf_imis_gos3_zwja_snow_height","sensor.slf_imis_tuj2_mr82_snow_height"]),
 dict(key="fohn_altdorf",link=ALTDORF_LINK,tmpl="{% set d = states('sensor.altdorf_wind_direction')|float(-1) %}\n{% set g = states('sensor.altdorf_wind_speed_max')|float(0) %}\n{% set w = states('sensor.altdorf_wind_speed')|float(0) %}\n{% set h = states('sensor.altdorf_humidity')|float(100) %}\n{% set dt = states('sensor.altdorf_temperature')|float(0) - states('sensor.zurich_fluntern_temperature')|float(99) %}\n{% set rule = 110 <= d <= 220 and (w >= 15 or g >= 35) and h < 50 and dt >= 5 %}{% set i = states('sensor.altdorf_fohn') %}{{ i == 'foehn' or (i in ['mixed','unknown','unavailable'] and rule) }}",group="Weather now",name="Föhn in Altdorf",icon="mdi:weather-windy",color="amber",
   secondary="Wind {{ "+f('sensor.altdorf_wind_speed')+"|round(0) }} km/h, gusts {{ "+f('sensor.altdorf_wind_speed_max')+"|round(0) }} km/h from {{ "+f('sensor.altdorf_wind_direction')+"|round(0) }}°, {{ "+f('sensor.altdorf_humidity')+"|round(0) }} % humidity, {{ ("+f('sensor.altdorf_temperature')+" - "+f('sensor.zurich_fluntern_temperature')+")|round(1) }} °C warmer than Zürich",
   rule="On when MeteoSwiss's Föhn index for Altdorf says föhn. When it says 'mixed', or isn't available, Altdorf also needs wind from 110–220°, 15 km/h of wind or 35 km/h gusts, humidity under 50 %, and to be 5 °C warmer than Zürich.",
   data=[("sensor.altdorf_fohn","MeteoSwiss Föhn index"),("sensor.altdorf_wind_speed","Wind"),("sensor.altdorf_wind_speed_max","Gusts"),("sensor.altdorf_wind_direction","Direction"),("sensor.altdorf_humidity","Humidity"),
         ("sensor.altdorf_temperature","Altdorf"),("sensor.zurich_fluntern_temperature","Zürich")],
   hist=["sensor.altdorf_temperature","sensor.zurich_fluntern_temperature"]),
 dict(key="fohn_coming",link=ALTDORF_LINK,group="Weather now",name="Föhn coming",icon="mdi:weather-windy-variant",color="amber",
   tmpl="{{ states('"+FOHN_OUTLOOK+"') in ['south','strong_south'] and states('sensor.altdorf_fohn') != 'foehn' }}",
   secondary="{{ 'Strong south föhn' if is_state('"+FOHN_OUTLOOK+"','strong_south') else 'South föhn' }} likely: {{ states('"+FOHN_DIFF+"') }} hPa more pressure in Lugano than Kloten",
   rule="On when the pressure in Lugano is at least 4 hPa above Kloten's (8 for strong), which drives south föhn, while Altdorf has no föhn yet. It often comes hours before the wind.",
   data=[(FOHN_DIFF,"Lugano − Kloten"),(FOHN_OUTLOOK,"Outlook"),("sensor.altdorf_fohn","Föhn index now")],hist=[FOHN_DIFF]),
# From the Andermatt Live integration (andermatt-live/).
dict(key="gemsstock_open",link=SKI_LINK,tmpl="{{ is_state('binary_sensor.gemsstock_open','on') }}",group="Mountains",name="Gemsstock open",icon="mdi:gondola",color="green",
   secondary="{{ states('sensor.gemsstock_lifts_open') }} of {{ state_attr('sensor.gemsstock_lifts_open','total') }} lifts, {{ states('sensor.gemsstock_slopes_open_length')|float(0)|round(1) }} km of slopes · Gütsch: {{ states('sensor.andermatt_oberalppass_lifts_open') }} lifts",
   rule="On while at least one Gemsstock lift runs, according to the resort's Live Dashboard.",
   data=[("binary_sensor.gemsstock_open","Gemsstock"),("sensor.gemsstock_lifts_open","Lifts open"),("sensor.gemsstock_slopes_open_length","Slopes open"),
         ("sensor.andermatt_oberalppass_lifts_open","Andermatt-Oberalppass lifts open")],hist=[]),
# The whole resort, from the LiftRadar integration (homeassistant-liftradar).
dict(key="andermatt_open",link=SKI_LINK,tmpl="{{ is_state('"+RESORT_OPEN+"','on') }}",group="Mountains",name="Andermatt open",icon="mdi:ski",color="green",
   secondary="{{ states('"+RESORT+"open_lifts') }} of {{ state_attr('"+RESORT+"open_lifts','total') }} lifts, {{ states('"+RESORT+"open_slope_length')|float(0)|round(1) }} km of slopes"
             "{% if states('"+RESORT+"snow_on_the_mountain')|is_number %} · {{ states('"+RESORT+"snow_on_the_mountain')|float|round|int }} cm of snow on the mountain{% endif %}",
   rule="On while Andermatt+Sedrun+Disentis is open, according to LiftRadar. It reads the resort about three times a day, the last at 13:40, so this stays on overnight in the season.",
   data=[(RESORT_OPEN,"Andermatt+Sedrun+Disentis"),(RESORT+"open_lifts","Lifts open"),(RESORT+"open_slope_length","Slopes open"),
         (RESORT+"snow_on_the_mountain","Snow on the mountain"),(RESORT+"snow_in_the_valley","Snow in the valley"),(RESORT+"last_checked","Last read")],hist=[]),
 dict(key="snow_down_to_the_pass",link=OBERALPPASS_LINK,tmpl="{% set f = states('sensor.oberalppass_freezing_level')|float(9999) %}{{ f < 2000 }}",group="Mountains",name="Snow to the pass",icon="mdi:snowflake-melt",color="light-blue",
   secondary="Freezing level {{ "+f('sensor.oberalppass_freezing_level')+"|round(0) }} m (Oberalppass 2044 m)",
   rule="On when the forecast freezing level at Oberalppass drops below 2000 m.",
   data=[("sensor.oberalppass_freezing_level","Oberalppass"),("sensor.bristen_freezing_level","Bristen")],hist=["sensor.oberalppass_freezing_level"]),
 dict(key="sun_above_the_fog",link=ALTDORF_LINK,tmpl="{% set al_h = states('sensor.altdorf_humidity')|float(0) %}\n{% set al_sun = states('sensor.altdorf_10_minute_sun')|float(10) %}\n{% set an_sun = states('sensor.andermatt_10_minute_sun')|float(0) %}\n{{ is_state('sun.sun','above_horizon') and al_h >= 90 and al_sun == 0 and an_sun >= 5 }}",group="Weather now",name="Sun above the fog",icon="mdi:weather-sunny",color="yellow",
   secondary="Altdorf {{ "+f('sensor.altdorf_humidity')+"|round(0) }} % and grey, Andermatt {{ "+f('sensor.andermatt_10_minute_sun')+"|round(0) }} of 10 min sunny",
   rule="On in daytime when Altdorf is at 90 % humidity or more with no sun, while Andermatt gets at least 5 of every 10 minutes of sun.",
   data=[("sensor.altdorf_humidity","Altdorf humidity"),("sensor.altdorf_10_minute_sun","Altdorf sun (10 min)"),("sensor.andermatt_10_minute_sun","Andermatt sun (10 min)")],hist=[]),
 # --- comfort
 dict(key="close_east_shades",link=MOBILE_LINK.format("blinds"),group="Home",name="Close the east shades",icon="mdi:blinds-horizontal",color="amber",
   tmpl="{{ is_state('cover.east_facing_shades','open') and is_state('sun.sun','above_horizon') and 60 <= state_attr('sun.sun','azimuth')|float(0) <= 160 and "+f("sensor.altdorf_sun_irradiation",0)+" > 500 and "+f("sensor.ruuvi_outside_temperature",0)+" > 18 }}",
   secondary="Sun on the east side ({{ states('sensor.altdorf_sun_irradiation')|round(0) }} W/m², {{ states('sensor.ruuvi_outside_temperature')|round(1) }} °C outside)",
   rule="On in the morning (sun azimuth 60–160°) when the east shades are open, irradiance is above 500 W/m² and it's warmer than 18 °C outside.",
   data=[("cover.east_facing_shades","East shades"),("sensor.altdorf_sun_irradiation","Irradiance (Altdorf)"),("sensor.ruuvi_outside_temperature","Outside")],hist=[]),
 dict(key="cooler_outside",group="Home",name="Cooler outside",icon="mdi:window-open-variant",color="teal",
   tmpl="{{ "+f("sensor.ultimatesensor_scd41_temperature",0)+" > 24 and "+f("sensor.ruuvi_outside_temperature",99)+" < "+f("sensor.ultimatesensor_scd41_temperature",0)+" - 2 and not "+RAINING+" }}",
   secondary="Outside {{ states('sensor.ruuvi_outside_temperature')|round(1) }} °C, kitchen {{ states('sensor.ultimatesensor_scd41_temperature')|round(1) }} °C · open the windows",
   rule="On when the kitchen is above 24 °C, it's at least 2 °C cooler outside, and it isn't raining at home (radar).",
   data=[("sensor.ruuvi_outside_temperature","Outside"),("sensor.ultimatesensor_scd41_temperature","Kitchen"),(RADAR_RAIN,"Rain rate (radar)")],
   hist=["sensor.ruuvi_outside_temperature","sensor.ultimatesensor_scd41_temperature"]),
 dict(key="laundry_day",link=ALTDORF_LINK,group="Home",name="Laundry day",icon="mdi:tshirt-crew",color="yellow",
   tmpl="{{ 6 <= now().hour < 11 and "+f("sensor.altdorf_ur_sunshine_today")+" >= 5 and "+f("sensor.altdorf_ur_precipitation_today",9)+" < 0.5 and not "+RAINING+" }}",
   secondary="{{ "+f("sensor.altdorf_ur_sunshine_today")+"|round(1) }} h of sun and {{ "+f("sensor.altdorf_ur_precipitation_today")+"|round(1) }} mm of rain forecast for Altdorf today · hang it outside",
   rule="On from 06:00 to 11:00 when Altdorf's forecast for the day has at least 5 hours of sun and less than 0.5 mm of rain, and it isn't raining now (radar).",
   data=[("sensor.altdorf_ur_sunshine_today","Sun today"),("sensor.altdorf_ur_precipitation_today","Rain today"),("sensor.altdorf_ur_highest_temperature_today","High today")],hist=[]),
 # --- calendar & modes
 dict(key="pollen_high",link=ALTDORF_LINK,group="Home",name="Pollen high",icon="mdi:flower-pollen",color="lime",
   tmpl=POLLEN_HIGH+"{{ ns.hi | count > 0 }}",
   secondary=POLLEN_HIGH+"Strong in Luzern: {{ ns.hi | join(', ') }} pollen/m³",
   rule="On when a pollen type in Luzern (the station nearest Altdorf) reaches MeteoSwiss's 'strong' class: 70 pollen/m³ for hazel, alder, birch, beech and oak, 50 for grasses, 100 for ash.",
   data=[(POLLEN+"_"+k,k.capitalize()) for k in POLLEN_STRONG],hist=[POLLEN+"_birch",POLLEN+"_grasses"]),
 dict(key="waste_collection",group="Calendar",name="Cardboard pickup",icon="mdi:package-variant-closed",color="brown",
   tmpl="{{ state_attr('"+WASTE+"','message') == 'Karton' and ("+WASTE_DAY+" == "+TOMORROW+" or (is_state('"+WASTE+"','on') and now().hour < 10)) }}",
   secondary="Cardboard {{ 'tomorrow' if "+WASTE_DAY+" == "+TOMORROW+" else 'this morning' }}: put the boxes out",
   rule="On the day before a cardboard (Karton) pickup and on pickup mornings until 10:00. The ZAKU calendar is set to show only Karton (the other types are hidden in the integration's options), and the pill checks for Karton too.",
   data=[(WASTE,"Next cardboard pickup")],hist=[]),
 dict(key="birthday_today",group="Calendar",name="Birthday today",icon="mdi:cake-variant",color="pink",
   tmpl="{{ is_state('calendar.birthdays_2','on') }}",
   secondary="{{ state_attr('calendar.birthdays_2','message') }}",
   rule="On while the Birthdays calendar has an event today.",
   data=[("calendar.birthdays_2","Birthdays")],hist=[]),
 dict(key="holiday_mismatch",group="Calendar",name="Uri and Zürich differ",icon="mdi:calendar-alert",color="purple",
   tmpl="{{ states('"+WORKDAY_UR+"') in ['on','off'] and states('"+WORKDAY_ZH+"') in ['on','off'] and states('"+WORKDAY_UR+"') != states('"+WORKDAY_ZH+"') }}",
   secondary="{{ 'Day off in Uri, but a workday in Zürich' if is_state('"+WORKDAY_UR+"','off') else 'Workday in Uri, but a holiday in Zürich' }}",
   rule="On when today is a workday in one canton and a holiday in the other, e.g. a Catholic holiday in Uri that Zürich doesn't have.",
   data=[(WORKDAY_UR,"Workday in Uri"),(WORKDAY_ZH,"Workday in Zürich")],hist=[]),
 dict(key="holiday_tomorrow",group="Calendar",name="Holiday tomorrow",icon="mdi:party-popper",color="purple",
   tmpl="{{ (state_attr('calendar.holidays_in_switzerland','start_time') or '')[:10] == "+TOMORROW+" }}",
   secondary="{{ state_attr('calendar.holidays_in_switzerland','message') }}",
   rule="On the day before an event in the Swiss holidays calendar (this calendar also lists clock changes).",
   data=[("calendar.holidays_in_switzerland","Swiss holidays")],hist=[]),
 dict(key="on_vacation",group="Calendar",name="On vacation",icon="mdi:palm-tree",color="green",
   tmpl="{{ is_state('calendar.copebit_vacations_vacation_calendar','on') and 'Jan' in (state_attr('calendar.copebit_vacations_vacation_calendar','message') or '') }}",
   secondary="{{ state_attr('calendar.copebit_vacations_vacation_calendar','message') }}",
   rule="On while the copebit vacation calendar has an entry with 'Jan' in its title (it also lists colleagues).",
   data=[("calendar.copebit_vacations_vacation_calendar","copebit vacations")],hist=[]),
 dict(key="guests",group="Calendar",name="Guests",icon="mdi:account-group",color="purple",
   tmpl="{{ is_state('input_boolean.guest_mode','on') }}",secondary="Guest mode is on",
   rule="On while guest mode is on.",data=[("input_boolean.guest_mode","Guest mode")],hist=[]),
 dict(key="house_mode",group="Calendar",name="House mode",icon="mdi:home-switch-outline",color="blue-grey",
   tmpl="{{ states('input_select.house_mode') not in ['home','away','unknown','unavailable'] }}",
   content="{{ states('input_select.house_mode')|capitalize }}",
   secondary="House mode is {{ states('input_select.house_mode') }}, for {{ states.input_select.house_mode.last_changed | as_local | relative_time }}",
   rule="On while the house mode is anything but home or away, e.g. sleep or cleaning.",
   data=[("input_select.house_mode","House mode")],hist=["input_select.house_mode"]),
 dict(key="record_player_open",group="Home",name="Record player open",icon="mdi:album",color="deep-purple",
   tmpl="{{ is_state('binary_sensor.aqara_record_player','on') }}",
   secondary="Open since {{ states.binary_sensor.aqara_record_player.last_changed | as_local | relative_time }}",
   rule="On while the record player's sensor reports it open.",
   data=[("binary_sensor.aqara_record_player","Record player")],hist=[]),
 dict(key="reussdelta_swim",link=RIVERS_LINK,group="Rivers",name="Swim day at the Reussdelta",icon="mdi:swim",color="teal",
   tmpl="{{ states('"+REUSS+"_temperature')|float(0) >= 18 and states('weather.altdorf_ur') in ['sunny','partlycloudy','clear-night'] and is_state('sun.sun','above_horizon') }}",
   secondary="Reuss {{ states('"+REUSS+"_temperature') }} °C at Seedorf, {{ states('sensor.altdorf_temperature') }} °C in Altdorf",
   rule="On in daylight when the Reuss at Seedorf is 18 °C or warmer and Altdorf is sunny.",
   data=[(REUSS+"_temperature","Reuss water"),("sensor.altdorf_temperature","Altdorf air")],hist=[REUSS+"_temperature"]),
 dict(key="glacier_melt",link=RIVERS_LINK,group="Rivers",name="Glacier melt",icon="mdi:snowflake-melt",color="light-blue",
   tmpl="{{ states('"+GLETSCH+"')|float(0) >= 15 }}",
   secondary="Rhône at Gletsch {{ states('"+GLETSCH+"')|float(0)|round(1) }} m³/s (July mean 9, record 56)",
   rule="On when the Rhône at Gletsch, right below the Rhône glacier, carries 15 m³/s or more: a hot spell at altitude.",
   data=[(GLETSCH,"Rhône at Gletsch")],hist=[GLETSCH]),
 dict(key="muddy_paths",link=ALTDORF_LINK,group="Rivers",name="Muddy paths",icon="mdi:shoe-print",color="brown",
   tmpl="{{ states('"+RAIN_24H+"')|float(0) >= 10 }}",
   secondary="{{ states('"+RAIN_24H+"')|float(0)|round(1) }} mm of rain in Altdorf over the last 24 h",
   rule="On when Altdorf has measured 10 mm of rain or more over the last 24 hours (a Statistics helper sums the 10-minute rain).",
   data=[(RAIN_24H,"Rain 24 h"),("sensor.altdorf_10_minute_rain","Rain 10 min")],hist=[RAIN_24H]),
 dict(key="plane_overhead",link=FLIGHTS_LINK,group="Home",name="Plane overhead",icon="mdi:airplane",color="light-blue",
   tmpl=FLIGHTS+"{{ fl | count > 0 }}",
   secondary=FLIGHTS+"{% if fl %}{% set f = fl[0] %}{{ f.callsign or f.aircraft_registration }} · {{ f.aircraft_model }} at {{ (f.altitude|float(0) * 0.3048)|round(-2)|int }} m, {{ f.distance|round(1) }} km away · {{ f.airport_origin_city or '?' }} → {{ f.airport_destination_city or '?' }}{% else %}Nothing overhead{% endif %}",
   rule="On while FlightRadar24 sees an aircraft overhead: at least 45° up in the sky (closer along the ground than it is high), or within 3 km. FlightRadar24 updates every 20 s and looks 10 km out.",
   data=[("sensor.flightradar24_current_in_area","Aircraft in area"),("sensor.flightradar24_entered_area","Entered area")],hist=["sensor.flightradar24_current_in_area"]),
 # --- maintenance
 dict(key="storage_full",group="Proxmox",name="Storage filling up",icon="mdi:harddisk",color="orange",
   tmpl=FULL_STORAGES+"{{ ns.f | count > 0 }}",
   secondary=FULL_STORAGES+"{{ ns.f | join(', ') }}",
   summary=STORAGE_TABLE,
   rule="On when a Proxmox storage is more than 85 % full.",
   data=[("sensor.5_storage_schmatzdata_usage","schmatzdata (NFS)"),("sensor.5_storage_local_lvm_usage","local-lvm"),("sensor.5_storage_local_usage","local")],
   hist=["sensor.5_storage_schmatzdata_usage"]),
 dict(key="router_hot",group="Maintenance",name="Router running hot",icon="mdi:thermometer-high",color="orange",
   tmpl="{{ states('"+ROUTER_TEMP_5MIN+"')|float(states('"+ROUTER_TEMP+"')|float(0)) > (%d if is_state('binary_sensor.pill_router_hot','on') else %d) }}" % (ROUTER_HOT[1], ROUTER_HOT[0]),
   secondary="CPU at {{ states('"+ROUTER_TEMP+"')|round(0) }} °C, 5-minute mean {{ states('"+ROUTER_TEMP_5MIN+"')|float(states('"+ROUTER_TEMP+"')|float(0))|round(0)|int }} °C, {{ states('sensor.schmatzrouter_cpu_utilization_2')|round(0) }} % busy",
   rule="On when the UniFi router's CPU averages above %d °C over 5 minutes, until that falls to %d °C." % ROUTER_HOT,
   data=[(ROUTER_TEMP_5MIN,"CPU, 5-minute mean"),(ROUTER_TEMP,"CPU temperature"),("sensor.schmatzrouter_cpu_utilization_2","CPU load"),("sensor.schmatzrouter_memory_utilization_2","Memory")],
   hist=[ROUTER_TEMP_5MIN]),
 dict(key="fiber_dropped",group="Maintenance",name="Salt fibre dropped",icon="mdi:connection",color="red",
   tmpl="{{ is_state('"+FIBER_LINK+"','off') or (states('"+FIBER_SINCE+"') not in ['unknown','unavailable'] and now() - as_datetime(states('"+FIBER_SINCE+"')) < timedelta(hours=1)) }}",
   secondary="{% if is_state('"+FIBER_LINK+"','off') %}No light on the fibre now{% else %}Back since {{ (states('"+FIBER_SINCE+"')|as_datetime|as_local).strftime('%H:%M') if states('"+FIBER_SINCE+"') not in ['unknown','unavailable'] }}{% endif %}"
             " · box at {{ states('"+FIBER_TEMP+"')|float(0)|round(1) }} °C",
   rule="On while the Salt Fiber Box sees no light on the fibre, and for an hour after its fibre connection comes back up (the box's own uptime starting again, so a drop between two reads counts too).",
   data=[(FIBER_SINCE,"Fibre up since"),(FIBER_LINK,"Fibre link"),(FIBER_TEMP,"Transceiver temperature"),("sensor.salt_fiber_box_optical_rx_power","Optical Rx power")],
   hist=[FIBER_LINK,FIBER_TEMP]),
 dict(key="fiber_hot",group="Maintenance",name="Salt Box running hot",icon="mdi:thermometer-high",color="orange",
   tmpl="{{ states('"+FIBER_TEMP+"')|float(0) > (%d if is_state('binary_sensor.pill_fiber_hot','on') else %d) }}" % (FIBER_HOT[1], FIBER_HOT[0]),
   secondary="Transceiver at {{ states('"+FIBER_TEMP+"')|float(0)|round(1) }} °C",
   rule="On when the Salt Fiber Box's optical transceiver is above %d °C, until it falls to %d °C. Common optics are rated to 70 °C." % FIBER_HOT,
   data=[(FIBER_TEMP,"Transceiver temperature"),("sensor.salt_fiber_box_optical_rx_power","Optical Rx power"),(FIBER_SINCE,"Fibre up since")],
   hist=[FIBER_TEMP]),
 dict(key="router_restarted",group="Maintenance",name="Router restarted",icon="mdi:router-network",color="blue-grey",
   tmpl="{{ states('sensor.schmatzrouter_uptime_2') not in ['unknown','unavailable'] and now() - as_datetime(states('sensor.schmatzrouter_uptime_2')) < timedelta(hours=1) }}",
   secondary="Up since {{ (states('sensor.schmatzrouter_uptime_2')|as_datetime|as_local).strftime('%H:%M') if states('sensor.schmatzrouter_uptime_2') not in ['unknown','unavailable'] }}",
   rule="On for the first hour after the UniFi router restarts.",
   data=[("sensor.schmatzrouter_uptime_2","Up since"),("sensor.schmatzrouter_state","State"),("sensor.quagmire_clients","Clients on quagmire")],hist=[]),
 dict(key="server_stressed",group="Proxmox",name="Server stressed",icon="mdi:server-network",color="red",
   tmpl="{{ ['binary_sensor.overloaded','binary_sensor.disk_overloaded','binary_sensor.stressed'] | select('is_state','on') | list | count > 0 }}",
   secondary="Proxmox: {{ ['binary_sensor.overloaded','binary_sensor.disk_overloaded','binary_sensor.stressed'] | select('is_state','on') | map('state_attr','friendly_name') | join(', ') }}",
   rule="On when Proxmox reports the node overloaded, its disks overloaded, or stressed.",
   data=[("binary_sensor.overloaded","Overloaded"),("binary_sensor.disk_overloaded","Disk overloaded"),("binary_sensor.stressed","Stressed"),(PROX+"_io_wait","IO wait")],hist=[]),
 dict(key="server_hot",group="Proxmox",name="Server running hot",icon="mdi:thermometer-high",color="red",
   tmpl="{{ states('"+PROX+"_cpu_temperature')|float(0) > 80 }}",
   secondary="CPU at {{ states('"+PROX+"_cpu_temperature')|round(0)|int }} °C, {{ states('"+PROX+"_cpu_usage')|round(0)|int }} % busy · NVMe {{ states('"+PROX+"_micron_mtfdkcd1t0tfk_953gb')|round(0)|int }} °C",
   summary=no_data(PROX+"_cpu_temperature","the Proxmox sidecar (it reads the temperatures)","CPU at {{ states('"+PROX+"_cpu_temperature')|float(0)|round(0)|int }} °C"),
   rule="On when the Proxmox host's CPU is above 80 °C.",
   data=[(PROX+"_cpu_temperature","CPU temperature"),(PROX+"_cpu_usage","CPU usage"),(PROX+"_micron_mtfdkcd1t0tfk_953gb","NVMe temperature")],
   hist=[PROX+"_cpu_temperature"]),
 dict(key="server_swapping",group="Proxmox",name="Server swapping",icon="mdi:memory",color="orange",
   tmpl="{{ states('"+PROX+"_swap_usage')|float(0) > 50 }}",
   secondary="Swap {{ states('"+PROX+"_swap_usage')|round(0)|int }} % used, memory {{ states('"+PROX+"_memory_usage')|round(0)|int }} %",
   rule="On when the Proxmox host uses more than half its swap: it's short of memory (16 GB) and slowing down.",
   data=[(PROX+"_swap_usage","Swap"),(PROX+"_memory_usage","Memory")],
   hist=[PROX+"_swap_usage",PROX+"_memory_usage"]),
 dict(key="server_monitoring",group="Proxmox",name="Proxmox monitoring incomplete",icon="mdi:server-off",color="orange",
   tmpl="{{ states('"+PROX+"_sidecar_status') in ['error','degraded'] or state_attr('"+PROX+"_node_status','pve_version') in ['unknown', None] }}",
   secondary="Sidecar {{ states('"+PROX+"_sidecar_status') }}{{ ' · no node details (API permissions?)' if state_attr('"+PROX+"_node_status','pve_version') in ['unknown', None] }}",
   rule="On when the Proxmox sidecar reports an error, or the API can't read the node's details: then the other Proxmox pills can't see anything.",
   data=[(PROX+"_sidecar_status","Sidecar"),(PROX+"_node_status","Node")],hist=[]),
 dict(key="server_backup",group="Proxmox",name="Proxmox backup running",icon="mdi:database-sync",color="blue-grey",
   tmpl="{{ states('"+PROX+"_backup_progress') not in ['idle','unknown','unavailable',''] }}",
   secondary="Backup: {{ states('"+PROX+"_backup_progress') }} · last task {{ states('"+PROX+"_last_task') }}",
   rule="On while a Proxmox backup runs.",
   data=[(PROX+"_backup_progress","Backup"),(PROX+"_last_task","Last task")],hist=[]),
 dict(key="server_updates",group="Proxmox",name="Proxmox updates",icon="mdi:package-up",color="grey",
   tmpl="{{ states('"+PROX+"_node_updates')|int(0) > 0 }}",
   secondary="{{ states('"+PROX+"_node_updates') }} package updates on prox",
   rule="On when the Proxmox node has package updates waiting.",
   data=[(PROX+"_node_updates","Updates")],hist=[]),
 # --- vpn
 dict(key="vpn_bill_over_10",group="VPN",name="AWS bill over $10",icon="mdi:cash-plus",color="red",
   tmpl="{{ "+f(VPN_BILL)+" >= 10 }}",
   content="${{ "+f(VPN_BILL)+"|int }}",
   secondary="AWS bill ${{ '%.2f'|format("+f(VPN_BILL)+") }} this month · VPN egress beyond the free tier ${{ '%.2f'|format("+f(VPN+"cost_month_to_date")+") }}",
   summary="AWS bill ${{ '%.2f'|format("+f(VPN_BILL)+") }} this month",
   rule="On when the AWS account's bill for this month reaches $10. It comes from AWS's billing metrics with the VPN's usage snapshots, and starts again from zero on the first of the month.",
   data=[(VPN_BILL,"AWS bill"),(VPN+"cost_month_to_date","VPN egress cost"),("input_select.wg_vpn_instance_state","Instance")],hist=[VPN_BILL],link=VPN_LINK),
 vpn_pill("vpn_allowance_used_up","Free VPN data used up","mdi:gauge-full","red",100,None,
          "On once the VPN has sent 100 % of AWS's free 100 GB of egress this month. Everything beyond it is billed."),
 vpn_pill("vpn_allowance_80","80 % of free VPN data used","mdi:gauge","orange",80,100,
          "On from 80 % to 100 % of AWS's free 100 GB of VPN egress this month."),
 vpn_pill("vpn_allowance_50","Half the free VPN data used","mdi:gauge-low","yellow",50,80,
          "On from 50 % to 80 % of AWS's free 100 GB of VPN egress this month."),
 dict(key="low_batteries",group="Maintenance",name="Low batteries",icon="mdi:battery-alert-variant-outline",color="orange",
   tmpl=LOWBAT+"{{ low|count + crit|count > 0 }}",
   secondary=LOWBAT_LIST,
   summary=LOWBAT_LIST,
   rule="On when any battery is below 20 %, or a device reports its battery as critical. Anything labelled \"No alert pills\" (the entity or its device) is left out.",
   data=[("sensor.aqara_fridge_temp_battery","Fridge thermometer"),("sensor.lumi_lumi_vibration_aq1_battery","Vibration sensor"),
         ("sensor.entrance_button_battery","Entrance button"),("sensor.hallway_tablet_battery_level","Hallway tablet"),("sensor.schmatzknauf_battery","Nuki lock")],hist=[]),
 dict(key="system_health",link="/config/repairs",group="Maintenance",name="System health",icon="mdi:ghost",color="orange",
   tmpl=SPOOK_FAILED+"{{ bad | count > 0 }}",
   secondary=SPOOK_FAILED+"{{ bad | join(', ') }}",
   summary=SPOOK_FAILED+"{{ bad | join(', ') or 'Every check passes.' }}",
   rule="On when one of Spook's checks of Home Assistant itself fails: an integration that didn't load or needs a new login, a backup that didn't reach every location, a leaked password, low disk space, a restart waiting. Batteries, updates and repairs have their own alerts.",
   data=[("sensor.spook_happiness_reliable","Reliable"),("sensor.spook_happiness_recoverable","Recoverable"),("sensor.spook_happiness_secure","Secure"),
         ("sensor.spook_happiness_system","System"),("sensor.spook_happiness_up_to_date","Up to date")],hist=[]),
 dict(key="repairs_open",link="/config/repairs",group="Maintenance",name="Repairs open",icon="mdi:wrench-check",color="grey",
   content="{{ states('"+REPAIRS+"')|int(0) }}",
   tmpl="{{ states('"+REPAIRS+"')|int(0) > 0 }}",
   secondary="{{ states('"+REPAIRS+"')|int(0) }} to look at in Settings → Repairs",
   rule="On when Home Assistant has open repairs, Spook's findings included. Ones you ignored don't count.",
   data=[(REPAIRS,"Open"),("sensor.ignored_issues","Ignored")],hist=[]),
 dict(key="updates_waiting",group="Maintenance",name="Updates waiting",icon="mdi:package-up",color="grey",
   tmpl=UPDATES+"{{ ups | count > 0 }}",
   secondary=UPDATES+"{{ ups | count }} available: {{ ups | map(attribute='name') | join(', ') }}",
   summary=UPDATES+"{{ ups | map(attribute='name') | join(', ') or 'Everything is up to date.' }}",
   rule="On when any update entity has an update available. Anything labelled \"No alert pills\" (the update or its device) is left out.",
   data=[],hist=[]),
 dict(key="record_warm",link=ALTDORF_LINK,group="Climate",name="Record warm",icon="mdi:thermometer-chevron-up",color="red",
   tmpl="{{ "+HIGH+" is number and "+HIGH+" >= states('"+RECORD+"')|float(99) }}",
   secondary="{{ "+HIGH+" }} °C in Altdorf today, record for the date {{ states('"+RECORD+"') }} °C ({{ state_attr('"+RECORD+"','year') }})",
   rule="On when today's high in Altdorf reaches the record for the date (records since 1864).",
   data=[(CLIM+"_high_vs_normal","High vs normal"),(RECORD,"Record high")],hist=[]),
 dict(key="record_cold",link=ALTDORF_LINK,group="Climate",name="Record cold",icon="mdi:thermometer-chevron-down",color="blue",
   tmpl="{{ "+LOW+" is number and "+LOW+" <= state_attr('"+RECORD+"','record_low')|float(-99) }}",
   secondary="{{ "+LOW+" }} °C in Altdorf, record low for the date {{ state_attr('"+RECORD+"','record_low') }} °C ({{ state_attr('"+RECORD+"','record_low_year') }})",
   rule="On when today's low in Altdorf reaches the record low for the date.",
   data=[(CLIM+"_low_vs_normal","Low vs normal"),(RECORD,"Record high (record low in details)")],hist=[]),
 dict(key="unusually_warm",link=ALTDORF_LINK,group="Climate",name="Unusually warm",icon="mdi:thermometer-plus",color="orange",
   tmpl="{{ states('"+CLIM+"_high_vs_normal')|float(0) >= 6 }}",
   secondary="{{ "+HIGH+" }} °C, {{ '%+.1f'|format(states('"+CLIM+"_high_vs_normal')|float(0)) }} °C against the normal high of {{ state_attr('"+CLIM+"_high_vs_normal','normal_high') }} °C",
   rule="On when today's high in Altdorf is at least 6 °C above the 1991–2020 normal for the date.",
   data=[(CLIM+"_high_vs_normal","High vs normal")],hist=[CLIM+"_high_vs_normal"]),
 dict(key="unusually_cold",link=ALTDORF_LINK,group="Climate",name="Unusually cold",icon="mdi:thermometer-minus",color="light-blue",
   tmpl="{{ states('"+CLIM+"_high_vs_normal')|float(0) <= -6 }}",
   secondary="{{ "+HIGH+" }} °C, {{ '%+.1f'|format(states('"+CLIM+"_high_vs_normal')|float(0)) }} °C against the normal high of {{ state_attr('"+CLIM+"_high_vs_normal','normal_high') }} °C",
   rule="On when today's high in Altdorf is at least 6 °C below the 1991–2020 normal for the date.",
   data=[(CLIM+"_high_vs_normal","High vs normal")],hist=[CLIM+"_high_vs_normal"]),
 dict(key="warm_night",link=ALTDORF_LINK,group="Climate",name="Warm night",icon="mdi:weather-night",color="deep-purple",
   tmpl="{{ states('"+CLIM+"_low_vs_normal')|float(0) >= 6 }}",
   secondary="Low of {{ "+LOW+" }} °C, {{ '%+.1f'|format(states('"+CLIM+"_low_vs_normal')|float(0)) }} °C against the normal low of {{ state_attr('"+CLIM+"_low_vs_normal','normal_low') }} °C",
   rule="On when the night's low in Altdorf is at least 6 °C above normal (föhn nights often are).",
   data=[(CLIM+"_low_vs_normal","Low vs normal")],hist=[CLIM+"_low_vs_normal"]),
 dict(key="dog_walk_good",link=RIVERS_LINK,group="Rivers",name="Good time for a dog walk",icon="mdi:dog",color="green",
   tmpl="{% set q = states('"+REUSS+"_discharge') %}{{ is_state('sun.sun','above_horizon') and q not in ['unknown','unavailable'] and q|float(0) < states('"+REUSS_LIMIT+"')|float(0) and states('sensor.altdorf_ur_chance_of_rain_next_hour')|float(100) < 40 and not "+RAINING+" and 'wind' not in (state_attr('sensor.altdorf_ur_weather_warning','types') or []) and not is_state('binary_sensor.pill_lightning_nearby','on') and states('"+RAIN_24H+"')|float(0) < 10 }}",
   secondary="Reuss {{ states('"+REUSS+"_discharge')|float(0)|round(0)|int }} m³/s (limit {{ states('"+REUSS_LIMIT+"')|int }}), {{ states('sensor.altdorf_ur_chance_of_rain_next_hour')|round(0)|int }} % chance of rain in the next hour, no wind warning",
   rule="On in daylight when the Reuss is below your limit, rain in the next hour is unlikely (under 40 %) and it isn't raining now (radar), there's no wind warning or lightning nearby, and the paths aren't muddy.",
   data=[(REUSS+"_discharge","Reuss"),(REUSS_LIMIT,"Your limit"),("sensor.altdorf_ur_chance_of_rain_next_hour","Rain next hour"),(RADAR_RAIN,"Rain now (radar)"),(RAIN_24H,"Rain 24 h")],hist=[]),
 dict(key="big_load",link=MOBILE_LINK.format("power"),group="Home",name="Big load",icon="mdi:flash-alert",color="yellow",
   tmpl="{{ states('sensor.apartment_consumption_total_active_power')|float(0) > 1500 }}",
   secondary="{{ states('sensor.apartment_consumption_total_active_power')|round(0) }} W right now (usually around 260 W)",
   rule="On while the apartment draws more than 1.5 kW. Over a normal 10 days it peaks at about 1.6 kW.",
   data=[("sensor.apartment_consumption_total_active_power","Total power"),("sensor.apartment_consumption_phase_a_active_power","Phase A"),
         ("sensor.apartment_consumption_phase_b_active_power","Phase B"),("sensor.apartment_consumption_phase_c_active_power","Phase C")],
   hist=["sensor.apartment_consumption_total_active_power"]),
 dict(key="now_playing",group="Home",name="Now playing",icon="mdi:music",color="green",
   tmpl="{{ "+PLAYING+" | count > 0 }}",
   secondary="{% for p in "+PLAYING+" %}{{ p.attributes.media_title or 'Something' }}{{ ' – ' ~ p.attributes.media_artist if p.attributes.media_artist }} ({{ p.name }}){{ ' · ' if not loop.last }}{% endfor %}",
   rule="On while a Sonos speaker or Spotify is playing.",
   data=[(m,n) for m,n in zip(PLAYERS,["Living Room","Madagascar","Living Room (2)","Spotify"])],hist=[]),
 month_pill("dry_month","Dry month","mdi:water-off","brown",RAIN_PCT+" < 30",MONTH_TEXT,"On when Altdorf has had less than 30 % of the month's normal rain."),
 month_pill("wet_month","Wet month","mdi:weather-pouring","blue",RAIN_PCT+" > 200",MONTH_TEXT,"On when Altdorf has had more than twice the month's normal rain."),
 month_pill("sunny_month","Sunny month","mdi:white-balance-sunny","yellow",SUN_PCT+" > 150",MONTH_TEXT,"On when Altdorf has had more than 150 % of the month's normal sunshine."),
 month_pill("grey_month","Grey month","mdi:weather-cloudy","grey",SUN_PCT+" < 50",MONTH_TEXT,"On when Altdorf has had less than half the month's normal sunshine."),
 month_pill("warm_month","Warm month","mdi:trending-up","orange",MONTH_T+" >= 2",MONTH_TEXT,"On when the month in Altdorf is running at least 2 °C warmer than normal."),
 month_pill("cold_month","Cold month","mdi:trending-down","light-blue",MONTH_T+" <= -2",MONTH_TEXT,"On when the month in Altdorf is running at least 2 °C colder than normal."),
]
GROUPS=["Safety","Kitchen","Travel","Rivers","Earthquakes","Forecast","Weather now","Mountains","Home","Calendar","Climate","Proxmox","VPN","Maintenance"]
