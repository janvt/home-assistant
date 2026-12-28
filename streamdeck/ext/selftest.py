"""`python -m ext.selftest` — verify the extension against the installed app.

Runs off-hardware with stub decks and a stubbed macOS bridge, so it is safe to
run any time (it never changes the real volume). Plain unittest so it needs no
dependency beyond what the deck venv already has.

The point of these tests is not the handlers — those are three lines each — it
is the SEAMS. If an upstream upgrade moves `call_service`, renames
`handle_changes`, or stops routing dial turns through `call_service`, this fails
loudly here instead of silently sending `mac.volume_set` to Home Assistant.
"""
from __future__ import annotations

import asyncio
import inspect
import json
import os
import subprocess
import sys
import tempfile
import unittest
from typing import Any
from unittest import mock

import home_assistant_streamdeck_yaml as app

from . import actions, logcap, run, state, wrap
from . import mac as mac_mod

ICON = "/dev/null"  # never actually read; render is stubbed out where needed


def setUpModule() -> None:
    """Install once for the whole module.

    Previously each class re-installed, which both nested the wrappers and left
    the suite order-dependent — `Handlers` runs first alphabetically and used to
    execute against an unwrapped app.
    """
    wrap.install()


def tearDownModule() -> None:
    wrap.uninstall()


class FakeWS:
    """Records what is sent; answers `get_config` like a running HA.

    Queue other `hass_states` (e.g. "NOT_RUNNING") to play a starting HA; the
    last one repeats. None leaves `state` out, as an old HA does.
    """

    def __init__(self, hass_states: list[str | None] = ("RUNNING",)) -> None:
        self.sent: list[str] = []
        self.hass_states = list(hass_states)

    async def send(self, payload: str) -> None:
        self.sent.append(payload)

    async def recv(self) -> str:
        req = json.loads(self.sent[-1])
        assert req["type"] == "get_config", f"unexpected recv after {req}"
        hass_state = self.hass_states[0]
        if len(self.hass_states) > 1:
            self.hass_states.pop(0)
        result = {} if hass_state is None else {"state": hass_state}
        return json.dumps({"id": req["id"], "type": "result", "result": result})


class FakeDeck:
    """Just enough StreamDeck to satisfy update_dial()/update_key_image()."""

    def __init__(self) -> None:
        self.strip_writes: list[tuple[int, int, int]] = []
        self.key_writes: list[int] = []

    def key_count(self) -> int:
        return 4

    def dial_count(self) -> int:
        return 2

    def is_visual(self) -> bool:
        return True

    def touchscreen_image_format(self) -> dict[str, Any]:
        return {"size": (400, 100), "rotation": 0}

    def key_image_format(self) -> dict[str, Any]:
        return {"size": (72, 72)}

    def set_touchscreen_image(self, _img: bytes, x: int, y: int, width: int = 0, height: int = 0) -> None:  # noqa: ANN001
        self.strip_writes.append((x, y, width))

    def set_key_image(self, key: int, _img: bytes | None) -> None:
        self.key_writes.append(key)

    def reset(self) -> None:
        pass

    # update_key_image() guards the HID write with `with deck:`
    def __enter__(self) -> FakeDeck:
        return self

    def __exit__(self, *_: object) -> bool:
        return False


def make_config(buttons: list = (), dials: list = ()) -> app.Config:  # noqa: ANN001
    page = app.Page(name="t", buttons=list(buttons), dials=list(dials))
    cfg = app.Config(pages=[page])
    cfg._is_on = True  # noqa: SLF001
    cfg.current_page().sort_dials()
    return cfg


def volume_dial() -> app.Dial:
    return app.Dial(
        entity_id="mac.volume",
        dial_event_type="TURN",
        state_attribute="level",
        service="mac.volume_set",
        service_data={"level": "{{ dial_value() | int }}"},
        attributes={"min": 0, "max": 100, "step": 2},
        icon=ICON,
    )


class SeamGuard(unittest.TestCase):
    def test_install_accepts_the_installed_version(self) -> None:
        """The signature guard must pass against whatever is in site-packages."""
        self.assertTrue(asyncio.iscoroutinefunction(app.call_service))

    def test_guard_rejects_a_moved_seam(self) -> None:
        with mock.patch.object(app, "call_service", lambda *a, **k: None):  # noqa: ARG005
            with self.assertRaises(RuntimeError) as ctx:
                wrap._check(app)  # noqa: SLF001
            self.assertIn("call_service", str(ctx.exception))


class Interception(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.ws = FakeWS()
        self.deck = FakeDeck()

    async def test_button_local_action_never_reaches_hass(self) -> None:
        btn = app.Button(service="mac.volume_set", service_data={"level": 33})
        with mock.patch.object(actions.mac, "set_volume") as set_volume, \
             mock.patch.object(actions.mac, "read_volume", return_value=(33, False)):
            await app._handle_key_press(  # noqa: SLF001
                self.ws, {}, make_config([btn]), btn, self.deck, is_long_press=False,
            )
        set_volume.assert_called_once_with(33)
        self.assertEqual(self.ws.sent, [], "local action leaked to Home Assistant")

    async def test_hass_action_still_reaches_hass(self) -> None:
        btn = app.Button(service="light.toggle", entity_id="light.x")
        state_ = {"light.x": {"state": "on", "attributes": {}}}
        await app._handle_key_press(  # noqa: SLF001
            self.ws, state_, make_config([btn]), btn, self.deck, is_long_press=False,
        )
        self.assertEqual(len(self.ws.sent), 1)
        self.assertIn("light", self.ws.sent[0])

    async def test_long_press_local_action(self) -> None:
        btn = app.Button(
            service="light.toggle",
            entity_id="light.x",
            long_press={"service": "mac.volume_mute"},
        )
        state_ = {"light.x": {"state": "on", "attributes": {}}}
        with mock.patch.object(actions.mac, "read_volume", return_value=(40, False)), \
             mock.patch.object(actions.mac, "set_muted") as set_muted:
            await app._handle_key_press(  # noqa: SLF001
                self.ws, state_, make_config([btn]), btn, self.deck, is_long_press=True,
            )
        set_muted.assert_called_once_with(True)
        self.assertEqual(self.ws.sent, [])

    async def test_dial_turn_renders_template_and_stays_local(self) -> None:
        dial = volume_dial()
        cfg = make_config([], [dial])
        st = {"mac.volume": {"state": "44", "attributes": {"level": 44, "muted": False}}}
        dial.update_attributes(st["mac.volume"])
        with mock.patch.object(actions.mac, "set_volume") as set_volume, \
             mock.patch.object(actions.mac, "read_volume", return_value=(50, False)):
            await app.handle_dial_event(
                self.ws, st, cfg, (dial, None), self.deck,
                app.DialEventType.TURN, 3,  # +3 ticks * step 2 = 50
            )
        set_volume.assert_called_once_with(50)
        self.assertEqual(self.ws.sent, [])


class SyntheticState(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self) -> None:
        # mock.patch has already put the real get_states back, but _originals may
        # still hold the stub captured below — drop it and re-wrap cleanly so
        # later tests in the module are unaffected.
        wrap._installed = False  # noqa: SLF001
        wrap._originals.clear()  # noqa: SLF001
        wrap.install()

    async def test_get_states_seeds_synthetic_entities(self) -> None:
        # Order matters: uninstall FIRST so the install() below captures the stub
        # as its original. Patching after installing would leave the wrapper
        # closed over the real get_states, which then tries to talk to FakeWS.
        wrap.uninstall()
        with mock.patch.object(state.mac, "read_volume", return_value=(7, True)), \
             mock.patch.object(app, "get_states", new=_fake_get_states):
            wrap.install()  # wraps the stub
            got = await app.get_states(FakeWS())
        self.assertIn("mac.volume", got)
        self.assertEqual(got["mac.volume"]["state"], "7")
        self.assertIs(got["mac.volume"]["attributes"]["muted"], True)
        self.assertIn("light.real", got, "real HA state was dropped")
        self.assertEqual(got["light.gone"]["state"], "unavailable")
        self.assertNotIn("light.gone", got, "placeholder must not be inserted")

    async def test_publish_updates_the_dial_through_the_app(self) -> None:
        """An external volume change must move the dial via the app's own path."""
        dial = volume_dial()
        cfg = make_config([], [dial])
        deck = FakeDeck()
        st: dict[str, Any] = {
            "mac.volume": {"state": "10", "attributes": {"level": 10, "muted": False}},
        }
        dial.update_attributes(st["mac.volume"])
        self.assertEqual(dial.get_attributes()["state"], 10)

        with mock.patch.object(app.Dial, "render_lcd_image", _blank_image):
            state.publish(
                "mac.volume",
                {"state": "80", "attributes": {"level": 80, "muted": False}},
                st, cfg, deck,
            )
        self.assertEqual(dial.get_attributes()["state"], 80)
        self.assertEqual(st["mac.volume"]["state"], "80")
        self.assertTrue(deck.strip_writes, "dial was not redrawn")


class Poller(unittest.IsolatedAsyncioTestCase):
    """The poller must notice external changes but never fight the user's turn."""

    async def asyncSetUp(self) -> None:
        self.dial = volume_dial()
        self.cfg = make_config([], [self.dial])
        self.deck = FakeDeck()
        self.st: dict[str, Any] = {
            "mac.volume": {"state": "10", "attributes": {"level": 10, "muted": False}},
        }
        self.dial.update_attributes(self.st["mac.volume"])
        state._last.clear()  # noqa: SLF001
        state._settle_until.clear()  # noqa: SLF001
        state._last["mac.volume"] = dict(self.st["mac.volume"])  # noqa: SLF001
        self._render = mock.patch.object(app.Dial, "render_lcd_image", _blank_image)
        self._render.start()
        self._interval = mock.patch.object(state, "POLL_INTERVAL", 0.01)
        self._interval.start()

    async def asyncTearDown(self) -> None:
        self._render.stop()
        self._interval.stop()

    async def _run_poller_briefly(self) -> None:
        stop = state.run_poller(self.st, self.cfg, self.deck)
        await asyncio.sleep(0.05)
        await stop()

    async def test_external_change_moves_the_dial(self) -> None:
        """e.g. the user pressed the Mac's own volume keys."""
        with mock.patch.object(state.mac, "read_volume", return_value=(70, False)):
            await self._run_poller_briefly()
        self.assertEqual(self.dial.get_attributes()["state"], 70)
        self.assertTrue(self.deck.strip_writes)

    async def test_unchanged_value_causes_no_redraw(self) -> None:
        with mock.patch.object(state.mac, "read_volume", return_value=(10, False)):
            await self._run_poller_briefly()
        self.assertEqual(self.deck.strip_writes, [], "redrew on an unchanged value")

    async def test_settle_window_suppresses_polling(self) -> None:
        """After our own write, a stale read must not yank the dial back."""
        state.settle("mac.volume", 5.0)
        with mock.patch.object(state.mac, "read_volume", return_value=(99, False)) as rv:
            await self._run_poller_briefly()
        rv.assert_not_called()
        self.assertEqual(self.dial.get_attributes()["state"], 10)

    async def test_poller_survives_a_failing_read(self) -> None:
        with mock.patch.object(state.mac, "read_volume", side_effect=OSError("boom")):
            await self._run_poller_briefly()  # must not raise or exit early

    async def test_volume_set_arms_settle_and_returns_a_hint(self) -> None:
        """The handler arms the settle window and RETURNS the new state; it does
        not publish or cache it itself (that happens on the loop thread)."""
        with mock.patch.object(actions.mac, "set_volume"):
            hint = actions.volume_set(level=55)
        self.assertGreater(state._settle_until.get("mac.volume", 0), 0)  # noqa: SLF001
        self.assertEqual(hint, ("mac.volume", {"state": "55",
                                               "attributes": {"level": 55, "muted": False}}))


class WakeReconnect(unittest.IsolatedAsyncioTestCase):
    """After a sleep the websocket is dead but nothing knows for ~40s, so every
    press and dial turn is silently lost. The poller drops it instead.
    """

    def setUp(self) -> None:
        state._last.clear()  # noqa: SLF001
        state._settle_until.clear()  # noqa: SLF001

    async def asyncTearDown(self) -> None:
        state.unbind()

    def test_suspend_is_measured_by_clock_divergence(self) -> None:
        """Real sleep pauses monotonic but not the wall clock; a merely-slow
        event loop delays BOTH and must read as no sleep at all.
        """
        with mock.patch.object(state.time, "time", return_value=1_000.0), \
             mock.patch.object(state.time, "monotonic", return_value=500.0):
            # wall advanced 60s, monotonic only 1s -> ~59s suspended
            self.assertAlmostEqual(state.suspended_for(940.0, 499.0), 59.0)
            # both advanced 30s (a stalled loop, not sleep) -> 0
            self.assertAlmostEqual(state.suspended_for(970.0, 470.0), 0.0)

    async def test_stale_socket_is_closed_after_a_sleep(self) -> None:
        closed = []

        class WS:
            async def close(self) -> None:
                closed.append(True)

        state.bind({}, make_config(), FakeDeck(), WS())
        with mock.patch.object(state, "suspended_for", return_value=120.0):
            dropped = await state._reconnect_if_woken(0.0, 0.0)  # noqa: SLF001
        self.assertTrue(dropped)
        self.assertEqual(closed, [True], "stale websocket was not closed")

    async def test_short_gap_leaves_the_socket_alone(self) -> None:
        closed = []

        class WS:
            async def close(self) -> None:
                closed.append(True)

        state.bind({}, make_config(), FakeDeck(), WS())
        with mock.patch.object(state, "suspended_for",
                               return_value=state.SUSPEND_THRESHOLD - 0.1):
            dropped = await state._reconnect_if_woken(0.0, 0.0)  # noqa: SLF001
        self.assertFalse(dropped)
        self.assertEqual(closed, [], "closed a healthy websocket")

    async def test_already_dead_socket_does_not_raise(self) -> None:
        """Closing a socket that is already gone is the NORMAL case here — it
        must not take the poller down with it."""
        class WS:
            async def close(self) -> None:
                raise ConnectionResetError("already gone")

        state.bind({}, make_config(), FakeDeck(), WS())
        with mock.patch.object(state, "suspended_for", return_value=120.0):
            self.assertTrue(await state._reconnect_if_woken(0.0, 0.0))  # noqa: SLF001

    async def test_wrapper_hands_the_websocket_to_the_poller(self) -> None:
        """Seam guard: the poller can only drop the connection if wrap.py binds
        it. If that call or bind()'s signature changes, the whole feature dies
        silently — nothing else would fail.
        """
        seen: dict[str, Any] = {}

        async def fake_handle_changes(
            websocket: Any, complete_state: Any, deck: Any, config: Any,
        ) -> None:
            seen["ws"] = state._ws  # noqa: SLF001

        wrap.uninstall()
        try:
            with mock.patch.object(app, "handle_changes", new=fake_handle_changes):
                wrap.install()  # wraps the stub, as the get_states test does
                ws = FakeWS()
                await app.handle_changes(ws, {}, FakeDeck(), make_config())
            self.assertIs(seen.get("ws"), ws, "wrap.py did not bind the websocket")
        finally:
            wrap._installed = False  # noqa: SLF001
            wrap._originals.clear()  # noqa: SLF001
            wrap.install()

    async def test_poller_exits_after_forcing_a_reconnect(self) -> None:
        """The session is over once the socket is dropped; a poller left running
        would keep polling a connection that no longer exists (the reconnect
        starts a fresh one).
        """
        class WS:
            async def close(self) -> None:
                pass

        cfg = make_config()
        state.bind({}, cfg, FakeDeck(), WS())
        with mock.patch.object(state, "POLL_INTERVAL", 0.01), \
             mock.patch.object(state, "suspended_for", return_value=99.0), \
             mock.patch.object(state.mac, "read_volume", return_value=(5, False)), \
             mock.patch.object(state.mac, "caffeinate_running", return_value=False):
            await asyncio.wait_for(state.poll_loop({}, cfg, FakeDeck()), timeout=2.0)
        # returning at all is the assertion: the loop is `while True` otherwise


class HARestart(unittest.IsolatedAsyncioTestCase):
    """An HA restart used to kill the deck for good: the app reconnected while
    HA was still loading integrations, `get_states` lacked a dial's entity, the
    KeyError broke out of upstream's retry loop, and the process exited 0 —
    which launchd does not restart.
    """

    async def asyncSetUp(self) -> None:
        self._poll = mock.patch.object(wrap, "STARTUP_POLL", 0)
        self._poll.start()
        self._render = mock.patch.object(app.Dial, "render_lcd_image", _blank_image)
        self._render.start()

    async def asyncTearDown(self) -> None:
        self._poll.stop()
        self._render.stop()

    def _get_configs(self, ws: FakeWS) -> int:
        return sum(json.loads(m)["type"] == "get_config" for m in ws.sent)

    async def test_waits_for_a_starting_ha(self) -> None:
        ws = FakeWS(["NOT_RUNNING", "STARTING", "STARTING", "RUNNING"])
        await wrap._wait_until_running(ws)  # noqa: SLF001
        self.assertEqual(self._get_configs(ws), 4)

    async def test_running_ha_costs_one_request(self) -> None:
        ws = FakeWS()
        await wrap._wait_until_running(ws)  # noqa: SLF001
        self.assertEqual(self._get_configs(ws), 1)

    async def test_ha_without_a_state_field_is_not_waited_on(self) -> None:
        ws = FakeWS([None])
        await wrap._wait_until_running(ws)  # noqa: SLF001
        self.assertEqual(self._get_configs(ws), 1)

    async def test_gives_up_waiting_after_the_timeout(self) -> None:
        ws = FakeWS(["STARTING"])
        with mock.patch.object(wrap, "STARTUP_TIMEOUT", 0):
            await wrap._wait_until_running(ws)  # noqa: SLF001
        self.assertEqual(self._get_configs(ws), 1)

    def test_dial_on_a_missing_entity_renders(self) -> None:
        """The exact crash: update_all_dials() on a light HA had not loaded."""
        dial = app.Dial(
            entity_id="light.kitchen_ceiling_light",
            dial_event_type="TURN",
            state_attribute="brightness",
            service="light.turn_on",
            attributes={"min": 0, "max": 255, "step": -13},
            icon=ICON,
        )
        deck = FakeDeck()
        app.update_all_dials(deck, make_config([], [dial]), wrap.TolerantState())
        self.assertTrue(deck.strip_writes, "dial was not drawn")

    def test_unavailable_numeric_dial_keeps_its_value(self) -> None:
        """No state_attribute means float(state) — which `unavailable` breaks."""
        dial = app.Dial(
            entity_id="input_number.brightness",
            dial_event_type="TURN",
            service="input_number.set_value",
            attributes={"min": 0, "max": 100, "step": -2},
            icon=ICON,
        )
        dial.update_attributes({"state": "60", "attributes": {}})
        dial.update_attributes({"state": "unavailable", "attributes": {}})
        self.assertEqual(dial.get_attributes()["state"], 60)

    def test_unavailable_dial_without_a_previous_value_starts_at_min(self) -> None:
        dial = app.Dial(
            entity_id="input_number.fresh",
            dial_event_type="TURN",
            service="input_number.set_value",
            attributes={"min": 10, "max": 100, "step": 1},
            icon=ICON,
        )
        dial.update_attributes({"state": "unknown", "attributes": {}})
        self.assertEqual(dial.get_attributes()["state"], 10)

    def test_app_returning_exits_nonzero_for_launchd(self) -> None:
        with mock.patch.object(app, "main", return_value=None):
            with self.assertRaises(SystemExit) as ctx:
                run.main()
        self.assertEqual(ctx.exception.code, 1)

    def test_signal_exit_stays_clean(self) -> None:
        """Ctrl-C / SIGTERM: upstream's handler raises SystemExit(0) itself."""
        with mock.patch.object(app, "main", side_effect=SystemExit(0)):
            with self.assertRaises(SystemExit) as ctx:
                run.main()
        self.assertEqual(ctx.exception.code, 0)


class LogCap(unittest.TestCase):
    """The launchd log must stay small without losing what it is for.

    It grew to 527 MB before anyone looked, and nothing fails when it does.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "deck.log")

    def _open(self, flags: int) -> int:
        fd = os.open(self.path, flags | os.O_CREAT, 0o600)
        self.addCleanup(os.close, fd)
        return fd

    def _fill(self, lines: int) -> bytes:
        data = b"".join(b"line %06d\n" % i for i in range(lines))
        with open(self.path, "wb") as f:
            f.write(data)
        return data

    def test_keeps_the_newest_whole_lines_and_appends_after_them(self) -> None:
        data = self._fill(1000)
        fd = self._open(os.O_RDWR | os.O_APPEND)
        self.assertTrue(logcap.trim(fd, max_bytes=5000, keep_bytes=1000))
        os.write(fd, b"next\n")
        with open(self.path, "rb") as f:
            left = f.read()
        self.assertNotIn(b"\0", left)  # a hole: the write went to the old offset
        self.assertTrue(left.startswith(b"line "))
        self.assertTrue((data + b"next\n").endswith(left))
        self.assertGreater(len(left), 900)

    def test_leaves_a_small_log_and_files_launchd_did_not_open(self) -> None:
        data = self._fill(1000)
        self.assertFalse(logcap.trim(self._open(os.O_RDWR | os.O_APPEND)))
        for flags in (os.O_WRONLY | os.O_APPEND, os.O_RDWR):  # `>>`, plain open
            self.assertFalse(logcap.trim(self._open(flags), 5000, 1000))
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), data)

    def test_the_noisy_message_is_still_worded_the_way_we_filter_it(self) -> None:
        """If upstream rewords it, the filter silently stops matching."""
        self.assertIn(f'console.log(f"{logcap.NOISE}', inspect.getsource(app))

    def test_a_process_logging_the_way_launchd_runs_it(self) -> None:
        """End to end: startup trim, the filter, the hourly trim, and the
        file:line column still naming the caller."""
        self._fill(3000)
        fd = self._open(os.O_RDWR | os.O_APPEND)
        code = (
            "import home_assistant_streamdeck_yaml as app\n"
            "from ext import logcap\n"
            "logcap.trim.__defaults__ = (20000, 2000)\n"
            "logcap.CHECK_EVERY = 0.0\n"
            "logcap.install(app.console); logcap.install(app.console)\n"
            "app.console.log('Updating key 3 for sensor.x')\n"
            "for i in range(2000): app.console.log(f'kept {i}')\n"
        )
        subprocess.run([sys.executable, "-c", code], stdout=fd, check=True, timeout=60)  # noqa: S603
        with open(self.path, "rb") as f:
            out = f.read().decode()
        self.assertLess(len(out), 21000)
        self.assertNotIn("Updating key", out)
        self.assertNotIn("line 000000", out)
        self.assertIn("kept 1999", out)
        self.assertIn("<string>:7", out)
        self.assertNotIn("logcap.py", out)


class Redraw(unittest.IsolatedAsyncioTestCase):
    """A local action must redraw the keys that render its entity.

    Regression: the optimistic cache update used to make the poller compare
    equal, so nothing was ever published and the Mute Mac key stayed stale even
    though the Mac really did mute. Dials hid it by redrawing eagerly on turn.
    """

    async def asyncSetUp(self) -> None:
        self.deck = FakeDeck()
        # a key whose icon depends on mac.volume's `muted` attribute
        self.btn = app.Button(
            entity_id="mac.volume",
            service="mac.volume_mute",
            icon="{{ 'on.png' if state_attr('mac.volume', 'muted') else 'off.png' }}",
        )
        self.cfg = make_config([self.btn])
        self.st: dict[str, Any] = {
            "mac.volume": {"state": "44", "attributes": {"level": 44, "muted": False}},
        }
        state._last.clear()  # noqa: SLF001
        state._settle_until.clear()  # noqa: SLF001
        state._last["mac.volume"] = dict(self.st["mac.volume"])  # noqa: SLF001
        state.bind(self.st, self.cfg, self.deck)
        self._render = mock.patch.object(app.Button, "try_render_icon", _blank_image)
        self._render.start()
        self._native = mock.patch.object(app.PILHelper, "to_native_format", lambda _d, i: b"x" * len(i.tobytes()[:8]))  # noqa: ARG005
        self._native.start()

    async def asyncTearDown(self) -> None:
        self._render.stop()
        self._native.stop()
        state.unbind()

    async def test_mute_press_redraws_the_key(self) -> None:
        with mock.patch.object(actions.mac, "read_volume", return_value=(44, False)), \
             mock.patch.object(actions.mac, "set_muted"):
            await app._handle_key_press(  # noqa: SLF001
                FakeWS(), self.st, self.cfg, self.btn, self.deck, is_long_press=False,
            )
        self.assertTrue(self.deck.key_writes, "key was never redrawn after mute")
        self.assertIs(
            self.st["mac.volume"]["attributes"]["muted"], True,
            "complete_state was not updated, so the icon template still sees the old value",
        )

    async def test_volume_set_publishes_too(self) -> None:
        with mock.patch.object(actions.mac, "set_volume"):
            await actions.dispatch("mac.volume_set", {"level": "77"})
        self.assertEqual(self.st["mac.volume"]["attributes"]["level"], 77)
        self.assertEqual(self.st["mac.volume"]["state"], "77")

    async def test_unbound_session_defers_to_the_poller(self) -> None:
        """No session (press during startup) must not crash, and must not
        leave a cached value that hides the change from the next poll."""
        state.unbind()
        with mock.patch.object(actions.mac, "set_volume"):
            await actions.dispatch("mac.volume_set", {"level": 5})
        self.assertNotIn("mac.volume", state._last)  # noqa: SLF001


class Handlers(unittest.IsolatedAsyncioTestCase):
    async def test_level_is_coerced_and_clamped(self) -> None:
        with mock.patch.object(actions.mac, "set_volume") as sv, \
             mock.patch.object(actions.mac, "read_volume", return_value=(0, False)):
            actions.volume_set(level="42")        # template output is a string
            actions.volume_set(level=150)         # clamp high
            actions.volume_set(level=-5)          # clamp low
            actions.volume_set(level=33, entity_id="mac.volume")  # app-injected key
        self.assertEqual([c.args[0] for c in sv.call_args_list], [42, 100, 0, 33])

    async def test_open_app_passes_the_name_through(self) -> None:
        btn = app.Button(service="mac.open_app", service_data={"app": "1Password"})
        ws = FakeWS()
        with mock.patch.object(actions.mac, "open_app") as open_app:
            await app._handle_key_press(  # noqa: SLF001
                ws, {}, make_config([btn]), btn, FakeDeck(), is_long_press=False,
            )
        open_app.assert_called_once_with("1Password")
        self.assertEqual(ws.sent, [], "mac.open_app leaked to Home Assistant")

    async def test_open_app_without_a_name_is_contained(self) -> None:
        await actions.dispatch("mac.open_app", {})  # must not raise

    @unittest.skipUnless(sys.platform == "darwin", "needs the real /usr/bin/open")
    async def test_open_app_reports_an_unknown_app(self) -> None:
        """Real subprocess, no mock — a bad name must raise MacError, not hang.

        The only test here that touches a real macOS binary, so it is the only
        one that cannot run on CI's Linux runners; everything else stubs the
        bridge and runs anywhere.
        """
        with self.assertRaises(mac_mod.MacError):
            mac_mod.open_app("ZZZ-no-such-application-here")

    async def test_unknown_action_is_logged_not_raised(self) -> None:
        await actions.dispatch("mac.nope", {})  # must not raise

    async def test_handler_failure_is_contained(self) -> None:
        with mock.patch.object(actions.mac, "set_volume", side_effect=OSError("boom")):
            await actions.dispatch("mac.volume_set", {"level": 10})  # must not raise

    async def test_caffeinate_self_toggles_like_mute(self) -> None:
        with mock.patch.object(actions.mac, "caffeinate_running", return_value=False), \
             mock.patch.object(actions.mac, "set_caffeinate") as set_caffeinate:
            hint = actions.caffeinate_set()
        set_caffeinate.assert_called_once_with(True)
        self.assertEqual(hint, ("mac.caffeinate", {"state": "on", "attributes": {}}))

    async def test_caffeinate_accepts_an_explicit_value(self) -> None:
        with mock.patch.object(actions.mac, "set_caffeinate") as set_caffeinate:
            hint = actions.caffeinate_set(on="false")
        set_caffeinate.assert_called_once_with(False)
        self.assertEqual(hint, ("mac.caffeinate", {"state": "off", "attributes": {}}))

    async def test_keepawake_goes_through_launchservices(self) -> None:
        """Tier 0 is the whole point: it must drive KeepingYouAwake with
        `open` (LaunchServices), never osascript. An Apple event would need
        Automation approval, which for a LaunchAgent attaches to the
        responsible binary and cannot be granted non-interactively.
        """
        ok = subprocess.CompletedProcess([], 0, "", "")
        with mock.patch.object(mac_mod.subprocess, "run", return_value=ok) as run:
            mac_mod.set_caffeinate(True)
            mac_mod.set_caffeinate(False)
        self.assertEqual(
            [c.args[0] for c in run.call_args_list],
            [
                ["/usr/bin/open", "-g", "keepingyouawake:///activate"],
                ["/usr/bin/open", "-g", "keepingyouawake:///deactivate"],
            ],
        )

    async def test_keepawake_failure_is_reported(self) -> None:
        """e.g. KeepingYouAwake not installed — `open` exits non-zero."""
        bad = subprocess.CompletedProcess([], 1, "", "Unable to find application")
        with mock.patch.object(mac_mod.subprocess, "run", return_value=bad), \
             self.assertRaises(mac_mod.MacError):
            mac_mod.set_caffeinate(True)

    async def test_state_is_scoped_to_keepingyouawake(self) -> None:
        """Regression guard: a bare `pgrep -x caffeinate` also matches an
        UNRELATED caffeinate (one started in a Terminal, or a leftover from an
        older build of this repo). The key would then read "on" while the off
        press — which only talks to KYA — could not turn it off, leaving the
        button visibly stuck.
        """
        seen: list[tuple[str, ...]] = []

        def fake_pgrep(*args: str) -> list[str]:
            seen.append(args)
            return ["4242"] if args == ("-x", "KeepingYouAwake") else []

        with mock.patch.object(mac_mod, "_pgrep", fake_pgrep):
            self.assertFalse(mac_mod.caffeinate_running())
        self.assertIn(
            ("-P", "4242", "-x", "caffeinate"), seen,
            "state was not scoped to KYA's own child processes",
        )

    async def test_state_true_only_when_kya_holds_caffeinate(self) -> None:
        with mock.patch.object(mac_mod, "_pgrep", side_effect=[["4242"], ["4243"]]):
            self.assertTrue(mac_mod.caffeinate_running())
        # KYA not running at all — must not even look for a caffeinate child
        with mock.patch.object(mac_mod, "_pgrep", return_value=[]) as pg:
            self.assertFalse(mac_mod.caffeinate_running())
        self.assertEqual(pg.call_count, 1)


async def _fake_get_states(websocket: Any) -> dict[str, Any]:  # noqa: ARG001
    # Parameter name matters: wrap._check() asserts the real signature, so a
    # stub standing in for it has to match too.
    return {"light.real": {"state": "on", "attributes": {}}}


def _blank_image(self: Any, *a: Any, **k: Any) -> Any:  # noqa: ANN401, ARG001
    from PIL import Image

    return Image.new("RGB", (200, 100), "black")


if __name__ == "__main__":
    unittest.main(verbosity=2)
