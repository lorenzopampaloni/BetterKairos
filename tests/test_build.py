import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

from betterkairos import build
from betterkairos.build import build_place, main, working_days
from betterkairos.kairos import KairosError
from tests.helpers import load
from tests.test_kairos import two_sedi

MORGAGNI = {"slug": "morgagni", "name": "Centro Didattico Morgagni",
            "sedi": [{"code": "96", "name": "1° piano"}]}
DOWN = {"slug": "giu", "name": "Luogo che non risponde", "sedi": [{"code": "97", "name": "2° piano"}]}
CFG = {
    "places": [MORGAGNI, DOWN],
    "telegram_place": "morgagni",
    "open": "08:00",
    "close": "20:00",
    "min_free_minutes": 30,
    "days_ahead": 6,
    "exclude_rooms": ["SPAZIO CATERING"],
    "exclude_types": ["17"],
    "page_url": "",
}
NOW = datetime(2026, 12, 15, 7, 0, tzinfo=ZoneInfo("Europe/Rome"))


def fake_fetch(sedi, day):
    if "96" in sedi:
        return load("kairos_96.json")
    raise KairosError("down")


def one_day(place, fetch=fake_fetch, cfg=CFG):
    return build_place(cfg, place, [date(2026, 12, 15)], fetch, NOW)


def test_working_days_skip_sunday():
    assert working_days(date(2026, 12, 19), 3) == [date(2026, 12, 19), date(2026, 12, 21), date(2026, 12, 22)]
    assert working_days(date(2026, 12, 20), 1) == [date(2026, 12, 21)]


def test_dataset_free_windows():
    ds = one_day(MORGAGNI)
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
    floor = one_day(MORGAGNI)["days"][0]["floors"][0]
    assert [r["code"] for r in floor["rooms"]] == ["505", "491", "488"]


def test_place_failure_marks_all_sedi_unavailable():
    place = {"slug": "x", "name": "X", "sedi": [{"code": "97", "name": "2° piano"}, {"code": "98", "name": "3° piano"}]}
    assert one_day(place)["days"][0]["floors"] == [
        {"code": "97", "name": "2° piano", "available": False, "rooms": []},
        {"code": "98", "name": "3° piano", "available": False, "rooms": []},
    ]


def test_place_has_one_floor_per_sede_with_rooms():
    place = {"slug": "x", "name": "X", "sedi": [{"code": "93", "name": "Piano terra"}, {"code": "96", "name": "1° piano"}]}
    floors = one_day(place, lambda sedi, day: two_sedi())["days"][0]["floors"]
    assert [(f["code"], f["name"], f["available"]) for f in floors] == [("93", "Piano terra", True), ("96", "1° piano", True)]
    assert [r["code"] for r in floors[0]["rooms"]] == ["900"]
    assert floors[0]["rooms"][0]["busy"] == [["09:00", "11:00"]]


def test_sede_without_rooms_is_left_out():
    payload = two_sedi()
    del payload["all_rooms"]["x1"]  # al piano terra resta solo un'area di tipo 17
    place = {"slug": "x", "name": "X", "sedi": [{"code": "93", "name": "Piano terra"}, {"code": "96", "name": "1° piano"}]}
    floors = one_day(place, lambda sedi, day: payload)["days"][0]["floors"]
    assert [f["code"] for f in floors] == ["96"]


def test_no_personal_data_in_output():
    text = json.dumps(one_day(MORGAGNI), ensure_ascii=False)
    for leak in ("Rossi", "Mario", "@", "CORSO FINTO", "Mail"):
        assert leak not in text


def test_main_keeps_old_file_when_everything_fails(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "morgagni.json").write_text("OLD", encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    def always_down(sedi, day, session, **kwargs):
        raise KairosError("down")

    monkeypatch.setattr(build, "fetch_day", always_down)
    assert main() == 1
    assert (tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8") == "OLD"


def test_main_writes_file(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(build, "fetch_day", lambda sedi, day, session, **kw: fake_fetch(sedi, day))
    assert main() == 0
    ds = json.loads((tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8"))
    assert len(ds["days"]) == 6 and ds["days"][0]["floors"][0]["name"] == "1° piano"


def test_main_keeps_previous_file_of_failed_place(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "giu.json").write_text("OLD", encoding="utf-8")
    (tmp_path / "data" / "morgagni.json").write_text("OLD", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(build, "fetch_day", lambda sedi, day, session, **kw: fake_fetch(sedi, day))
    assert main() == 0
    assert (tmp_path / "data" / "giu.json").read_text(encoding="utf-8") == "OLD"
    assert (tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8") != "OLD"


def test_index_lists_places_in_config_order(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "giu.json").write_text("OLD", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(build, "fetch_day", lambda sedi, day, session, **kw: fake_fetch(sedi, day))
    assert main() == 0
    index = json.loads((tmp_path / "data" / "index.json").read_text(encoding="utf-8"))
    assert datetime.fromisoformat(index["generated_at"]).tzinfo is not None
    assert index["places"] == [{"slug": "morgagni", "name": "Centro Didattico Morgagni"},
                               {"slug": "giu", "name": "Luogo che non risponde"}]


def test_place_failing_with_no_previous_file_is_not_in_index(tmp_path, monkeypatch):
    (tmp_path / "config.json").write_text(json.dumps(CFG), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(build, "fetch_day", lambda sedi, day, session, **kw: fake_fetch(sedi, day))
    assert main() == 0
    index = json.loads((tmp_path / "data" / "index.json").read_text(encoding="utf-8"))
    assert [p["slug"] for p in index["places"]] == ["morgagni"]
    assert not (tmp_path / "data" / "giu.json").exists()


def _only_floor(payload):
    return one_day(MORGAGNI, lambda sedi, day: payload)["days"][0]["floors"][0]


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
    monkeypatch.setattr(build, "fetch_day", lambda sedi, day, session, **kw: {"events": [], "all_rooms": {}})
    assert main() == 1
    assert (tmp_path / "data" / "morgagni.json").read_text(encoding="utf-8") == "OLD"


def test_place_stops_asking_after_a_failed_day():
    calls = []

    def down(sedi, day):
        calls.append(day)
        raise KairosError("down")

    days = [date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 17)]
    ds = build_place(CFG, DOWN, days, down, NOW)
    assert len(calls) == 1
    assert all(not f["available"] for d in ds["days"] for f in d["floors"])


def test_main_gives_up_when_kairos_is_down(tmp_path, monkeypatch):
    places = [{"slug": f"p{i}", "name": f"P{i}", "sedi": [{"code": "97", "name": "x"}]} for i in range(6)]
    (tmp_path / "config.json").write_text(json.dumps(dict(CFG, places=places)), encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    calls = []

    def always_down(sedi, day, session, **kwargs):
        calls.append(day)
        raise KairosError("down")

    monkeypatch.setattr(build, "fetch_day", always_down)
    assert main() == 1
    assert len(calls) == 3
