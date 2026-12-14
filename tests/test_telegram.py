from datetime import date

import pytest

from betterkairos import telegram
from betterkairos.build import build_dataset
from betterkairos.telegram import format_message, should_send
from tests.test_build import CFG, NOW, fake_fetch

DS = build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW)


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
    monkeypatch.setattr(telegram, "should_send", lambda today: True)
    assert telegram.main() == 1


class FakeSession:
    def __init__(self, status):
        self.status, self.sent = status, None

    def post(self, url, json=None, timeout=None):
        self.sent = (url, json)
        session = self

        class R:
            status_code = session.status

            def raise_for_status(self):
                if self.status_code >= 400:
                    raise RuntimeError("telegram error")
        return R()


def test_send_message_posts_plain_text():
    s = FakeSession(200)
    telegram.send_message("TOK", "42", "ciao", s)
    assert s.sent == ("https://api.telegram.org/botTOK/sendMessage",
                      {"chat_id": "42", "text": "ciao", "disable_web_page_preview": True})


def test_send_message_raises_on_error():
    with pytest.raises(Exception):
        telegram.send_message("TOK", "42", "ciao", FakeSession(401))
