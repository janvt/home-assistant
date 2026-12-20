"""The Salt Box watchdog: automations/salt_box_power_cycle.yaml, its safety net
automations/salt_box_plug_back_on.yaml and packages/salt_box_watchdog.yaml.

Every mistake here is quiet. A wrong entity id and the box is never cycled. Get
the timings wrong and the two automations fight each other, or the cycle's own
drop counts as a fresh failure and the box gets cycled three times for nothing.
"""
from __future__ import annotations

import re
from datetime import timedelta
from typing import Any

import pytest
import yaml

from conftest import ROOT

CYCLE = ROOT / "automations" / "salt_box_power_cycle.yaml"
NET = ROOT / "automations" / "salt_box_plug_back_on.yaml"
PACKAGE = ROOT / "packages" / "salt_box_watchdog.yaml"
PLUG = "switch.athom_smart_plug_v2_d94251_switch"

# From HA's history, 27 Nov - 20 Dec 2026: the longest internet outage that healed
# by itself (7 and 10 Dec), and the most drops ever seen close together outside a
# stuck spell (28 Nov 00:55 and 00:58).
LONGEST_SELF_HEALING = timedelta(seconds=194)
MOST_ORDINARY_DROPS_CLOSE_TOGETHER = 2


def load(path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text())


def duration(d: dict[str, int]) -> timedelta:
    return timedelta(**d)


@pytest.fixture(scope="module")
def cycle() -> dict[str, Any]:
    return load(CYCLE)


@pytest.fixture(scope="module")
def net() -> dict[str, Any]:
    return load(NET)


@pytest.fixture(scope="module")
def counter() -> dict[str, Any]:
    [sensor] = load(PACKAGE)["sensor"]
    return sensor


def trigger(auto: dict[str, Any], tid: str) -> dict[str, Any]:
    [t] = [t for t in auto["triggers"] if t.get("id") == tid]
    return t


def walk(node: Any):
    yield node
    if isinstance(node, dict):
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def outer_repeat(auto: dict[str, Any]) -> dict[str, Any]:
    [r] = [a["repeat"] for a in auto["actions"] if "repeat" in a]
    return r


def test_the_drop_count_the_automation_reads_is_the_one_the_package_makes(cycle, counter):
    """HA names the sensor after `name`; a rename in the package and the
    flapping trigger reads an entity that doesn't exist, and never fires."""
    entity = "sensor." + re.sub(r"[^a-z0-9]+", "_", counter["name"].lower()).strip("_")
    used = {n["entity_id"] for n in walk(cycle) if isinstance(n, dict)
            and str(n.get("entity_id", "")).startswith("sensor.internet_drops")}
    assert used == {entity}


def test_the_count_counts_drops_of_the_internet_ping(cycle, counter):
    assert counter["platform"] == "history_stats"
    assert counter["type"] == "count"
    assert counter["state"] == "off"
    assert counter["entity_id"] == trigger(cycle, "down")["entity_id"]


def test_an_ordinary_drop_never_power_cycles_the_box(cycle):
    """Cycling during a drop that would have healed by itself makes it longer:
    the box needs ~2.5 minutes to come back."""
    down = trigger(cycle, "down")
    assert duration(down["for"]) > LONGEST_SELF_HEALING
    assert down["from"] == "on", "an HA restart (unknown -> off) must not count as a drop"
    assert trigger(cycle, "flapping")["above"] >= MOST_ORDINARY_DROPS_CLOSE_TOGETHER


def test_one_failed_web_fetch_is_not_enough(cycle):
    """web_check fetches every 10 minutes and one failed fetch alone happens;
    under 20 minutes a single failure followed by the next fetch could fire."""
    assert duration(trigger(cycle, "no_web")["for"]) > timedelta(minutes=20)


def test_every_trigger_has_a_reason_for_the_notification(cycle):
    ids = {t["id"] for t in cycle["triggers"]}
    [var] = [a["variables"] for a in cycle["actions"] if "variables" in a]
    named = set(re.findall(r"'(\w+)':", var["reason"]))
    assert named == ids


def test_the_cycle_doesnt_judge_itself_by_its_own_drop(cycle, counter):
    """The power cycle is itself a drop. If the wait after it were shorter than
    the count's window, that drop would still be counted and the box cycled again."""
    seq = outer_repeat(cycle)["sequence"]
    wait = duration(seq[-1]["delay"])
    m = re.search(r"minutes=(\d+)", counter["start"])
    assert wait > timedelta(minutes=int(m.group(1)))


def test_healthy_means_the_flapping_trigger_would_be_off(cycle):
    """The retry loop stops when the drop count is below what fires the trigger;
    the two thresholds must meet, or it gives up early or cycles a healthy line."""
    above = trigger(cycle, "flapping")["above"]
    [below] = [n["below"] for n in walk(outer_repeat(cycle)["until"]) if isinstance(n, dict)
               and n.get("entity_id") == "sensor.internet_drops_20_min"]
    assert below == above + 1


def test_the_safety_net_waits_longer_than_a_cycle_keeps_the_plug_off(cycle, net):
    """If the net turned the plug back on before the cycle did, they'd fight
    over it; and its wait must be short, as the house is offline meanwhile."""
    seq = outer_repeat(cycle)["sequence"]
    [off] = [s["delay"] for s in seq if "delay" in s and "seconds" in s["delay"]]
    [state_trigger] = [t for t in net["triggers"] if t["trigger"] == "state"]
    assert duration(off) < duration(state_trigger["for"]) <= timedelta(minutes=2)


def test_both_automations_drive_the_same_plug(cycle, net):
    for auto in (cycle, net):
        ids = {n["entity_id"] for n in walk(auto) if isinstance(n, dict)
               and str(n.get("entity_id", "")).startswith("switch.")}
        assert ids == {PLUG}


def test_the_cycle_only_starts_when_the_plug_is_on_and_answering(cycle):
    [cond] = cycle["conditions"]
    assert cond == {"condition": "state", "entity_id": PLUG, "state": "on"}


def test_the_net_also_runs_after_a_restart(net):
    """A restart between off and on cancels the cycle, and the state trigger
    can't see an off that began before HA started."""
    assert any(t["trigger"] == "homeassistant" and t["event"] == "start" for t in net["triggers"])
