"""Shared fixtures: a fake Fiber Box that is as strict as the real one."""

from __future__ import annotations

import base64
from pathlib import Path
from urllib.parse import parse_qs

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import (
    AiohttpClientMockResponse,
)

from custom_components.salt_fiber.box import arc_hash
from custom_components.salt_fiber.const import DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
# Saved from the box on 30 November 2026 (firmware v1.01.42a), with its
# addresses replaced by documentation ones.
LOGIN_PAGE = (FIXTURES / "login.htm").read_text(encoding="utf-8")
LOGIN_TOKEN = "1440746348"
STATUS_JS = (FIXTURES / "cgi_pon_status.js").read_text(encoding="utf-8")
BOX_MAC = "4C:1B:86:00:00:01"

HOST = "192.168.1.1"
BASE = f"http://{HOST}"
USERNAME = "admin"
PASSWORD = "correct horse"
SID = "c0ffee"
INDEX_TOKEN = "339988531"
# The 78 characters every token image starts with, then 48 of key and IV.
IMAGE_PREFIX = (
    "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)


def page_with_token(token: str) -> str:
    hidden = base64.b64encode(("k" * 32 + "i" * 16 + token).encode()).decode()
    return f'<html><body><img src="{IMAGE_PREFIX}{hidden}"></body></html>'


class FakeBox:
    """Answers like the box: a redirect to login.htm without the session, a
    404 for the status script without index.htm's token and Referer."""

    def __init__(self, aioclient_mock) -> None:
        self.mock = aioclient_mock
        self.status_js = STATUS_JS
        self.login_page = LOGIN_PAGE
        self.login_error: str | None = None
        self.logged_in = False
        self.logouts = 0
        for method, path in (
            ("get", "/login.htm"),
            ("post", "/login.cgi"),
            ("get", "/index.htm"),
            ("get", "/cgi/cgi_pon_status.js"),
            ("post", "/logout.cgi"),
        ):
            aioclient_mock.request(method, BASE + path, side_effect=self.answer)

    def _headers(self) -> dict[str, str]:
        return self.mock.mock_calls[-1][3] or {}

    def _has_session(self) -> bool:
        return f"SID={SID}" in self._headers().get("Cookie", "")

    async def answer(self, method, url, data):
        path = url.path
        if path == "/login.htm":
            return self._ok(method, url, self.login_page)
        if path == "/login.cgi":
            if self.login_error:
                return self._redirect(method, url, f"/login.htm?err={self.login_error}")
            good = data == {
                "httoken": LOGIN_TOKEN,
                "pws": arc_hash(PASSWORD),
                "usr": arc_hash(USERNAME),
            }
            if not good:
                return self._redirect(method, url, "/login.htm?err=1")
            self.logged_in = True
            return self._redirect(
                method, url, "/index.htm", cookie=f"SID={SID}; path=/; HttpOnly"
            )
        if path == "/logout.cgi":
            self.logouts += 1
            self.logged_in = False
            return self._redirect(method, url, "/login.htm")
        if not self._has_session():
            return self._redirect(method, url, "/login.htm")
        if path == "/index.htm":
            return self._ok(method, url, page_with_token(INDEX_TOKEN))
        token = parse_qs(url.query_string).get("_tn", [""])[0]
        referer = self._headers().get("Referer", "")
        if token != INDEX_TOKEN or referer != BASE + "/index.htm":
            return AiohttpClientMockResponse(method, url, status=404, text="")
        return self._ok(method, url, self.status_js)

    @staticmethod
    def _ok(method, url, text):
        return AiohttpClientMockResponse(method, url, text=text)

    @staticmethod
    def _redirect(method, url, location, cookie=None):
        headers = {"Location": location}
        if cookie:
            headers["Set-Cookie"] = cookie
        return AiohttpClientMockResponse(method, url, status=302, headers=headers)


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load custom_components/salt_fiber."""


@pytest.fixture
def box(aioclient_mock) -> FakeBox:
    return FakeBox(aioclient_mock)


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id=BOX_MAC.lower(),
        title="Salt Fiber Box",
        data={"host": HOST, "username": USERNAME, "password": PASSWORD},
    )
    entry.add_to_hass(hass)
    return entry
