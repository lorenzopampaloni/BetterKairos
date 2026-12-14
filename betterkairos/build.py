"""Costruisce data/morgagni.json con le aule libere dei prossimi giorni lavorativi.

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
OUTPUT = Path("data") / "morgagni.json"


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


def _floor(config: dict, sede: dict, day: date, fetch: Callable[[str, date], dict]) -> dict:
    try:
        payload = fetch(sede["code"], day)
        rooms, busy = parse_response(payload, sede["code"], config["exclude_rooms"])
    except (KairosError, KeyError, ValueError, TypeError, AttributeError) as error:
        # Dati assenti o strani: il piano risulta "non disponibile", mai "tutto libero".
        print(f"ATTENZIONE: sede {sede['code']}, {day}: {error!r}", file=sys.stderr)
        return {"code": sede["code"], "name": sede["name"], "available": False, "rooms": []}
    open_min, close_min = to_minutes(config["open"]), to_minutes(config["close"])
    out = []
    for room in rooms:
        room_busy = sorted(busy.get(room.code, []))
        free = free_windows(room_busy, open_min, close_min, config["min_free_minutes"])
        out.append({
            "code": room.code, "name": room.name, "seats": room.seats,
            "busy": _pairs(room_busy), "free": _pairs(free),
            "_free_minutes": sum(e - s for s, e in free),
        })
    out.sort(key=lambda r: (-r["_free_minutes"], r["name"]))
    for room in out:
        del room["_free_minutes"]
    return {"code": sede["code"], "name": sede["name"], "available": True, "rooms": out}


def build_dataset(config: dict, days: list[date], fetch: Callable[[str, date], dict], now: datetime) -> dict:
    return {
        "generated_at": now.isoformat(timespec="seconds"),
        "open": config["open"],
        "close": config["close"],
        "days": [
            {"date": day.isoformat(), "floors": [_floor(config, sede, day, fetch) for sede in config["sedi"]]}
            for day in days
        ],
    }


def main() -> int:
    config = json.loads(Path("config.json").read_text(encoding="utf-8"))
    now = datetime.now(ROME)
    days = working_days(now.date(), config["days_ahead"])
    session = requests.Session()
    dataset = build_dataset(config, days, lambda sede, day: fetch_day(sede, day, session), now)
    if not any(f["available"] for d in dataset["days"] for f in d["floors"]):
        print("ERRORE: Kairos non ha risposto per nessun piano; dati precedenti mantenuti.", file=sys.stderr)
        return 1
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(dataset, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Scritto {OUTPUT}: {len(days)} giorni.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
