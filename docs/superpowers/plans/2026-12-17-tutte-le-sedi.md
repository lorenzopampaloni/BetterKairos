# Tutte le sedi Kairos — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Aule libere di tutti i luoghi Kairos, con un selettore del luogo in alto nella pagina.

**Architecture:** `config.json` elenca i luoghi (slug stabile, nome, sedi Kairos). Ogni mattina
una richiesta Kairos per luogo per giorno (`sede[]`). Per ogni luogo si scrive `data/<slug>.json`
(stesso formato di oggi), più `data/index.json`. La pagina sceglie il luogo da `?sede=`, da
localStorage, o Morgagni.

**Tech Stack:** Python 3.11 + requests + pytest; HTML/JS statico; GitHub Actions/Pages.

**Spec:** `docs/superpowers/specs/2026-12-17-tutte-le-sedi-design.md`

## Global Constraints
- L'indirizzo base `https://lorenzopampaloni.github.io/BetterKairos/` deve aprire una pagina funzionante; `page_url`, `?ref=telegram`, canonical invariati.
- Morgagni resta `data/morgagni.json` con slug `morgagni` (Telegram lo legge).
- Nei file pubblicati solo aule, posti, orari: mai nomi o email da Kairos.
- Aule Kairos di tipo `17` escluse; `exclude_rooms` resta come eccezione per nome.
- Una pausa di 1 s tra le richieste a Kairos.

## Review Focus
- Luogo che non risponde a Kairos: si tiene il file precedente di quel luogo, gli altri si aggiornano.
- `?sede=` sconosciuto o localStorage con uno slug sparito: si apre Morgagni, niente pagina vuota.
- `data/index.json` assente (primo giro dopo il rilascio): il controllo dell'ora aggiorna.
- Una sede del luogo che non ha più aule (tutte di tipo 17): la sezione non compare, il luogo sì.
- Cambio luogo mentre un caricamento è in corso: vince l'ultimo luogo scelto.

---

### Task 1: Kairos — più sedi per richiesta, filtro per tipo

**Files:** Modify `betterkairos/kairos.py`, `tests/test_kairos.py`

**Interfaces:**
- Produces: `Room(code: str, name: str, seats: int, sede: str)`;
  `parse_response(payload: dict, sedi: list[str], exclude: list[str], exclude_types: list[str]) -> tuple[list[Room], dict[str, list[tuple[int, int]]]]`
  (KairosError se nessuna aula delle sedi richieste); `fetch_day(sedi: list[str], day, session, attempts=3, pause=1.0) -> dict` con parametro `sede[]`.

- [ ] Test: `test_parse_keeps_rooms_of_all_requested_sedi` (fixture `kairos_96.json` + una seconda sede inventata nel payload: entrambe le sedi tornano, `room.sede` giusto); `test_parse_drops_excluded_types` (aula con `"type": "17"` assente); `test_fetch_day_sends_sede_list` (sessione finta: `params["sede[]"] == ["93", "96"]`). Aggiorna i test esistenti alla nuova firma.
- [ ] Esegui `.venv/Scripts/python -m pytest tests/test_kairos.py -q`: FAIL.
- [ ] Implementa; esegui: PASS. Commit.

### Task 2: Build per luogo + indice; workflow; Telegram

**Files:** Modify `betterkairos/build.py`, `betterkairos/telegram.py`, `config.json`, `.github/workflows/daily.yml`, `tests/test_build.py`, `tests/test_telegram.py`, `README.md`

**Interfaces:**
- Consumes: Task 1.
- Produces: `build_place(config: dict, place: dict, days: list[date], fetch: Callable[[list[str], date], dict], now: datetime) -> dict`
  (stesso formato di oggi: `generated_at, open, close, days[].floors[]`; un floor per sede del luogo che ha aule;
  se la richiesta fallisce, tutte le sedi del luogo `available: false`);
  `index_entry(place) -> {"slug", "name"}`; `data/index.json = {"generated_at", "places": [...]}`.
  Config: `places: [{slug, name, sedi: [{code, name}]}]`, `exclude_types: ["17"]`, `telegram_place: "morgagni"`.

- [ ] Test: `test_place_has_one_floor_per_sede_with_rooms`; `test_place_failure_marks_all_sedi_unavailable`; `test_sede_without_rooms_is_left_out`; `test_main_keeps_previous_file_of_failed_place` (tmp_path, un luogo fallisce: il suo file vecchio resta, l'altro è riscritto); `test_index_lists_places_in_config_order`.
- [ ] FAIL, implementa, PASS. `main()` scrive JSON compatto; esce 1 solo se tutti i luoghi falliscono.
- [ ] Config: luoghi generati dai raggruppamenti Kairos (25, nomi ripuliti a mano).
- [ ] Workflow: `git add data/`; gate su `data/index.json`. Telegram legge `data/<telegram_place>.json`.
- [ ] Prova reale in locale: `python -m betterkairos.build` → 25 file + indice, nessun nome/email nei file. Commit.

### Task 3: Pagina con selettore

**Files:** Modify `site/index.html`, `site/app.js`, `site/style.css`

**Interfaces:** Consumes `data/index.json`, `data/<slug>.json`.

- [ ] `<select id="place">` nell'intestazione; titolo "BetterKairos — Aule libere UniFI".
- [ ] `choosePlace(slugs)`: `?sede=` valido → localStorage `place` valido → `morgagni` → primo.
- [ ] Al cambio: `history.replaceState` con `?sede=<slug>`, salva in localStorage, carica il file; mantiene giorno e fascia se esistono; ignora risposte di caricamenti superati.
- [ ] Prova in browser locale (`python -m http.server` da una cartella con `site/` + `data/`): Morgagni di default, cambio luogo, `?sede=novoli`, `?sede=boh`. Commit.

### Task 4: Rilascio
- [ ] Push; avvio manuale con force e senza Telegram; controlla che la pagina pubblicata carichi Morgagni e Novoli.
