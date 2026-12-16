from datetime import datetime
from zoneinfo import ZoneInfo

from betterkairos.gate import decide

ROME = ZoneInfo("Europe/Rome")


def at(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=ROME)


YESTERDAY = "2026-12-15T07:01:00+01:00"


def test_morning_run_refreshes_and_sends():
    assert decide(at("2026-12-16T07:02"), YESTERDAY) == (True, True)


def test_second_run_same_morning_does_nothing():
    assert decide(at("2026-12-16T07:40"), "2026-12-16T07:02:00+01:00") == (False, False)


def test_too_early_does_nothing():
    # GitHub a volte fa partire di notte giri rimasti indietro.
    assert decide(at("2026-12-16T03:12"), YESTERDAY) == (False, False)
    assert decide(at("2026-12-16T06:07"), YESTERDAY) == (False, False)


def test_late_run_refreshes_without_message():
    assert decide(at("2026-12-16T18:02"), YESTERDAY) == (True, False)


def test_data_built_in_the_night_is_not_today_s():
    assert decide(at("2026-12-16T07:05"), "2026-12-16T03:12:00+01:00") == (True, True)


def test_sunday_does_nothing():
    assert decide(at("2026-12-20T07:02"), "2026-12-19T07:01:00+01:00") == (False, False)


def test_force_refreshes_anyway_but_message_only_in_the_morning():
    fresh = "2026-12-16T07:02:00+01:00"
    assert decide(at("2026-12-16T07:30"), fresh, force=True) == (True, True)
    assert decide(at("2026-12-16T15:00"), fresh, force=True) == (True, False)
    assert decide(at("2026-12-20T15:00"), fresh, force=True) == (True, False)


def test_message_can_be_turned_off():
    assert decide(at("2026-12-16T07:02"), YESTERDAY, telegram=False) == (True, False)


def test_missing_or_broken_data_refreshes():
    assert decide(at("2026-12-16T07:02"), None) == (True, True)
    assert decide(at("2026-12-16T07:02"), "boh") == (True, True)


def test_summer_time():
    assert decide(at("2026-06-16T07:07"), "2026-06-15T07:01:00+02:00") == (True, True)


def test_oldest_of_several_files_counts(tmp_path):
    from betterkairos.gate import oldest_generated
    (tmp_path / "a.json").write_text('{"generated_at": "2026-12-16T07:02:00+01:00"}', encoding="utf-8")
    (tmp_path / "b.json").write_text('{"generated_at": "2026-12-15T07:02:00+01:00"}', encoding="utf-8")
    assert oldest_generated([tmp_path / "a.json", tmp_path / "b.json"]) == "2026-12-15T07:02:00+01:00"
    assert oldest_generated([tmp_path / "a.json", tmp_path / "missing.json"]) is None
