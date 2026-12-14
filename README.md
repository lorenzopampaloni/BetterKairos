# Aule libere al Morgagni

Ogni mattina (lun–sab, alle 7:00) scarica da [Kairos](https://kairos.unifi.it/agendaweb/) le
prenotazioni delle aule del Centro Didattico Morgagni, calcola le aule libere della settimana,
aggiorna la pagina web e manda su Telegram quelle libere oggi.

Kairos dice solo cosa è prenotato: un'aula "libera" potrebbe comunque essere chiusa.

## Come cambiare cosa viene mostrato

Tutto è in `config.json`:

- `sedi`: codici Kairos delle sedi e nome da mostrare (Morgagni: 93, 96, 97, 99).
- `open` / `close`: orario considerato.
- `min_free_minutes`: finestre libere più corte non vengono mostrate.
- `exclude_rooms`: nomi delle aule da non mostrare (maiuscole/minuscole indifferenti).
- `page_url`: indirizzo della pagina, usato nel messaggio Telegram.

## Impostazioni su GitHub

- Settings → Pages → Source: **GitHub Actions**.
- Settings → Secrets and variables → Actions → New repository secret:
  - `TELEGRAM_TOKEN`: il token dato da @BotFather.
  - `TELEGRAM_CHAT_ID`: la chat (tua o del gruppo) dove mandare il messaggio.
- Per provarlo subito: Actions → daily → Run workflow.

## In locale

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m pytest
.venv/Scripts/python -m betterkairos.build      # scrive data/morgagni.json
```

I file pubblicati contengono solo aule e orari: nessun nome o email presi da Kairos.
