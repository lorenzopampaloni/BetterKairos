# Tutte le sedi Kairos — design

Data: 2026-12-17 · Dimensione: piccolo progetto · Approvato dall'utente il 2026-12-17

## Perché
Rendere il sito utile a tutti gli studenti UniFI, non solo a chi studia al Morgagni, così viene
usato di più. Il sito conta più del messaggio Telegram.

## Obiettivi
- Tutte le sedi Kairos (80) raggruppate in circa 25 luoghi con nomi leggibili.
- Un selettore del luogo in alto nella pagina.
- **Il link non cambia mai**: `https://lorenzopampaloni.github.io/BetterKairos/` continua ad aprire
  una pagina che funziona. Nome del repository, `page_url`, `?ref=telegram` e canonical restano.

## Non-obiettivi
- Telegram per gli altri luoghi: il messaggio resta solo per il Morgagni (80 sedi non ci stanno).
- Ricerca per nome dell'aula, mappe, indirizzi.

## Anti-obiettivi
- Mostrare come "aule" corridoi, atri, spazi catering.
- Un luogo che non risponde non deve far sparire gli altri, né apparire "tutto libero".
- Nomi o email presi da Kairos nei file pubblicati (come prima).

## Approcci per scaricare
1. Una richiesta per sede per giorno (480/giorno, ~1 MB l'una): scartato, la più pesante per Kairos.
2. Una sola richiesta per giorno con tutte le sedi (`sede[]`, 13 MB, 5 s): la più leggera, ma se
   fallisce sparisce tutto per quel giorno.
3. **Scelto: una richiesta per luogo per giorno** (`sede[]` con le sedi del luogo, ~170/giorno con
   1 s di pausa): un errore tocca solo quel luogo. Scelta mia, approvata.

## Come
- **Luoghi in `config.json`**, scritti una volta a mano partendo dai raggruppamenti di Kairos
  (`combo.php?sw=rooms_`, `elenco_raggruppamenti`): `slug` stabile (nostro, usato nell'indirizzo),
  nome, sedi Kairos (codice + nome della sezione). Fusioni: Edificio D6 (43) → Novoli;
  Careggi Margherita / Odontostomatologia → Careggi. Morgagni include Ex-Farmacologia (100).
  Esclusi "_ Dismesse". Sedi nuove in Kairos non in config: ignorate (un avviso nel log).
- **Non-aule**: escluse le aule di tipo Kairos `17` (aree, atri, catering, ballatoi), più
  `exclude_rooms` per nome come eccezione manuale.
- **File**: `data/<slug>.json` per luogo (stesso formato di oggi, JSON compatto) e
  `data/index.json` (generato il, elenco luoghi con slug e nome). Morgagni resta `data/morgagni.json`.
  Se Kairos non risponde per nessun luogo, si tengono i dati precedenti.
- **Pagina**: selettore del luogo in alto. All'apertura: `?sede=<slug>` se c'è, altrimenti l'ultimo
  scelto (localStorage), altrimenti Morgagni. Cambiando luogo si aggiorna l'indirizzo
  (`history.replaceState`), si ricorda la scelta e si carica il file di quel luogo.
  Titolo: "BetterKairos — Aule libere UniFI".
- **Workflow**: salva tutta `data/`; il controllo dell'ora legge `data/index.json`.
- **Telegram**: invariato, legge `data/morgagni.json`.

## Lasciato a chi costruisce
Nomi leggibili dei luoghi piccoli, ordine nel selettore, stile del selettore.
