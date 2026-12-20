"""What the Weather dashboard shows: the places, and the extras each one has.

Each entry here is one MeteoSwiss config entry. `freezing` and `foehn` are
per-entry options in the integration (Configure); every station also has
climate normals. Valley locations have a
weather station (`station`: the prefix of its sensors) and a rain station
for totals; rain now and hail come from the fork's Radar sensors, which every
entry has (mountains: over the summit). Mountains otherwise have only a forecast. Order is the order on the Overview.

The IMIS stations list their sensors explicitly: the SLF integration only
creates the ones a station measures, and wind-only stations have no snow.
"""

LOCATIONS = [
    dict(title="Altdorf", path="altdorf", icon="mdi:town-hall", weather="weather.altdorf_ur",
         station="altdorf", rain="sensor.bristen_10_minute_rain", rain_station="Bristen",
         stations_text="Altdorf · rain radar, totals Bristen",
         slf="altdorf_9r5z", lightning="altdorf", pollen=("Luzern", "luzern_pollen"),
         freezing=True, foehn=True),
    dict(title="Andermatt", path="andermatt", icon="mdi:summit", weather="weather.andermatt",
         station="andermatt", rain="sensor.goscheneralp_10_minute_rain", rain_station="Göscheneralp",
         stations_text="Andermatt · rain radar, totals Göscheneralp",
         cams=["camera.andermatt_gemsstock", "camera.andermatt_baezberg"],
         # Andermatt Live sectors (andermatt-live/): entity prefix, name.
         lifts=[("gemsstock", "Gemsstock"), ("andermatt_oberalppass", "Andermatt-Oberalppass")],
         # MeteoSwiss forecast points whose snowfall the Snow forecast section
         # compares: this entry, the pass, and the point next to the Gemsstock.
         snow_forecast=[("andermatt", "Andermatt"), ("oberalppass", "Oberalppass"),
                        ("pizzo_centrale", "Gemsstock")],
         slf="andermatt_9pb7", imis=["gos3_zwja", "tuj2_mr82", "urs1_prsf"],
         # The Andermatt entry has its own copy (…_2); Altdorf's is the same station.
         pollen=("Luzern", "luzern_pollen"), freezing=True),
    dict(title="Schlieren", path="schlieren", icon="mdi:home-city", weather="weather.schlieren",
         station="zurich_fluntern", rain="sensor.uster_10_minute_rain", rain_station="Uster",
         stations_text="Zürich / Fluntern · rain radar, totals Uster", pollen=("Zürich", "zurich_pollen")),
]

MOUNTAINS = [
    dict(title="Uri Rotstock", slug="uri_rotstock", icon="mdi:summit", elevation=2929),
    dict(title="Gross Windgällen", slug="gross_windgallen", icon="mdi:summit", elevation=3187, imis="sca1_spjp"),
    dict(title="Bristen", slug="bristen", icon="mdi:summit", elevation=3073),
    dict(title="Oberalppass", slug="oberalppass", icon="mdi:road-variant", elevation=2044),
    # MeteoSwiss's forecast point next to the Gemsstock summit (2.7 km); its
    # entry also has the Gütsch weather station, which this view leaves out.
    dict(title="Pizzo Centrale", slug="pizzo_centrale", icon="mdi:ski", elevation=2999, imis="gos3_zwja"),
]

SNOW = ["snow_height", "new_snow_1d", "air_temperature", "snow_surface_temperature",
        "humidity", "wind_speed", "wind_gust", "wind_direction"]
WIND = ["air_temperature", "humidity", "wind_speed", "wind_gust", "wind_direction"]
IMIS = {
    "gos3_zwja": dict(name="Gütsch", elevation=2209, sensors=SNOW),
    "tuj2_mr82": dict(name="Culmatsch", elevation=2262, sensors=SNOW),
    "urs1_prsf": dict(name="Gross Schijen", elevation=2784, sensors=WIND),
    "sca1_spjp": dict(name="Gross Windgällen", elevation=3187, sensors=WIND),
}

# FOEN river stations (core `swiss_hydrological_data`, configured in YAML).
# HA names their sensors after the river ("Reuss discharge", "..._2" in load
# order), so sync.py renames them by unique id (<station>_<condition>) to
# sensor.<slug>_<condition>. `danger` are FOEN's discharge thresholds (m³/s)
# for flood danger levels 2 to 5, from hydrodaten.admin.ch.
RIVERS = [
    dict(title="Reuss · Seedorf", station=2056, slug="reuss_seedorf", conditions=["discharge", "level", "temperature"],
         danger=[280, 450, 570, 690], mean=43),
    dict(title="Schächen · Bürglen", station=2491, slug="schachen_burglen", conditions=["discharge", "level"]),
    dict(title="Vierwaldstättersee · Brunnen", station=2025, slug="vierwaldstattersee_brunnen", conditions=["level"]),
    dict(title="Reuss · Andermatt", station=2087, slug="reuss_andermatt", conditions=["discharge", "level"]),
    dict(title="Rhône · Gletsch", station=2268, slug="rhone_gletsch", conditions=["discharge", "level"]),
    dict(title="Rein da Sumvitg · Sumvitg", station=2430, slug="rein_da_sumvitg_sumvitg", conditions=["discharge", "level"]),
]

POLLEN_TYPES = ["hazel", "alder", "ash", "birch", "beech", "oak", "grasses"]

# SED earthquakes (HACS: prusuino/ha_swiss_earthquakes), one entry: 150 km
# round home, the last 30 days. Its sensors end in the radius and the last four
# characters of the config entry id, so re-adding the entry renames them: change
# `sensors` here, and QUAKE in dashboards/mobile-alerts/pills.py with it. Each
# quake is a geo_location entity, found by its source rather than by id.
EARTHQUAKES = dict(sensors="sed_earthquakes_{}_150km_cmbz", source="sed_earthquakes", radius=150, days=30)
