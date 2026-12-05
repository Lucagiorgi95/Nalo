# Changelog

Formato basato su [Keep a Changelog](https://keepachangelog.com/it/1.1.0/); versioni secondo [Semantic Versioning](https://semver.org/lang/it/).

## [Non rilasciato]

## [0.1.0] - non ancora pubblicata

### Aggiunto
- Plugin e marketplace `nalo` per Claude Code, con le skill `nalo` e `nalo-invia` (quest'ultima solo su richiesta esplicita).
- CLI Python (solo libreria standard, SQLite): `setup`, `scan`, `pratica`, `send`, `add`, `inbox`, `followup`, `escalate`, `recheck`, `due`, `status`, `export`, `wipe`, `catalogo`; output `--json`.
- Stati delle pratiche con transizioni controllate; `completata` solo con una prova.
- Scadenze art. 12(3) GDPR con proroga, Reg. 1182/71 e festivi italiani.
- Modelli di cancellazione, accesso, opposizione e sollecito in italiano e inglese; bozza di reclamo al Garante.
- Catalogo di 44 broker (30 verificati su fonte ufficiale) con schema JSON e copertura generata.
- Email in dry-run (`.eml`), SMTP opzionale solo da terminale interattivo, IMAP in sola lettura; password da variabile d'ambiente o portachiavi.
- Analisi delle risposte come dati non fidati: domini estranei, richieste di documenti, istruzioni rivolte all'assistente.
- 71 test unitari e 11 casi di valutazione con `claude plugin eval`.
- CI con test su Linux, Windows e macOS, validazione del plugin, controllo dei dati personali, Gitleaks, controllo mensile dei link.
