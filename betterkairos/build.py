"""Costruisce data/<luogo>.json e data/index.json con le aule libere dei prossimi giorni lavorativi.

Uso: python -m betterkairos.build
"""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable
from zoneinfo import ZoneInfo

import requests

from betterkairos.intervals import free_windows, to_hhmm, to_minutes
from betterkairos.kairos import KairosError, fetch_day, parse_response

ROME = ZoneInfo("Europe/Rome")
DATA = Path("data")


def working_days(today: date, n: int, mask: str = "1111110") -> list[date]:
    """I prossimi n giorni (oggi compreso) abilitati in mask (indice 0 = lunedì)."""
    days, day = [], today
    while len(days) < n:
        if mask[day.weekday()] == "1":
            days.append(day)
        day += timedelta(days=1)
    return days


def _pairs(intervals: list[tuple[int, int]]) -> list[list[str]]:
    return [[to_hhmm(s), to_hhmm(e)] for s, e in intervals]


def _unavailable(sede: dict) -> dict:
    return {"code": sede["code"], "name": sede["name"], "available": False, "rooms": []}


def _floors(config: dict, place: dict, day: date, fetch: Callable[[list[str], date], dict]) -> list[dict]:
    """Un piano/edificio per sede del luogo che ha aule; tutti "non disponibili" se Kairos non risponde."""
    codes = [sede["code"] for sede in place["sedi"]]
    open_min, close_min = to_minutes(config["open"]), to_minutes(config["close"])
    try:
        payload = fetch(codes, day)
        rooms, busy = parse_response(payload, codes, config["exclude_rooms"], config.get("exclude_types", []))
        floors = []
        for sede in place["sedi"]:
            out = []
            for room in (r for r in rooms if r.sede == sede["code"]):
                room_busy = sorted(busy.get(room.code, []))
                free = free_windows(room_busy, open_min, close_min, config["min_free_minutes"])
                out.append({
                    "code": room.code, "name": room.name, "seats": room.seats,
                    "busy": _pairs(room_busy), "free": _pairs(free),
                    "_free_minutes": sum(e - s for s, e in free),
                })
            if not out:
                continue  # sede senza aule vere (solo corridoi, atri...): non si mostra
            out.sort(key=lambda r: (-r["_free_minutes"], r["name"]))
            for room in out:
                del room["_free_minutes"]
            floors.append({"code": sede["code"], "name": sede["name"], "available": True, "rooms": out})
        return floors
    except (KairosError, KeyError, ValueError, TypeError, AttributeError) as error:
        # Dati assenti o strani: il luogo risulta "non disponibile", mai "tutto libero".
        print(f"ATTENZIONE: {place['slug']}, {day}: {error!r}", file=sys.stderr)
        return [_unavailable(sede) for sede in place["sedi"]]


def build_place(config: dict, place: dict, days: list[date], fetch: Callable[[list[str], date], dict],
                now: datetime) -> dict:
    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "open": config["open"],
        "close": config["close"],
        "days": [{"date": day.isoformat(), "floors": _floors(config, place, day, fetch)} for day in days],
    }


def _write(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> int:
    config = json.loads(Path("config.json").read_text(encoding="utf-8"))
    now = datetime.now(ROME)
    days = working_days(now.date(), config["days_ahead"])
    session = requests.Session()
    DATA.mkdir(exist_ok=True)
    listed, fresh = [], 0
    for place in config["places"]:
        dataset = build_place(config, place, days, lambda codes, day: fetch_day(codes, day, session), now)
        path = DATA / f"{place['slug']}.json"
        if any(f["available"] for d in dataset["days"] for f in d["floors"]):
            _write(path, dataset)
            fresh += 1
        else:
            print(f"ERRORE: {place['slug']}: Kairos non ha risposto; dati precedenti mantenuti.", file=sys.stderr)
        if path.exists():
            listed.append({"slug": place["slug"], "name": place["name"]})
    if not fresh:
        print("ERRORE: Kairos non ha risposto per nessun luogo; dati precedenti mantenuti.", file=sys.stderr)
        return 1
    _write(DATA / "index.json", {"generated_at": now.isoformat(timespec="seconds"), "places": listed})
    print(f"Scritti {fresh} luoghi su {len(config['places'])}, {len(days)} giorni.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
