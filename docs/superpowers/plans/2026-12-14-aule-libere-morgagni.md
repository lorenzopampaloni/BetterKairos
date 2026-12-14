# Aule libere Morgagni Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every weekday morning, download the Morgagni room bookings from Kairos, compute free rooms for the week, publish them on a phone-friendly web page, and send today's list to a Telegram chat.

**Architecture:** A small Python package (`betterkairos/`) fetches Kairos JSON, computes free windows and writes a sanitized `data/morgagni.json`. A GitHub Actions workflow runs it on a schedule, commits the data, deploys `site/` + `data/` to GitHub Pages and sends the Telegram message. The web page is static HTML/JS that only reads the JSON.

**Tech Stack:** Python 3.11, `requests`, `tzdata` (for `zoneinfo` on Windows), `pytest`; vanilla HTML/CSS/JS; GitHub Actions + GitHub Pages; Telegram Bot API (`sendMessage`).

**Spec:** `docs/superpowers/specs/2026-12-14-aule-libere-morgagni-design.md`

## Global Constraints

- Kairos endpoint: `https://kairos.unifi.it/agendaweb/rooms_call.php?form-type=rooms&sede=<code>&date=<DD-MM-YYYY>&_lang=it`. One request per sede per day; `sede=` empty returns 0 events.
- Sedi: `93` "Piano terra", `96` "1° piano", `97` "2° piano", `99` "3° piano". Use these names from config, never Kairos's `NomeSede` (its `°` arrives mis-encoded).
- Opening hours `08:00`–`20:00`; minimum free window 30 minutes; 6 working days from today; working days Mon–Sat (Kairos `mask_week` `1111110`).
- Pause 1 s between requests; up to 3 attempts per request.
- Published files contain only: room code, room name, seats, floor, date, busy/free times, generation time. Never names, emails, course names or any other event field.
- All dates and "today" are computed in `Europe/Rome`.
- Excluded by room name (case-insensitive exact match): `AREA PIANO TERRA Ingresso centrale`, `Spazio catering PT DX`, `Spazio catering PT SX`, `SPAZIO CATERING`.
- Secrets only from env vars `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`; never in files.
- Repository is public; Pages source is "GitHub Actions".
- UI text in Italian.

## Review Focus

1. **Cancelled bookings** (`Annullato: "1"`): must not make a room busy → test in Task 2.
2. **Bookings overlapping, back-to-back, or outside 08:00–20:00**: merged and clipped, no negative or duplicate windows → tests in Task 1.
3. **Kairos fails for one floor or everything**: that floor shows "dati non disponibili", never "all free"; if every request fails the old `data/morgagni.json` is kept and the job exits non-zero → tests in Task 3.
4. **Personal data leaking into the public repo** (Kairos sends teacher names/emails): output must not contain them → test in Task 3.
5. **Run on Sunday / near midnight UTC**: "today" is the Rome date; on Sunday the 6 days start Monday and no Telegram message is sent → tests in Tasks 3 and 4.

---

## File Structure

```
config.json                      sedi, hours, exclusions, page URL
requirements.txt                 requests, tzdata, pytest
.gitignore                       .venv/, __pycache__/, .pytest_cache/
betterkairos/__init__.py
betterkairos/intervals.py        pure time math (minutes since midnight)
betterkairos/kairos.py           HTTP fetch + parse one sede/day response
betterkairos/build.py            dataset assembly, file writing, CLI entry
betterkairos/telegram.py         message formatting + sending, CLI entry
tests/fixtures/kairos_96.json    small hand-written Kairos response (fake names only)
tests/test_intervals.py
tests/test_kairos.py
tests/test_build.py
tests/test_telegram.py
site/index.html, site/app.js, site/style.css
data/morgagni.json               generated, committed by the workflow
.github/workflows/daily.yml
```

---

### Task 1: Project setup and free-window math

**Files:**
- Create: `requirements.txt`, `.gitignore`, `config.json`, `betterkairos/__init__.py`, `betterkairos/intervals.py`
- Test: `tests/test_intervals.py`

**Interfaces:**
- Produces:
  - `to_minutes(hhmm: str) -> int` — accepts `"08:00"` and `"08:00:00"`.
  - `to_hhmm(minutes: int) -> str` — `"08:00"`.
  - `free_windows(busy: list[tuple[int, int]], open_min: int, close_min: int, min_len: int) -> list[tuple[int, int]]`
  - `config.json` keys: `sedi` (list of `{"code","name"}`), `open`, `close`, `min_free_minutes`, `days_ahead`, `exclude_rooms`, `page_url`.

- [ ] **Step 1: Setup.** `git init`; create `.gitignore`, `requirements.txt` (`requests`, `tzdata`, `pytest`), `python -m venv .venv`, install requirements. Create `config.json` with the Global Constraints values and `"page_url": ""` (filled in Task 6).

- [ ] **Step 2: Write the failing tests** in `tests/test_intervals.py`:

```python
from betterkairos.intervals import free_windows, to_minutes, to_hhmm
O, C = 480, 1200  # 08:00, 20:00

def test_parse_and_format():
    assert to_minutes("08:30:00") == 510 and to_minutes("08:30") == 510
    assert to_hhmm(510) == "08:30"

def test_no_bookings_is_free_all_day():
    assert free_windows([], O, C, 30) == [(480, 1200)]

def test_gaps_between_bookings():
    assert free_windows([(540, 660), (840, 960)], O, C, 30) == [(480, 540), (660, 840), (960, 1200)]

def test_overlapping_and_back_to_back_are_merged():
    assert free_windows([(540, 660), (600, 720), (720, 780)], O, C, 30) == [(480, 540), (780, 1200)]

def test_bookings_outside_hours_are_clipped():
    assert free_windows([(420, 510), (1140, 1260)], O, C, 30) == [(510, 1140)]

def test_short_gaps_are_dropped():
    assert free_windows([(480, 600), (620, 1200)], O, C, 30) == []

def test_unsorted_input():
    assert free_windows([(840, 960), (540, 660)], O, C, 30) == [(480, 540), (660, 840), (960, 1200)]
```

- [ ] **Step 3: Run** `.venv/Scripts/python -m pytest tests/test_intervals.py -v` → FAIL (module not found).
- [ ] **Step 4: Implement** `betterkairos/intervals.py` (sort, clip to hours, merge, take complements, drop windows `< min_len`).
- [ ] **Step 5: Run** the same command → all PASS.
- [ ] **Step 6: Commit** `git add -A && git commit -m "Set up project and free-window math"`.

---

### Task 2: Fetch and parse one Kairos response

**Files:**
- Create: `betterkairos/kairos.py`, `tests/fixtures/kairos_96.json`
- Test: `tests/test_kairos.py`

**Interfaces:**
- Consumes: `to_minutes` (Task 1).
- Produces:
  - `@dataclass(frozen=True) class Room: code: str; name: str; seats: int`
  - `parse_response(payload: dict, sede: str, exclude: list[str]) -> tuple[list[Room], dict[str, list[tuple[int, int]]]]` — rooms of that sede (from `payload["all_rooms"]` where `area_code == sede`, minus excluded names), and busy intervals per room code from `payload["events"]` (`CodiceAula`, `from`, `to`) skipping `Annullato == "1"` and events whose room isn't in the returned rooms.
  - `fetch_day(sede: str, day: date, session: requests.Session, attempts: int = 3, pause: float = 1.0) -> dict` — GET the endpoint (date as `DD-MM-YYYY`), timeout 30 s, raise `KairosError` after the last failed attempt (HTTP error, timeout, or non-JSON body). Sleeps `pause` before each attempt.
  - `class KairosError(Exception)`

- [ ] **Step 1: Write the fixture** `tests/fixtures/kairos_96.json`: a hand-written, minimal response with `all_rooms` containing 4 rooms — `"488"` Auditorium B (252), `"491"` Aula 101 (98), `"505"` Aula 120 (65) with `area_code "96"`, and `"999"` `SPAZIO CATERING` (0) — and `events`: 488 `09:00:00`–`19:00:00` `Annullato "0"`; 488 `08:00:00`–`09:00:00` `Annullato "1"`; 491 `10:00:00`–`12:00:00`; 491 `14:00:00`–`16:00:00`. Each event carries fake `Utenti: [{"Nome":"Mario","Cognome":"Rossi","Mail":"mario.rossi@example.com"}]` and `name: "CORSO FINTO"` so Task 3 can check they never leak. No real names from Kairos.

- [ ] **Step 2: Write the failing tests** in `tests/test_kairos.py`:

```python
def test_rooms_exclude_non_rooms():
    rooms, _ = parse_response(load("kairos_96.json"), "96", ["spazio catering"])
    assert {r.code for r in rooms} == {"488", "491", "505"}
    assert Room("491", "Aula 101", 98) in rooms

def test_busy_skips_cancelled():
    _, busy = parse_response(load("kairos_96.json"), "96", [])
    assert busy["488"] == [(540, 1140)]

def test_busy_lists_all_bookings_and_free_rooms_have_none():
    _, busy = parse_response(load("kairos_96.json"), "96", [])
    assert sorted(busy["491"]) == [(600, 720), (840, 960)]
    assert busy.get("505", []) == []

def test_fetch_retries_then_raises(monkeypatch):
    # fake session whose get() raises requests.ConnectionError every time
    with pytest.raises(KairosError):
        fetch_day("96", date(2026, 12, 15), failing_session, attempts=3, pause=0)
    assert failing_session.calls == 3

def test_fetch_builds_url(monkeypatch):
    # fake session records the URL/params and returns {"events": [], "all_rooms": {}}
    fetch_day("96", date(2026, 12, 15), recording_session, pause=0)
    assert recording_session.params == {"form-type": "rooms", "sede": "96", "date": "15-12-2026", "_lang": "it"}
```

Exclusion matching is case-insensitive (`"spazio catering"` excludes `SPAZIO CATERING`).

- [ ] **Step 3: Run** `.venv/Scripts/python -m pytest tests/test_kairos.py -v` → FAIL.
- [ ] **Step 4: Implement** `betterkairos/kairos.py`.
- [ ] **Step 5: Run** → PASS.
- [ ] **Step 6: Live smoke check** (not a test): `.venv/Scripts/python -c "import requests,datetime;from betterkairos.kairos import *;p=fetch_day('97',datetime.date.today()+datetime.timedelta(days=1),requests.Session());r,b=parse_response(p,'97',[]);print(len(r),sum(map(len,b.values())))"` → prints `24` rooms and a non-negative booking count.
- [ ] **Step 7: Commit** `git commit -am "Fetch and parse Kairos responses"` (add new files first).

---

### Task 3: Build the weekly dataset

**Files:**
- Create: `betterkairos/build.py`
- Test: `tests/test_build.py`

**Interfaces:**
- Consumes: `fetch_day`, `parse_response`, `KairosError`, `Room` (Task 2); `free_windows`, `to_minutes`, `to_hhmm` (Task 1).
- Produces:
  - `working_days(today: date, n: int, mask: str = "1111110") -> list[date]` — the next `n` days starting at `today` (inclusive) whose weekday is enabled in `mask` (index 0 = Monday).
  - `build_dataset(config: dict, days: list[date], fetch: Callable[[str, date], dict], now: datetime) -> dict` — `fetch` raising `KairosError` marks that floor unavailable.
  - Dataset shape (consumed by Tasks 4 and 5):

```json
{
  "generated_at": "2026-12-15T06:02:11+01:00",
  "open": "08:00", "close": "20:00",
  "days": [
    {"date": "2026-12-15",
     "floors": [
       {"code": "96", "name": "1° piano", "available": true,
        "rooms": [{"code": "491", "name": "Aula 101", "seats": 98,
                   "busy": [["10:00", "12:00"], ["14:00", "16:00"]],
                   "free": [["08:00", "10:00"], ["12:00", "14:00"], ["16:00", "20:00"]]}]},
       {"code": "97", "name": "2° piano", "available": false, "rooms": []}
     ]}
  ]
}
```

  - `main() -> int` — CLI (`python -m betterkairos.build`): read `config.json`, compute `today` in `Europe/Rome`, build with real `fetch_day` + one `requests.Session`, write `data/morgagni.json` (UTF-8, `ensure_ascii=False`, indent 1). If **every** floor of **every** day is unavailable: don't write, print an error, return 1. Otherwise return 0.

- [ ] **Step 1: Write the failing tests** in `tests/test_build.py` (fake `fetch` returns the Task 2 fixture for sede `"96"` and raises `KairosError` for `"97"`; config has those two sedi):

```python
def test_working_days_skip_sunday():
    assert working_days(date(2026, 12, 19), 3) == [date(2026, 12, 19), date(2026, 12, 21), date(2026, 12, 22)]  # Sat, Mon, Tue
    assert working_days(date(2026, 12, 20), 1) == [date(2026, 12, 21)]  # Sunday → Monday

def test_dataset_free_windows():
    ds = build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW)
    floor = ds["days"][0]["floors"][0]
    room = next(r for r in floor["rooms"] if r["code"] == "491")
    assert room["free"] == [["08:00", "10:00"], ["12:00", "14:00"], ["16:00", "20:00"]]
    assert floor["name"] == "1° piano" and floor["available"] is True

def test_failed_floor_is_unavailable_not_free():
    ds = build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW)
    assert ds["days"][0]["floors"][1] == {"code": "97", "name": "2° piano", "available": False, "rooms": []}

def test_no_personal_data_in_output():
    text = json.dumps(build_dataset(CFG, [date(2026, 12, 15)], fake_fetch, NOW), ensure_ascii=False)
    for leak in ("Rossi", "Mario", "@", "CORSO FINTO", "Mail"):
        assert leak not in text

def test_main_keeps_old_file_when_everything_fails(tmp_path, monkeypatch):
    # chdir to tmp_path with config.json and an existing data/morgagni.json = "OLD";
    # patch fetch_day to always raise KairosError
    assert main() == 1
    assert (tmp_path / "data/morgagni.json").read_text() == "OLD"
```

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_build.py -v` → FAIL.
- [ ] **Step 3: Implement** `betterkairos/build.py`. Rooms within a floor sorted by total free minutes, descending, then name.
- [ ] **Step 4: Run** the full suite `.venv/Scripts/python -m pytest -v` → all PASS.
- [ ] **Step 5: Live run** `.venv/Scripts/python -m betterkairos.build` → exit 0; `data/morgagni.json` has 6 days × 4 floors, 58 rooms per day (62 minus the 4 excluded names).
- [ ] **Step 6: Commit** code, tests and the generated `data/morgagni.json`.

---

### Task 4: Telegram message

**Files:**
- Create: `betterkairos/telegram.py`
- Test: `tests/test_telegram.py`

**Interfaces:**
- Consumes: dataset shape (Task 3), `working_days` (Task 3).
- Produces:
  - `format_message(dataset: dict, day: str, page_url: str, limit: int = 4000) -> str`
  - `send_message(token: str, chat_id: str, text: str, session: requests.Session) -> None` — POST `https://api.telegram.org/bot<token>/sendMessage` with `{"chat_id", "text", "disable_web_page_preview": true}`, no `parse_mode`; raise on non-2xx.
  - `main() -> int` — CLI (`python -m betterkairos.telegram`): if today (Rome) is Sunday, print "domenica, nessun messaggio" and return 0; read `data/morgagni.json` + `config.json`; read `TELEGRAM_TOKEN` / `TELEGRAM_CHAT_ID` from env (missing → error, return 1); send; return 0.

Message format (plain text, exact):

```
Aule libere al Morgagni — mar 15/12

Piano terra
• Aula 011 (24 posti): 08:00–20:00
• Aula 005 (76 posti): 08:00–10:00, 16:00–20:00

2° piano: dati non disponibili

Tutta la settimana: <page_url>
```

Rooms with no free window are omitted; a floor with none left prints `<name>: nessuna aula libera`. If `day` isn't in the dataset: `Aule libere al Morgagni — dati di oggi non disponibili.` plus the link line. Weekday abbreviations: `lun mar mer gio ven sab dom`.

- [ ] **Step 1: Write the failing tests:**

```python
def test_message_lists_free_rooms_by_floor():
    msg = format_message(DS, "2026-12-15", "https://x.github.io/y/")
    assert msg.startswith("Aule libere al Morgagni — mar 15/12\n")
    assert "• Aula 101 (98 posti): 08:00–10:00, 12:00–14:00, 16:00–20:00" in msg
    assert msg.rstrip().endswith("Tutta la settimana: https://x.github.io/y/")

def test_unavailable_floor_is_said():
    assert "2° piano: dati non disponibili" in format_message(DS, "2026-12-15", "u")

def test_missing_day():
    assert "dati di oggi non disponibili" in format_message(DS, "2030-01-01", "u")

def test_long_message_is_truncated_under_limit():
    msg = format_message(big_dataset(rooms=300), "2026-12-15", "u")
    assert len(msg) <= 4000 and "… e altre" in msg and msg.rstrip().endswith("u")
```

Truncation: drop rooms from the end of each floor's list (longest-free rooms are kept), replacing them with `• … e altre N` on that floor.

- [ ] **Step 2: Run** `.venv/Scripts/python -m pytest tests/test_telegram.py -v` → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** full suite → PASS.
- [ ] **Step 5: Preview** `.venv/Scripts/python -c "import json;from betterkairos.telegram import format_message;print(format_message(json.load(open('data/morgagni.json',encoding='utf-8')),json.load(open('data/morgagni.json',encoding='utf-8'))['days'][0]['date'],'URL'))"` → readable message, under 4000 chars. Show it to the user.
- [ ] **Step 6: Commit.**

---

### Task 5: Web page

**Files:**
- Create: `site/index.html`, `site/app.js`, `site/style.css`

**Interfaces:**
- Consumes: `data/morgagni.json` (Task 3), fetched as `./data/morgagni.json` (the deploy in Task 6 copies `data/` next to `site/` contents). For local testing, serve a folder containing both.

Behaviour:
- Header: "Aule libere — Morgagni", "Aggiornato: <generated_at as dd/mm hh:mm>". If `generated_at` is more than 24 h old, a visible warning "Dati non aggiornati".
- Day tabs from `days` (label `mar 15/12`), today selected if present, else the first.
- Filter: two time selects "dalle" / "alle" (30-min steps, 08:00–20:00, default now rounded up to the next half hour → 20:00; for a future day default 08:00 → 20:00). A room matches if one of its `free` windows contains the whole range.
- Results grouped by floor; each room shows name, seats, and its free windows; the windows containing the filter range are highlighted. Unavailable floor → "Dati non disponibili per questo piano".
- Tap a room → expands a simple 08–20 bar showing busy vs free.
- Mobile-first, readable at 360 px width; `<meta name="viewport">`; add `<link rel="manifest">` only if trivial, otherwise skip (not required).
- No requests to kairos.unifi.it from the page.

- [ ] **Step 1: Implement** the three files.
- [ ] **Step 2: Local check:** copy `site/*` and `data/` into a scratch folder, `python -m http.server 8000` there, open `http://localhost:8000` in a phone-sized viewport. Verify: today's tab selected; pick a room from the JSON with a booking at 14:00–16:00 and check the filter 14:00–16:00 hides it while a room free in that range stays; the room bar matches its `busy` list, the 24 h warning appears if `generated_at` is edited to an old date.
- [ ] **Step 3: Commit.**

---

### Task 6: Automation, publishing, first run

**Files:**
- Create: `.github/workflows/daily.yml`
- Modify: `config.json` (`page_url`), add `README.md` (short: what it is, how to change sedi/exclusions, how to set the secrets)

Workflow:
- Triggers: `schedule:` two crons `"0 5 * * 1-6"` and `"0 6 * * 1-6"`, plus `workflow_dispatch`. The message must arrive at 07:00 Rome time all year (user's choice, 2026-12-14). First job step is a gate: read `TZ=Europe/Rome date +%z`; if `github.event.schedule` is `"0 5 * * 1-6"` and the offset is `+0100` (winter), or it is `"0 6 * * 1-6"` and the offset is `+0200` (summer), skip the rest of the job (set an output and condition later steps on it). Manual runs always proceed. Gating on the cron string, not the current hour, keeps a late-started run from being skipped.
- Permissions: `contents: write`, `pages: write`, `id-token: write`. `concurrency: daily`.
- Job steps: checkout → setup-python 3.11 → `pip install -r requirements.txt` → `python -m pytest -q` → `python -m betterkairos.build` → commit `data/morgagni.json` if changed (`git config user.name "github-actions[bot]"`, message `"Aggiorna dati <date>"`, push) → assemble `_site/` = `site/*` + `data/` → `actions/upload-pages-artifact` + `actions/deploy-pages` → `python -m betterkairos.telegram` with `TELEGRAM_TOKEN`/`TELEGRAM_CHAT_ID` from secrets.
- If the build step fails (Kairos unreachable), the job fails and nothing is published or sent; GitHub emails the owner.

Steps needing the user (do them together, one at a time):
- [ ] **Step 1:** User creates a GitHub account/repo (public), e.g. `betterkairos`. Add remote, push. (`gh` isn't installed; use the website + `git push`.)
- [ ] **Step 2:** User creates the bot with @BotFather → token. To get the chat id: user adds the bot to the friends' group (or writes to it privately), sends a message, then opens `https://api.telegram.org/bot<token>/getUpdates` and reads `chat.id`. User saves both as repo secrets `TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`.
- [ ] **Step 3:** User sets Settings → Pages → Source: "GitHub Actions". Set `page_url` in `config.json` to `https://<user>.github.io/<repo>/`, commit, push.
- [ ] **Step 4:** Run the workflow manually (Actions → daily → Run workflow). Expected: green run; this is also the first check that Kairos answers from GitHub's servers. If the build step fails with connection errors there, stop and report to the user (fallback options: run the job from the user's PC with Task Scheduler and push the data).
- [ ] **Step 5:** Verify: the page opens on a phone at `page_url` with today's data; the Telegram chat received the message; the repo has a new commit of `data/morgagni.json`; the repo contains no names/emails (`git grep -n "@" -- data/` → no output).
- [ ] **Step 6:** Commit workflow, README, config.
