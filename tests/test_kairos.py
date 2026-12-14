from datetime import date

import pytest
import requests

from betterkairos.kairos import KairosError, Room, fetch_day, parse_response
from tests.helpers import load


def test_rooms_exclude_non_rooms():
    rooms, _ = parse_response(load("kairos_96.json"), "96", ["spazio catering"])
    assert {r.code for r in rooms} == {"488", "491", "505"}
    assert Room("491", "Aula 101", 98) in rooms


def test_busy_skips_cancelled():
    _, busy = parse_response(load("kairos_96.json"), "96", [])
    assert busy["488"] == [(540, 1140)]


def test_busy_lists_all_bookings_and_free_rooms_have_none():
    _, busy = parse_response(load("kairos_96.json"), "96", [])
    assert sorted(busy["491"]) == [(600, 720), (840, 960)]
    assert busy.get("505", []) == []


class FailingSession:
    def __init__(self):
        self.calls = 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        raise requests.ConnectionError("down")


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload, self.status_code = payload, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class RecordingSession:
    def __init__(self, response):
        self.response, self.url, self.params = response, None, None

    def get(self, url, params=None, timeout=None):
        self.url, self.params = url, params
        return self.response


def test_fetch_retries_then_raises():
    session = FailingSession()
    with pytest.raises(KairosError):
        fetch_day("96", date(2026, 12, 15), session, attempts=3, pause=0)
    assert session.calls == 3


def test_fetch_builds_url():
    session = RecordingSession(FakeResponse({"events": [], "all_rooms": {}}))
    assert fetch_day("96", date(2026, 12, 15), session, pause=0) == {"events": [], "all_rooms": {}}
    assert session.url == "https://kairos.unifi.it/agendaweb/rooms_call.php"
    assert session.params == {"form-type": "rooms", "sede": "96", "date": "15-12-2026", "_lang": "it"}


def test_fetch_non_json_body_raises():
    session = RecordingSession(FakeResponse(ValueError("not json")))
    with pytest.raises(KairosError):
        fetch_day("96", date(2026, 12, 15), session, attempts=2, pause=0)
