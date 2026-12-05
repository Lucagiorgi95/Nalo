# Sicurezza / Security

## Segnalare una vulnerabilità

Non aprire una issue pubblica. Usa la [segnalazione privata di GitHub](https://github.com/Lucagiorgi95/Nalo/security/advisories/new) e indica versione, passi per riprodurre (con dati fittizi) e impatto. Risponderemo appena possibile.

*Please report vulnerabilities privately through [GitHub private vulnerability reporting](https://github.com/Lucagiorgi95/Nalo/security/advisories/new), not in a public issue.*

## Cosa ci interessa in particolare

- **Prompt injection** da email o pagine dei broker che porti la skill a eseguire comandi, aprire link fuori catalogo, inviare dati o saltare la conferma.
- Invio di messaggi **senza conferma**, o aggiramento del token monouso o del controllo del terminale interattivo per SMTP.
- **Fuga di dati**: archivio leggibile da altri utenti, dati personali nei log, nell'output non mascherato o nei file del repository.
- Voci del catalogo che portano a **domini non ufficiali** (typosquatting, phishing).
- Uso di Nalo per **cercare informazioni su altre persone**.

## Modello di minaccia in breve

| Rischio | Difesa |
|---|---|
| Email del broker con istruzioni per l'assistente | Contenuto trattato come dato non fidato; anomalie mostrate all'utente; nessuna istruzione eseguita |
| Link verso domini estranei | Si segue solo un link il cui dominio corrisponde al catalogo |
| Invio non voluto | Anteprima, token monouso legato al testo (SHA-256, 30 minuti), SMTP solo da TTY con la parola `INVIA` |
| Indirizzi inventati | Voci `verificato: false` bloccate; contatto e fonte devono stare sul dominio del titolare |
| Dati sensibili non necessari | Il profilo rifiuta codice fiscale, documenti e data di nascita; le richieste contengono solo i campi richiesti dal titolare |
| Accesso locale all'archivio | `~/.nalo` con permessi 700/600 sui sistemi POSIX; password SMTP/IMAP da variabile d'ambiente o portachiavi, mai su disco |

## Versioni supportate

Solo l'ultima versione pubblicata riceve correzioni di sicurezza.
