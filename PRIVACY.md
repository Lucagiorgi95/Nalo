# Privacy

Nalo non ha server e non raccoglie telemetria. Gli autori non ricevono alcun dato.

## Dove finiscono i tuoi dati

| Dove | Cosa | Chi lo vede |
|---|---|---|
| `~/.nalo/` sul tuo computer | Profilo, pratiche, messaggi, risposte, prove, reclami | Solo tu (permessi 700/600 su Linux e macOS; su Windows valgono i permessi del tuo profilo utente) |
| La chat con Claude | Ciò che scrivi e ciò che la skill mostra | **Il fornitore del modello** (Anthropic o chi gestisce il tuo accesso), secondo le sue condizioni |
| Ricerche web (`scan`) | Il tuo nome ed eventualmente la città | Il motore di ricerca usato da Claude; solo dopo il tuo consenso |
| Broker destinatari | I dati minimi della richiesta | Il titolare a cui scrivi, che li ha già |
| Il tuo provider email | Le richieste che invii | Come per qualsiasi tua email |

Per ridurre ciò che passa in chat, la CLI mostra i dati mascherati (`status`, `setup --mostra`) e la skill evita di ripetere dati personali che non servono.

## Cosa Nalo non chiede mai di iniziativa

Codice fiscale, documenti d'identità, data di nascita. Se un titolare li chiede legittimamente (art. 12(6) GDPR), la skill si ferma, te lo dice e ti suggerisce di oscurare i campi superflui e aggiungere una filigrana con data e destinatario.

## Password

Le credenziali SMTP e IMAP si leggono da variabili d'ambiente (`NALO_SMTP_PASSWORD`, `NALO_IMAP_PASSWORD`) o dal portachiavi del sistema. Nalo non le scrive mai su disco.

## Cancellare tutto

- `nalo.py export --out file.json` esporta i tuoi dati.
- `nalo.py wipe --conferma "CANCELLA TUTTO"` cancella l'intero archivio `~/.nalo`.
- Disinstallare il plugin **non** cancella `~/.nalo`: è voluto, così un aggiornamento non perde lo storico delle pratiche.
