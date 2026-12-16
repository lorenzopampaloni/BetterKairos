# BetterKairos

Ogni mattina (lun–sab, alle 7:00) scarica da [Kairos](https://kairos.unifi.it/agendaweb/) le
prenotazioni delle aule di tutte le sedi UniFI, calcola le aule libere della settimana,
aggiorna la pagina web e manda su Telegram quelle libere oggi al Morgagni.

Kairos dice solo cosa è prenotato: un'aula "libera" potrebbe comunque essere chiusa.

## Come cambiare cosa viene mostrato

Tutto è in `config.json`:

- `places`: i luoghi del selettore. `slug` finisce nell'indirizzo (`?sede=novoli`) e nel nome
  del file `data/<slug>.json`: **non cambiarlo**, i link condivisi smetterebbero di funzionare.
  `sedi`: codici Kairos (da `https://kairos.unifi.it/agendaweb/combo.php?sw=rooms_`, variabile
  `elenco_sedi`) e nome della sezione. Una sede nuova su Kairos va aggiunta qui a mano.
- `telegram_place`: il luogo del messaggio Telegram.
- `open` / `close`: orario considerato.
- `min_free_minutes`: finestre libere più corte non vengono mostrate.
- `exclude_rooms`: nomi delle aule da non mostrare (maiuscole/minuscole indifferenti).
- `exclude_types`: tipi di spazio Kairos da non mostrare (`17` = aree, atri, spazi catering).
- `page_url`: indirizzo della pagina, usato nel messaggio Telegram.

## Impostazioni su GitHub

- Settings → Pages → Source: **GitHub Actions**.
- Settings → Secrets and variables → Actions → New repository secret:
  - `TELEGRAM_TOKEN`: il token dato da @BotFather.
  - `TELEGRAM_CHAT_ID`: la chat (tua o del gruppo) dove mandare il messaggio.
- Per provarlo subito: Actions → daily → Run workflow. Spunta "Aggiorna anche se i dati di oggi
  ci sono già" per forzarlo; togli "Manda il messaggio Telegram" per non disturbare il gruppo.

## Avvio puntuale alle 7 (cron-job.org)

I giri programmati di GitHub possono partire con ore di ritardo, quindi l'avvio principale
arriva da fuori. Gli orari di GitHub restano come riserva: il controllo all'inizio del
workflow fa aggiornare una sola volta al giorno, e manda il messaggio solo fino alle 10.

1. GitHub → Settings (del profilo) → Developer settings → Personal access tokens →
   Fine-grained tokens → Generate new token.
   - Repository access: *Only select repositories* → `BetterKairos`.
   - Permissions → Repository permissions → **Actions: Read and write** (nient'altro).
   - Scadenza: la più lunga possibile. **Segnati la data**: quando scade l'avvio delle 7 si
     ferma senza avvisare e restano solo gli orari di riserva di GitHub.
2. [cron-job.org](https://cron-job.org) → crea un account → Create cronjob:
   - URL: `https://api.github.com/repos/lorenzopampaloni/BetterKairos/actions/workflows/daily.yml/dispatches`
   - Orario: personalizzato, 07:00, lunedì–sabato, fuso orario Europe/Rome.
   - Advanced → Request method **POST**; Headers:
     `Authorization: Bearer <il token>`, `Accept: application/vnd.github+json`,
     `X-GitHub-Api-Version: 2022-11-28`; Request body: `{"ref":"master"}`.
   - "Test run": deve rispondere 204. Il messaggio Telegram parte solo tra le 06:50 e le 10.

## In locale

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt
.venv/Scripts/python -m pytest
.venv/Scripts/python -m betterkairos.build      # scrive data/<luogo>.json e data/index.json
```

I file pubblicati contengono solo aule e orari: nessun nome o email presi da Kairos.
