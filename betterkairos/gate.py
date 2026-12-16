"""Decide se questo giro del workflow deve aggiornare i dati e mandare il messaggio.

GitHub a volte fa partire i giri programmati con ore di ritardo, e il workflow può
essere avviato anche da fuori (cron-job.org) o a mano: conta l'ora vera, in Italia,
e se i dati di oggi ci sono già.

Uso: python -m betterkairos.gate <file dati>... [--force] [--no-telegram]
Con più file conta il più vecchio: basta che uno non sia di oggi per aggiornare.
Scrive refresh=true/false e telegram=true/false in $GITHUB_OUTPUT (se c'è) e a schermo.
"""
import json
import os
import sys
from datetime import datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

ROME = ZoneInfo("Europe/Rome")
FRESH_FROM = time(6, 0)      # dati generati da quest'ora in poi valgono come "di oggi"
EARLIEST = time(6, 50)       # prima di quest'ora un giro programmato non fa niente
MESSAGE_UNTIL = time(10, 0)  # dopo quest'ora il messaggio del mattino non serve più


def _generated(generated_at: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(generated_at).astimezone(ROME)
    except (TypeError, ValueError):
        return None


def decide(now: datetime, generated_at: str | None, force: bool = False, telegram: bool = True) -> tuple[bool, bool]:
    """(aggiorna i dati?, manda il messaggio?) all'ora now, con i dati generati a generated_at."""
    now = now.astimezone(ROME)
    sunday = now.weekday() == 6
    if not force:
        if sunday or now.time() < EARLIEST:
            return False, False
        generated = _generated(generated_at)
        if generated and generated.date() == now.date() and generated.time() >= FRESH_FROM:
            return False, False
    message = telegram and not sunday and EARLIEST <= now.time() < MESSAGE_UNTIL
    return True, message


def oldest_generated(paths: list[Path]) -> str | None:
    """Il generated_at più vecchio tra i file; None se uno manca o non si legge."""
    found = []
    for path in paths:
        try:
            text = json.loads(Path(path).read_text(encoding="utf-8")).get("generated_at")
        except (OSError, ValueError, AttributeError):
            return None
        when = _generated(text)
        if when is None:
            return None
        found.append((when, text))
    return min(found)[1] if found else None


def main(argv: list[str]) -> int:
    generated_at = oldest_generated([Path(a) for a in argv if not a.startswith("--")])
    now = datetime.now(ROME)
    refresh, message = decide(now, generated_at, force="--force" in argv, telegram="--no-telegram" not in argv)
    lines = [f"refresh={str(refresh).lower()}", f"telegram={str(message).lower()}"]
    print(f"ora {now:%Y-%m-%d %H:%M}, dati del {generated_at}: " + ", ".join(lines))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
            out.write("\n".join(lines) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
