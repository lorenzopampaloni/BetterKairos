import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

from betterkairos import build
from betterkairos.build import build_dataset, main, working_days
from betterkairos.kairos import KairosError
from tests.helpers import load

CFG = {
    "sedi": [{"code": "96", "name": "1° piano"}, {"code": "97", "name": "2° piano"}],
    "open": "08:00",
    "close": "20:00",
    "min_free_minutes": 30,
    "days_ahead": 6,
    "exclude_rooms": ["SPAZIO CATERING"],
    "page_url": "",
}
NOW = datetime(2026, 12, 15, 7, 0, tzinfo=ZoneInfo("Europe/Rome"))


def fake_fetch(sede, day):
    if sede == "96":
        return load("kairos_96.json")
    raise KairosError("down")


def test_working_days_skip_sunday():
    assert working_days(date(2026, 12, 19), 3) == [date(2026, 12, 19), date(2026, 12, 21), date(2026, 12, 22)]
    assert working_days(date(2026, 12, 20), 1) == [date(2026, 12, 21)]


def test_dataset_free_windows():
    ds = build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW)
    assert ds["generated_at"] == "2026-12-15T07:00:00+01:00"
    assert ds["days"][0]["date"] == "2026-12-15"
    floor = ds["days"][0]["floors"][0]
    room = next(r for r in floor["rooms"] if r["code"] == "491")
    assert room == {
        "code": "491", "name": "Aula 101", "seats": 98,
        "busy": [["10:00", "12:00"], ["14:00", "16:00"]],
        "free": [["08:00", "10:00"], ["12:00", "14:00"], ["16:00", "20:00"]],
    }
    assert floor["name"] == "1° piano" and floor["available"] is True


def test_rooms_sorted_by_free_time():
    floor = build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW)["days"][0]["floors"][0]
    assert [r["code"] for r in floor["rooms"]] == ["505", "491", "488"]


def test_failed_floor_is_unavailable_not_free():
    ds = build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW)
    assert ds["days"][0]["floors"][1] == {"code": "97", "name": "2° piano", "available": False, "rooms": []}


def test_no_personal_data_in_output():
    text = json.dumps(build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW), ensure_ascii=False)
    for leak in ("Rossi", "Mario", "@", "CORSO FINTO", "Mail"):
        assert leak not in text


def test_main_keeps_old_file_when_everything_fails(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "morgagni.json").write_text("OLD", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    def always_down(sede, day, session, **kwargs):
        raise KairosError("down")

    monkeypatch.setattr(build, "fetch_day", always_down)
    assert main() == 1
    assert (tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8") == "OLD"


def test_main_writes_file(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(build, "fetch_day", lambda sede, day, session, **kw: fake_fetch(sede, day))
    assert main() == 0
    ds = json.loads((tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8"))
    assert len(ds["days"]) == 6 and ds["days"][0]["floors"][0]["name"] == "1° piano"


def _fetch_returning(payload):
    def fetch(sede, day):
        return payload
    return fetch


def _only_floor(payload):
    cfg = dict(CFG, sedi=[{"code": "96", "name": "1° piano"}])
    return build_dataset(cfg, [date(2026, 12, 15)], _fetch_returning(payload), NOW)["days"][0]["floors"][0]


def test_missing_events_is_unavailable_not_all_free():
    payload = load("kairos_96.json")
    del payload["events"]
    assert _only_floor(payload)["available"] is False


def test_no_rooms_is_unavailable():
    assert _only_floor({"events": [], "all_rooms": {}})["available"] is False


def test_non_dict_body_is_unavailable():
    assert _only_floor(["unexpected"])["available"] is False


def test_malformed_event_is_unavailable_not_crash():
    payload = load("kairos_96.json")
    del payload["events"][0]["from"]
    assert _only_floor(payload)["available"] is False


def test_holiday_closure_without_annullato_is_busy():
    payload = load("kairos_96.json")
    payload["events"] = [{"CodiceAula": code, "from": "00:00:00", "to": "24:00:00", "type": "chiusura_type"}
                         for code in ("488", "491", "505")]
    floor = _only_floor(payload)
    assert floor["available"] is True
    assert all(r["free"] == [] for r in floor["rooms"])


def test_main_keeps_old_file_when_kairos_answers_empty(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "morgagni.json").write_text("OLD", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(build, "fetch_day", lambda sede, day, session, **kw: {"events": [], "all_rooms": {}})
    assert main() == 1
    assert (tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8") == "OLD"
