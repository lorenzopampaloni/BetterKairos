"""Scarica e interpreta le occupazioni delle aule da Kairos (UniFI)."""
import time
from dataclasses import dataclass
from datetime import date

import requests

from betterkairos.intervals import to_minutes

URL = "https://kairos.unifi.it/agendaweb/rooms_call.php"


class KairosError(Exception):
    """Kairos non ha risposto con dati validi."""


@dataclass(frozen=True)
class Room:
    code: str
    name: str
    seats: int
    sede: str


def parse_response(
    payload: dict, sedi: list[str], exclude: list[str], exclude_types: list[str]
) -> tuple[list[Room], dict[str, list[tuple[int, int]]]]:
    """Aule delle sedi (tolte quelle escluse per nome o per tipo Kairos) e intervalli occupati per codice aula.

    Legge solo codice, nome, posti, sede, tipo e orari: nessun altro campo degli eventi.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("all_rooms"), dict) \
            or not isinstance(payload.get("events"), list):
        raise KairosError(f"sedi {sedi}: risposta senza elenco aule o eventi")
    wanted = set(sedi)
    excluded = {name.strip().lower() for name in exclude}
    excluded_types = set(exclude_types)
    rooms = [
        Room(str(r["room_code"]), r["room_name"], int(r.get("capacity") or 0), str(r.get("area_code")))
        for r in payload["all_rooms"].values()
        if str(r.get("area_code")) in wanted
        and str(r.get("type")) not in excluded_types
        and r["room_name"].strip().lower() not in excluded
    ]
    if not rooms:
        raise KairosError(f"sedi {sedi}: nessuna aula nella risposta")
    codes = {r.code for r in rooms}
    busy: dict[str, list[tuple[int, int]]] = {}
    for event in payload["events"]:
        code = str(event.get("CodiceAula"))
        if str(event.get("Annullato")) == "1" or code not in codes:
            continue
        busy.setdefault(code, []).append((to_minutes(event["from"]), to_minutes(event["to"])))
    return rooms, busy


def fetch_day(
    sedi: list[str], day: date, session: requests.Session, attempts: int = 3, pause: float = 1.0
) -> dict:
    """Risposta JSON di Kairos per alcune sedi in un giorno; KairosError dopo l'ultimo tentativo."""
    params = {"form-type": "rooms", "sede[]": list(sedi), "date": day.strftime("%d-%m-%Y"), "_lang": "it"}
    last_error = None
    for _ in range(attempts):
        time.sleep(pause)
        try:
            response = session.get(URL, params=params, timeout=30)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as error:
            last_error = error
    raise KairosError(f"sedi {sedi}, {day}: {last_error}")
