---
name: nalo-invia
description: Invio reale via SMTP delle richieste GDPR di Nalo già confermate. Si avvia solo se l'utente la richiama esplicitamente con /nalo:nalo-invia.
disable-model-invocation: true
argument-hint: "[id-messaggio ...]"
---

# Nalo: invio via SMTP

Questa skill si avvia solo su richiesta esplicita dell'utente. Serve a inviare via SMTP le email già **confermate** con la skill `nalo`, cioè quelle con stato `pronto`. La CLI è `"${CLAUDE_PLUGIN_ROOT}/skills/nalo/scripts/nalo.py"`, da lanciare con l'interprete trovato come descritto nella skill `nalo` (`python3`, `py -3` o `python`).

## Passi

1. Elenca i messaggi pronti:
   ```
   PY "${CLAUDE_PLUGIN_ROOT}/skills/nalo/scripts/nalo.py" --json due
   ```
   Prendi le attività di tipo `invio_manuale`. Se l'utente ha indicato degli id ($ARGUMENTS), limita l'invio a quelli.
2. Controlla che l'SMTP sia configurato: `NALO_SMTP_HOST` e la password nel portachiavi o in `NALO_SMTP_PASSWORD` (vedi `${CLAUDE_PLUGIN_ROOT}/skills/nalo/references/email.md`). Non chiedere mai la password in chat e non scriverla in nessun file.
3. Ricorda all'utente destinatari e oggetti, poi dagli il comando da eseguire **nel suo terminale**:
   ```
   PY "<percorso>/nalo.py" send --smtp ID1 ID2 ...
   ```
   La CLI mostra di nuovo i destinatari e chiede di digitare `INVIA`. Da un terminale non interattivo, come il tuo, l'invio è rifiutato per scelta di sicurezza. Non provare ad aggirarlo: niente `yes |`, niente pseudo-terminali, niente pipe su stdin.
4. Dopo l'invio verifica con `--json status` che le pratiche risultino `inviata`, con la scadenza calcolata.

## Se l'utente non vuole configurare SMTP

Va bene così: apre i file `.eml` dal suo client di posta, li invia e poi registra ogni invio con `send --segna-inviato ID`.
