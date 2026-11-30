"""Reads the fiber status from a Salt Fiber Box (Arcadyan firmware).

Only reads: it logs in, fetches the script behind the box's Overview > Fiber
page and logs out again, every time.  The box allows one admin session, so
staying logged in would lock the owner out of its web page.

What the firmware wants, learned from its own pages (js/global.js):

- Every page carries a token, hidden in its last ``data:`` image: base64 from
  character 78, then the text from character 48 (``ArcBase._t(1)``).
- Login posts that token with the username and password each hashed as
  SHA-512 (hex) of their MD5 (hex) (``ArcMD5``).  It answers with a redirect:
  to index.htm on success, back to login.htm with ``err=`` otherwise.
- The session is the ``SID`` cookie.  It is kept here by hand: the box sets it
  for a bare IP address, which aiohttp's cookie jar ignores.
- The status script needs index.htm's token as ``_tn`` and index.htm as the
  Referer; anything else is a 404.
"""

from __future__ import annotations

import asyncio
import base64
import datetime
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=15)
# The login page's own errors (lang/en/login.js, 960203–960209).
LOGIN_ERRORS = {
    "1": "wrong username or password",
    "2": "someone else is logged in to the box",
    "3": "the box rejected the login token",
    "7": "too many wrong passwords: the box is locked for a minute",
}
WRONG_CREDENTIALS = "1"


class SaltBoxError(Exception):
    """The box could not be read; try again later."""


class SaltBoxAuthError(SaltBoxError):
    """The box refused the username or password."""


@dataclass(frozen=True, kw_only=True)
class FiberStatus:
    """One reading of the Overview > Fiber page."""

    link: bool
    temperature: float | None
    voltage: float | None
    bias_current: float | None
    tx_power: float | None
    rx_power: float | None
    upstream: str | None
    downstream: str | None
    mac: str | None
    # How long the fiber connection has been up: it starts again at zero when
    # the fiber drops, however short the drop.
    uptime: datetime.timedelta | None


def arc_hash(text: str) -> str:
    """``ArcMD5`` in the box's global.js: SHA-512 of the MD5, both as hex."""
    md5 = hashlib.md5(text.encode()).hexdigest()  # noqa: S324 (the box's choice)
    return hashlib.sha512(md5.encode()).hexdigest()


def page_token(html: str) -> str:
    """The token hidden in the page's last ``data:`` image."""
    images = re.findall(r'src="(data:image[^"]+)"', html)
    if not images:
        raise SaltBoxError("no token on the page: not a Fiber Box page?")
    raw = base64.b64decode(images[-1][78:] + "===")
    token = raw.decode("latin-1")[48:]
    if not token:
        raise SaltBoxError("empty token on the page")
    return token


def firmware(html: str) -> str | None:
    """The firmware version the login page shows, e.g. ``v1.01.42a build01``."""
    match = re.search(r'var FW="([^"]*)"', html)
    return match.group(1) if match else None


def parse_uptime(text: str | None) -> datetime.timedelta | None:
    """``HH:MM:SS``, hours past 24 or a leading day count allowed."""
    if not text:
        return None
    match = re.fullmatch(
        r"\s*(?:(\d+)\s*[dD][^\d]*)?(\d+):(\d{1,2}):(\d{1,2})\s*", text
    )
    if not match:
        _LOGGER.debug("Unknown uptime format: %r", text)
        return None
    days, hours, minutes, seconds = (int(g or 0) for g in match.groups())
    return datetime.timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)


def _js_object(js: str, name: str) -> dict[str, Any]:
    match = re.search(rf"var {name}\s*=\s*(\{{.*?\}})\s*;", js, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(1))
    except ValueError:
        _LOGGER.debug("Could not read %s: %r", name, match.group(1))
        return {}


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_status(js: str) -> FiberStatus:
    """The fiber values in cgi_pon_status.js."""
    transceiver = _js_object(js, "traciver_status")
    phy = _js_object(js, "xgspon_phy_status")
    if not transceiver and not phy:
        raise SaltBoxError("no fiber status in the answer: firmware changed?")
    uptime = re.search(r'var upTime\s*=\s*"([^"]*)"', js)
    links = [d["phy_link"] for d in (transceiver, phy) if "phy_link" in d]
    return FiberStatus(
        link=bool(links) and all(str(v) == "1" for v in links),
        temperature=_float(transceiver.get("temp")),
        voltage=_float(transceiver.get("volt")),
        bias_current=_float(transceiver.get("bias")),
        tx_power=_float(transceiver.get("tx_power")),
        rx_power=_float(transceiver.get("rx_power")),
        upstream=phy.get("upStream") or None,
        downstream=phy.get("downStream") or None,
        mac=phy.get("mac") or None,
        uptime=parse_uptime(uptime.group(1) if uptime else None),
    )


class SaltBoxClient:
    """Reads one box.  One read at a time: the box allows only one session."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        username: str,
        password: str,
    ) -> None:
        self._session = session
        self.base = f"http://{host}"
        self._user = arc_hash(username)
        self._password = arc_hash(password)
        self._lock = asyncio.Lock()
        self.firmware: str | None = None

    async def _request(
        self,
        method: str,
        path: str,
        cookies: dict[str, str],
        *,
        referer: str = "/login.htm",
        data: dict[str, str] | None = None,
    ) -> tuple[int, str, str]:
        """(status, Location, body), keeping the box's cookies in ``cookies``."""
        headers = {"Referer": self.base + referer, "Origin": self.base}
        if cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookies.items())
        try:
            async with self._session.request(
                method,
                self.base + path,
                data=data,
                headers=headers,
                allow_redirects=False,
                timeout=TIMEOUT,
            ) as resp:
                for header in resp.headers.getall("Set-Cookie", []):
                    name, _, value = header.split(";", 1)[0].partition("=")
                    if name.strip():
                        cookies[name.strip()] = value.strip()
                body = await resp.text(errors="replace")
                return resp.status, resp.headers.get("Location", ""), body
        except (aiohttp.ClientError, TimeoutError) as err:
            # Shown in the setup form: say where, and what kind of failure.
            raise SaltBoxError(
                f"no answer from {self.base} ({type(err).__name__})"
            ) from err

    async def async_status(self) -> FiberStatus:
        """Log in, read the fiber status, log out."""
        async with self._lock:
            cookies: dict[str, str] = {}
            _, _, login_page = await self._request("GET", "/login.htm", cookies)
            self.firmware = firmware(login_page) or self.firmware
            status, location, _ = await self._request(
                "POST",
                "/login.cgi",
                cookies,
                data={
                    "httoken": page_token(login_page),
                    "pws": self._password,
                    "usr": self._user,
                },
            )
            if "login.htm" in location or status != 302:
                code = (re.search(r"err=(\d+)", location) or [None, "?"])[1]
                reason = LOGIN_ERRORS.get(code, f"login refused (err={code})")
                if code == WRONG_CREDENTIALS:
                    raise SaltBoxAuthError(reason)
                raise SaltBoxError(reason)

            token = ""
            try:
                _, _, index = await self._request(
                    "GET", f"/index.htm?t={_ms()}", cookies, referer="/index.htm"
                )
                token = page_token(index)
                status, _, js = await self._request(
                    "GET",
                    f"/cgi/cgi_pon_status.js?_tn={token}&_t={_ms()}",
                    cookies,
                    referer="/index.htm",
                )
                if status != 200:
                    raise SaltBoxError(f"fiber status: HTTP {status}")
                return parse_status(js)
            finally:
                try:
                    await self._request(
                        "POST", "/logout.cgi", cookies, data={"httoken": token}
                    )
                except SaltBoxError as err:
                    # The session times out on the box by itself.
                    _LOGGER.debug("Logout failed: %s", err)


def _ms() -> int:
    return int(time.time() * 1000)
