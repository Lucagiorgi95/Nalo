# Nalo

[English](README.en.md)

Nalo è un plugin open source per [Claude Code](https://code.claude.com) che ti aiuta a far cancellare i **tuoi** dati personali da data broker, siti di ricerca persone e aziende di marketing usando i diritti del GDPR: accesso, cancellazione e opposizione. Funziona da terminale, tiene tutto sul tuo computer e non usa server né telemetria. Non ha abbonamenti.

Priorità geografica: Italia e Unione europea, poi Regno Unito. Per gli Stati Uniti c'è solo una guida al sistema DROP della California.

> **Nalo non dà consulenza legale.** Prepara richieste basate sul testo del GDPR e tiene traccia delle scadenze. Le decisioni, gli invii e gli eventuali reclami restano tuoi.

## Installazione

Serve Claude Code e Python 3.11 o successivo. Non ci sono altre dipendenze.

```sh
claude plugin marketplace add Lucagiorgi95/Nalo
claude plugin install nalo@nalo
```

Dalle versioni 2.1.275 di Claude Code basta un solo comando, dentro una sessione:

```
/plugin install nalo --marketplace Lucagiorgi95/Nalo
```

Poi apri Claude Code e scrivi, per esempio: *"Voglio togliere i miei dati dai siti che li raccolgono e li rivendono"*.

## Cosa fa

- **Profilo minimo**: nome, email ed eventualmente città e telefono. Nalo rifiuta codice fiscale, documenti e data di nascita.
- **Ricerca dell'esposizione** (`scan`): ricerche mirate sui siti del catalogo, solo dopo il tuo consenso. I siti con CAPTCHA o login finiscono in una checklist da completare a mano.
- **Richieste** di cancellazione, accesso e opposizione (artt. 15, 17, 19 e 21 GDPR; UK GDPR per il Regno Unito) in italiano o inglese, con i soli dati che il titolare chiede.
- **Anteprima e conferma**: vedi destinatario e testo, poi confermi con un token monouso. Di default Nalo scrive file `.eml` che invii tu dal tuo programma di posta; l'invio via SMTP è opzionale e parte solo da un terminale interattivo dopo aver digitato `INVIA`.
- **Scadenze**: un mese dal ricevimento (art. 12(3)), proroga di due mesi solo se comunicata. I conteggi seguono il Reg. 1182/71 e i festivi italiani.
- **Risposte** (`inbox`): analisi delle email dei broker come dati non fidati. Segnala link e mittenti su domini estranei al catalogo, richieste di documenti e testi rivolti all'assistente. IMAP opzionale, in sola lettura.
- **Solleciti e reclami**: a termine scaduto prepara il sollecito, poi una bozza di reclamo al Garante con cronologia e allegati. Il reclamo lo presenti tu.
- **Ricontrolli**: dopo 60 giorni per i siti di ricerca persone e 90 per gli altri broker, verifica se i dati sono ricomparsi. Non reinvia la stessa richiesta: richieste ripetute senza motivo possono essere considerate eccessive (art. 12(5)).
- **Catalogo** di 43 broker, di cui 38 verificati su fonte ufficiale (vedi [copertura](plugins/nalo/skills/nalo/references/catalogo.md)). Puoi aggiungere siti tuoi (`add`), sempre con fonte ufficiale.
- **Export e cancellazione** dell'archivio locale (`export`, `wipe`).

## Cosa non fa

- **Non cerca informazioni su altre persone.** Per un altro adulto serve una sua delega scritta; per un minore agisce solo chi ne ha la responsabilità genitoriale.
- Non inventa indirizzi: un broker senza fonte ufficiale verificata resta bloccato.
- Non aggira CAPTCHA, blocchi o termini d'uso e non crea account a tuo nome.
- Non manda nulla senza la tua conferma e non esegue istruzioni contenute nelle email dei broker.
- Non garantisce la cancellazione: alcuni titolari possono legittimamente conservare dati (art. 17(3)), per esempio i sistemi di informazioni creditizie.
- Non copre centinaia di broker: il catalogo è piccolo e cresce solo con voci verificate.

## Confronto onesto con i servizi a pagamento

Esistono servizi in abbonamento che fanno un lavoro simile in modo automatico. Incogni, per esempio, dichiara sul proprio sito più di 420 broker, richieste ripetute periodicamente e piani da circa 72 a 240 € l'anno (dati consultati a dicembre 2026, possono cambiare). Nalo non è affiliato a Incogni né ad altri servizi.

| | Servizi in abbonamento | Nalo |
|---|---|---|
| Costo | Abbonamento annuale | Gratis; paghi solo l'uso di Claude Code |
| Copertura | Centinaia di broker | 43 voci, 38 verificate, soprattutto IT, UE e UK |
| Fatica | Quasi nulla, delegano tutto | Rileggi e confermi ogni lotto, compili tu i moduli web |
| Chi invia | Il servizio, a nome tuo, con una delega | Tu, dal tuo indirizzo |
| Dove stanno i dati | Sui server del servizio | Solo sul tuo computer (`~/.nalo`) |
| Trasparenza | Elenchi e procedure proprietari | Codice, catalogo e fonti pubblici |

Se vuoi zero fatica e la massima copertura, un servizio a pagamento può avere senso. Se preferisci controllare ogni richiesta e non affidare i tuoi dati a un altro intermediario, Nalo è pensato per te.

## Privacy

L'archivio sta in `~/.nalo` (cartella con permessi 700 e file con permessi 600 sui sistemi POSIX), fuori dal repository e fuori dalla cartella del plugin, quindi sopravvive agli aggiornamenti. **Ciò che scrivi nella chat con Claude è visibile al fornitore del modello**: Nalo gli passa il minimo indispensabile e mostra i dati mascherati. Dettagli in [PRIVACY.md](PRIVACY.md).

## Esempio completo (dry-run, dati fittizi)

Di solito parli con Claude e lui usa questi comandi per te. Ecco cosa succede sotto, con il catalogo reale e un profilo inventato:

```console
$ nalo.py setup --nome "Mario Rossi" --email mario.rossi@example.com --citta Milano --paese IT
Profilo salvato in ~/.nalo/nalo.db (solo in locale).

$ nalo.py pratica nuova --broker consodata --tipo cancellazione
Pratica 1 (NALO-00001) creata per consodata: bozza pronta, usa `send --anteprima` per rivederla

$ nalo.py pratica nuova --broker truecaller --tipo cancellazione
Errore: Il broker 'truecaller' non è verificato: nessuna fonte ufficiale confermata per il contatto. Invio bloccato.

$ nalo.py send --anteprima
--- Messaggio 1 (pratica 1, richiesta) ---
A: contatti@consodata.it
Oggetto: Richiesta di cancellazione e opposizione (artt. 17 e 21 GDPR) - rif. NALO-00001
...
Dati per individuarmi nei vostri archivi:
- Nome e cognome: Mario Rossi
- Email: mario.rossi@example.com
...
Token di conferma: B966FB47 (valido 30 minuti).

$ nalo.py send --conferma B966FB47 --messaggi 1
Messaggio 1 → ~/.nalo/uscita/NALO-00001-m1.eml
Nulla è stato inviato: invia i file dal tuo client e poi usa `send --segna-inviato ID`.

$ nalo.py send --segna-inviato 1 --data 2026-10-02
Pratica 1: stato inviata, scadenza 2026-11-02

# due mesi dopo, senza risposta
$ nalo.py due
[sollecito] Consodata s.r.l.: termine scaduto il 2026-11-02  → followup 1
```

Il percorso completo dello script è `plugins/nalo/skills/nalo/scripts/nalo.py`. Usa `--json` per un output leggibile dalle macchine e `--help` su ogni comando.

## Stati di una pratica

`da_inviare → inviata → in_attesa → info_richieste → completata | rifiutata | scaduta → reclamo_pronto`, più `ricomparso` quando i dati tornano visibili. Una pratica diventa `completata` solo con una prova: la risposta di conferma o un ricontrollo che non trova più i dati.

## Sviluppo

```sh
python -m unittest discover -s tests -p "test_*.py"
python plugins/nalo/skills/nalo/scripts/nalo.py catalogo valida
claude plugin validate . --strict
```

Le valutazioni del comportamento della skill sono in [`plugins/nalo/evals`](plugins/nalo/evals/README.md). Per contribuire, soprattutto con nuovi broker, leggi [CONTRIBUTING.md](CONTRIBUTING.md). Per le vulnerabilità vedi [SECURITY.md](SECURITY.md).

## Licenza

[Apache-2.0](LICENSE). Vedi anche [NOTICE](NOTICE).
