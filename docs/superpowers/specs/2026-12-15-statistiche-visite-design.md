# Statistiche visite — design

Data: 2026-12-15 · Dimensione: piccola modifica

## Perché
Capire se e quanto la pagina viene usata (da me e dagli amici del gruppo Telegram).

## Obiettivi
- Contare visite e visitatori unici per giorno, con dispositivo e provenienza.
- Distinguere chi arriva dal messaggio Telegram del mattino.

## Non-obiettivi
- Clic dentro la pagina (giorni, fasce orarie): non ora.
- Statistiche pubbliche: il pannello resta privato.

## Anti-obiettivi
- Cookie o dati personali che richiedano un banner di consenso.

## Approcci
1. Google Analytics — scartato: cookie, banner, contestato dal Garante.
2. Cloudflare Web Analytics — valido, ma richiede un account Cloudflare; nessun vantaggio qui.
3. **Scelto: GoatCounter** (gratuito non commerciale, senza cookie). Scelto dall'utente.

## Come
- `site/index.html`: script GoatCounter (`data-goatcounter="https://<codice>.goatcounter.com/count"`,
  `async src="//gc.zgo.at/count.js"`) e `<link rel="canonical" href="https://lorenzopampaloni.github.io/BetterKairos/">`
  — count.js usa il canonical come percorso, così `?ref=telegram` non crea una pagina separata; il
  `ref` viaggia a parte (`q`) e GoatCounter lo mostra come provenienza.
- Piè di pagina: "Le visite vengono contate in forma anonima, senza cookie."
- Messaggio Telegram: il link diventa `<page_url>?ref=telegram`.

## Account
- GoatCounter: `betterkairos` (https://betterkairos.goatcounter.com), creato dall'utente.
