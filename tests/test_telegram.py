from datetime import date

import pytest
import requests

from betterkairos import telegram
import json

from betterkairos.build import build_place
from betterkairos.telegram import format_message, should_send
from tests.test_build import CFG, MORGAGNI, NOW, fake_fetch

DS = build_place(CFG, MORGAGNI, [date(2026, 12, 15)], fake_fetch, NOW)
DS["days"][0]["floors"].append({"code": "97", "name": "2° piano", "available": False, "rooms": []})


def big_dataset(rooms: int) -> dict:
    return {
        "generated_at": "2026-12-15T07:00:00+01:00", "open": "08:00", "close": "20:00",
        "days": [{"date": "2026-12-15", "floors": [{
            "code": "1", "name": "Piano terra", "available": True,
            "rooms": [{"code": str(i), "name": f"Aula {i:03d}", "seats": 50, "busy": [],
                       "free": [["08:00", "20:00"]]} for i in range(rooms)],
        }]}],
    }


def test_message_lists_free_rooms_by_floor():
    msg = format_message(DS, "2026-12-15", "https://x.github.io/y/")
    assert msg.startswith("Aule libere al Morgagni — mar 15/12\n\n1° piano\n")
    assert "• Aula 101 (98 posti): 08:00–10:00, 12:00–14:00, 16:00–20:00" in msg
    assert "• Aula 120 (65 posti): 08:00–20:00" in msg
    assert msg.rstrip().endswith("Tutta la settimana: https://x.github.io/y/")


def test_unavailable_floor_is_said():
    assert "2° piano: dati non disponibili" in format_message(DS, "2026-12-15", "u")


def test_floor_without_free_rooms():
    ds = big_dataset(1)
    ds["days"][0]["floors"][0]["rooms"][0]["free"] = []
    assert "Piano terra: nessuna aula libera" in format_message(ds, "2026-12-15", "u")


def test_missing_day():
    msg = format_message(DS, "2030-01-01", "u")
    assert msg.startswith("Aule libere al Morgagni — dati di oggi non disponibili.")
    assert msg.rstrip().endswith("Tutta la settimana: u")


def test_long_message_is_truncated_under_limit():
    msg = format_message(big_dataset(rooms=300), "2026-12-15", "u")
    assert len(msg) <= 4000 and "• … e altre " in msg and msg.rstrip().endswith("u")
    assert "Aula 000" in msg  # i primi (più liberi) restano


def test_no_message_on_sunday():
    assert should_send(date(2026, 12, 20)) is False
    assert should_send(date(2026, 12, 19)) is True


def test_main_without_secrets_fails(monkeypatch):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    # Ora fissa (mar 07:05): con l'orologio vero, dopo le 10 main() esce prima e il test falliva.
    monkeypatch.setattr(telegram, "rome_now", lambda: NOW.replace(day=15, hour=7, minute=5))
    assert telegram.main() == 1


class FakeSession:
    def __init__(self, status):
        self.status, self.sent = status, None

    def post(self, url, json=None, timeout=None):
        self.sent = (url, json)
        response = requests.Response()
        response.status_code = self.status
        response.url = url
        response.reason = "Unauthorized" if self.status == 401 else "OK"
        response._content = b'{"ok": false, "description": "Unauthorized"}'
        return response


class DownSession:
    def post(self, url, json=None, timeout=None):
        raise requests.ConnectionError(f"Max retries exceeded with url: {url}")


def test_send_message_posts_plain_text():
    s = FakeSession(200)
    telegram.send_message("TOK", "42", "ciao", s)
    assert s.sent == ("https://api.telegram.org/botTOK/sendMessage",
                      {"chat_id": "42", "text": "ciao", "disable_web_page_preview": True})


def test_send_message_error_hides_token():
    with pytest.raises(telegram.TelegramError) as error:
        telegram.send_message("SECRET123:abc", "42", "ciao", FakeSession(401))
    assert "SECRET123" not in str(error.value)
    assert "401" in str(error.value)
    assert error.value.__suppress_context__


def test_network_error_hides_token():
    with pytest.raises(telegram.TelegramError) as error:
        telegram.send_message("SECRET123:abc", "42", "ciao", DownSession())
    assert "SECRET123" not in str(error.value)
    assert error.value.__suppress_context__


def test_link_marks_visits_from_telegram():
    assert telegram.telegram_link("https://x.github.io/y/") == "https://x.github.io/y/?ref=telegram"


def _telegram_setup(tmp_path, monkeypatch, generated_at, now):
    ds = dict(DS, generated_at=generated_at)
    cfg = {"telegram_place": "luogo", "page_url": "https://x.github.io/y/"}
    (tmp_path / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "luogo.json").write_text(json.dumps(ds), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("TELEGRAM_TOKEN", "t")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "c")
    monkeypatch.setattr(telegram, "rome_now", lambda: now)
    sent = []
    monkeypatch.setattr(telegram, "send_message", lambda token, chat, text, session: sent.append(text))
    return sent


def test_main_does_not_send_yesterday_s_data(tmp_path, monkeypatch):
    sent = _telegram_setup(tmp_path, monkeypatch, "2026-12-15T07:01:00+01:00", NOW.replace(day=16, hour=7, minute=5))
    assert telegram.main() == 1
    assert sent == []


def test_main_does_not_send_after_ten(tmp_path, monkeypatch):
    sent = _telegram_setup(tmp_path, monkeypatch, "2026-12-16T07:01:00+01:00", NOW.replace(day=16, hour=10, minute=30))
    assert telegram.main() == 0
    assert sent == []


def test_main_sends_today_s_data_in_the_morning(tmp_path, monkeypatch):
    sent = _telegram_setup(tmp_path, monkeypatch, "2026-12-16T07:01:00+01:00", NOW.replace(day=16, hour=7, minute=5))
    assert telegram.main() == 0
    assert len(sent) == 1
