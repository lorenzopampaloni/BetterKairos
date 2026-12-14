# Aule libere Morgagni — design

Data: 2026-12-14 · Dimensione: piccolo progetto (uno script, una pagina, un'automazione)

## Perché

Kairos (kairos.unifi.it/agendaweb) mostra le occupazioni aula per aula: per trovare un'aula
libera dove studiare bisogna aprirle una a una. Vogliamo vedere subito quali aule del
Centro Didattico Morgagni sono libere e fino a che ora, da telefono, per me e i miei amici.

## Obiettivi

- Ogni mattina un messaggio Telegram (a me o a un gruppo di amici) con le aule libere di oggi al Morgagni.
- Una pagina web con la settimana corrente: aule libere per giorno, filtrabili per fascia oraria.
- Costo zero, nessun dominio, nessun server da tenere acceso.

## Non-obiettivi

- Altre sedi oltre al Morgagni (si potranno aggiungere da configurazione, non ora).
- Bot interattivo che risponde ai comandi (`/libere ...`): rimandato, userà gli stessi dati.
- Prenotare aule o sapere se un'aula è fisicamente aperta.

## Anti-obiettivi (sarebbe un fallimento anche se funziona)

- Pubblicare dati personali: le risposte di Kairos contengono nomi ed email di docenti e
  prenotanti. Nei file salvati e pubblicati finiscono solo aula, giorno, orari. Mai nomi o email.
- Martellare Kairos: niente richieste dal browser degli utenti; un solo scaricamento al
  giorno, con pausa tra le richieste.
- Dire "libera" quando non lo è: eventi annullati esclusi correttamente, e se lo scaricamento
  fallisce si dice che i dati non sono aggiornati, non si mostrano aule tutte libere.

## Fonte dati (verificato)

- `GET https://kairos.unifi.it/agendaweb/rooms_call.php?form-type=rooms&sede=<codice>&date=<GG-MM-AAAA>&_lang=it`
  → JSON pubblico, senza login. Chiavi usate:
  - `events[]`: `CodiceAula`, `NomeAula`, `CodiceSede`, `Giorno`, `from`, `to` (HH:MM:SS), `Annullato` ("0"/"1").
  - `all_rooms` / `table`: elenco aule della sede (anche quelle senza eventi).
- Con `sede=` vuota restituisce 0 eventi: serve una richiesta per sede per giorno.
- Sedi Morgagni (da `combo.php?sw=rooms_`, variabile `elenco_sedi` / `elenco_aule`):
  - `93` Piano Terra (16 spazi), `96` 1° Piano (19), `97` 2° Piano (24), `99` 3° Piano (3).
- Fascia oraria Kairos: 07:00–20:00, slot da 30 minuti; giorni lun–sab (`mask_week` 1111110).

## Approcci considerati

1. **App nativa** — scartata: installazione e pubblicazione sugli store, troppo per lo scopo.
2. **Bot Telegram interattivo** — rimandato: richiede qualcosa sempre acceso in ascolto
   (PC, Raspberry, o Cloudflare Workers).
3. **Scelto: GitHub Actions + pagina statica + messaggio Telegram push.** Tutto su GitHub,
   gratis. Scelto dall'utente il 2026-12-14.

## Come è fatto

### Scaricamento (Python, eseguito da GitHub Actions)

- Ogni mattina scarica i 6 giorni lavorativi a partire da oggi per le 4 sedi
  (≈ 24–28 richieste, 1 s di pausa tra una e l'altra, ritentativi brevi in caso di errore).
- Per ogni aula calcola gli intervalli liberi dentro l'orario di apertura, sottraendo gli
  eventi non annullati. Intervalli più corti di 30 minuti non vengono mostrati.
- Scrive `data/morgagni.json`: generato il, giorni → aule → {nome, piano, posti, occupato[], libero[]}.
  Solo orari, niente nomi di corsi/persone.
- Se una richiesta fallisce dopo i ritentativi, quel giorno/sede viene marcato "non disponibile"
  (non "tutto libero") e il job non sovrascrive i dati buoni con dati vuoti.

### Messaggio Telegram

- Inviato dallo stesso job dopo lo scaricamento, solo nei giorni lun–sab.
- Contenuto: le aule libere di oggi raggruppate per piano, ciascuna con le sue finestre libere
  (es. `Aula 205 · 23 posti — 08:00–11:00, 14:00–19:00`), in fondo il link alla pagina.
  Deve stare sotto i 4096 caratteri di Telegram (con 62 spazi ci sta; se no, si accorcia).
- Token del bot e chat id in GitHub Secrets (`TELEGRAM_TOKEN`, `TELEGRAM_CHAT_ID`), mai nel codice.

### Pagina web (GitHub Pages)

- HTML/JS statico che legge `data/morgagni.json`. Nessuna richiesta a Kairos dal browser.
- Si apre su oggi; schede per i giorni della settimana; filtro "libera tra le __ e le __";
  aule ordinate per durata libera; toccando un'aula si vede la sua giornata.
- Mostra quando i dati sono stati aggiornati; avvisa se sono più vecchi di un giorno.
- Ottimizzata per telefono, aggiungibile alla schermata home.

### Configurazione

Un file `config` (es. `config.json`) con: sedi da scaricare, orario di apertura, durata
minima, aule escluse. Esclusi di default: "AREA PIANO TERRA Ingresso centrale",
"Spazio catering PT DX/SX", "SPAZIO CATERING" (non sono aule).

## Vincoli

- Il repository deve essere **pubblico**: GitHub Pages gratis non funziona con repo privati.
  Va bene, perché nel repo ci sono solo orari delle aule.
- Il cron di GitHub è in UTC e può partire con qualche minuto di ritardo.
- Su repo pubblici i workflow programmati si disattivano dopo 60 giorni senza attività;
  il commit giornaliero dei dati di solito lo evita.
- Non verificato: che Kairos risponda dagli indirizzi IP di GitHub (testato solo dall'Italia).
  Primo controllo da fare alla prima esecuzione.

## Scelte mie (correggibili)

- Orario di apertura considerato: 08:00–20:00 (Kairos va dalle 07:00; l'edificio probabilmente apre alle 8).
- Messaggio alle 07:00 ora italiana tutto l'anno, lun–sab (confermato dall'utente; servono due cron UTC con controllo dell'ora legale).
- Le aule informatiche restano incluse (sono aule vere); si escludono da config se non accessibili.
- Durata minima di una finestra libera: 30 minuti.

## Lasciato a chi costruisce

- Struttura delle cartelle, nomi dei file, stile della pagina.
- Formato esatto del JSON, purché contenga quanto sopra.
- Come gestire l'ora (Europe/Rome) per oggi/domani e l'ora legale.

## Cosa serve dall'utente (al momento di costruire)

- Un account GitHub e un repository pubblico.
- Un bot Telegram creato con @BotFather (token) e il chat id di destinazione (te o un gruppo).
