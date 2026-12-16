"""Manda su Telegram le aule libere di oggi.

Uso: python -m betterkairos.telegram  (con TELEGRAM_TOKEN e TELEGRAM_CHAT_ID nell'ambiente)
"""
import json
import os
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from betterkairos.gate import MESSAGE_UNTIL

WEEKDAYS = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
TITLE = "Aule libere al Morgagni"


def telegram_link(page_url: str) -> str:
    """Link alla pagina marcato, così nelle statistiche si vede chi arriva da Telegram."""
    return f"{page_url}?ref=telegram"


def should_send(today: date) -> bool:
    """Niente messaggio la domenica."""
    return today.weekday() != 6


def _render(day: date, floors: list[dict], shown: dict[str, int], link: str) -> str:
    parts = [f"{TITLE} — {WEEKDAYS[day.weekday()]} {day:%d/%m}"]
    for floor in floors:
        if not floor["available"]:
            parts.append(f"{floor['name']}: dati non disponibili")
            continue
        rooms = [r for r in floor["rooms"] if r["free"]]
        if not rooms:
            parts.append(f"{floor['name']}: nessuna aula libera")
            continue
        n = shown[floor["code"]]
        lines = [floor["name"]]
        for room in rooms[:n]:
            windows = ", ".join(f"{s}–{e}" for s, e in room["free"])
            lines.append(f"• {room['name']} ({room['seats']} posti): {windows}")
        if n < len(rooms):
            lines.append(f"• … e altre {len(rooms) - n}")
        parts.append("\n".join(lines))
    parts.append(link)
    return "\n\n".join(parts) + "\n"


def format_message(dataset: dict, day: str, page_url: str, limit: int = 4000) -> str:
    link = f"Tutta la settimana: {page_url}"
    entry = next((d for d in dataset["days"] if d["date"] == day), None)
    if entry is None:
        return f"{TITLE} — dati di oggi non disponibili.\n\n{link}\n"
    floors = entry["floors"]
    shown = {f["code"]: sum(1 for r in f["rooms"] if r["free"]) for f in floors}
    text = _render(date.fromisoformat(day), floors, shown, link)
    # Troppo lungo: togli le aule meno libere dal piano che ne mostra di più.
    while len(text) > limit and any(shown.values()):
        biggest = max(shown, key=shown.get)
        shown[biggest] -= 1
        text = _render(date.fromisoformat(day), floors, shown, link)
    return text


class TelegramError(Exception):
    """Invio fallito. Il messaggio non contiene mai il token."""


def send_message(token: str, chat_id: str, text: str, session: requests.Session) -> None:
    # L'indirizzo contiene il token: gli errori di requests lo riportano, quindi
    # non li lasciamo uscire (né come messaggio né come causa nel traceback).
    try:
        response = session.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
            timeout=30,
        )
    except requests.RequestException as error:
        raise TelegramError(f"Telegram non raggiungibile ({type(error).__name__})") from None
    if response.status_code >= 400:
        try:
            description = response.json().get("description", "")
        except ValueError:
            description = ""
        raise TelegramError(f"Telegram ha risposto {response.status_code}: {description}") from None


def rome_now() -> datetime:
    return datetime.now(ZoneInfo("Europe/Rome"))


def main() -> int:
    now = rome_now()
    today = now.date()
    if now.time() >= MESSAGE_UNTIL:
        print("dopo le 10: il messaggio del mattino non serve più")
        return 0
    if not should_send(today):
        print("domenica, nessun messaggio")
        return 0
    token, chat_id = os.environ.get("TELEGRAM_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("ERRORE: mancano TELEGRAM_TOKEN o TELEGRAM_CHAT_ID.", file=sys.stderr)
        return 1
    config = json.loads(Path("config.json").read_text(encoding="utf-8"))
    dataset = json.loads((Path("data") / f"{config['telegram_place']}.json").read_text(encoding="utf-8"))
    if datetime.fromisoformat(dataset["generated_at"]).astimezone(now.tzinfo).date() != today:
        # Kairos non ha risposto stamattina per questo luogo: meglio nessun messaggio che orari di ieri.
        print(f"ERRORE: dati di {config['telegram_place']} non aggiornati oggi; nessun messaggio.", file=sys.stderr)
        return 1
    text = format_message(dataset, today.isoformat(), telegram_link(config["page_url"]))
    send_message(token, chat_id, text, requests.Session())
    print("Messaggio inviato.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
