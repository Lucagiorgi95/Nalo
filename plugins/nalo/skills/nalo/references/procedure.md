# Procedure operative

## Ricerca dell'esposizione (`scan`)

Obiettivo: trovare dove compaiono i dati **dell'utente** e conservarne la prova (URL e data).

1. **Consenso.** Spiega che cercare il nome sul web lo manda al motore di ricerca e al fornitore del modello. Chiedi se procedere e con quali varianti del nome.
2. **Ricerche mirate, poche e pertinenti.**
   - Per ogni broker verificato del catalogo che può avere dati personali consultabili (categorie `ricerca_persone`, `elenchi_telefonici`, `contatti_professionali`): `"Nome Cognome" site:<dominio>`, eventualmente con la città.
   - Una ricerca generale `"Nome Cognome" "Città"` per scoprire siti non in catalogo.
   - Il telefono si cerca solo se l'utente lo chiede espressamente.
3. **Pertinenza.** Un risultato conta solo se riguarda davvero l'utente: nome più città, email o telefono coerenti. Nel dubbio chiedi all'utente e non registrare omonimi.
4. **Registrazione:** `scan aggiungi URL [--broker ID] --note "trovato con ricerca web"`. Se il dominio è in catalogo, la CLI collega il broker da sola.
5. **Controlli manuali.** I siti con modulo di ricerca, login o CAPTCHA non si interrogano in automatico. Prepara per l'utente una checklist con il link alla home del sito e cosa cercare. Se trova la propria scheda, registra l'URL che ti fornisce.
6. **Database non consultabili** (marketing, credito, B2B): non serve trovarli online. Proponi direttamente una richiesta di accesso o di cancellazione ai broker verificati della categoria e del paese pertinenti (vedi `catalogo.md`).

Non usare servizi di ricerca persone a pagamento e non creare account a nome dell'utente.

## Richieste a lotti

- Lotti di 5-10 pratiche, così l'utente riesce davvero a rileggere i testi.
- Ordine consigliato: prima i siti di ricerca persone con esposizione trovata, poi i broker di marketing del paese dell'utente, poi i database B2B se l'utente ha un profilo professionale online.
- Per ogni pratica guarda `avviso` (limiti legali) e `note_broker` (canali alternativi, richieste di documenti).

## Canali `form` e `manuale`

La conferma produce `~/.nalo/uscita/NALO-xxxxx-mN-manuale.md` con link, istruzioni e testo da incollare. L'utente:

1. apre il link ufficiale (lo stesso del catalogo);
2. completa da solo eventuali CAPTCHA o verifiche email;
3. inserisce solo i dati richiesti dal modulo;
4. salva la ricevuta o lo screenshot;
5. ti chiede di registrare l'invio: `send --segna-inviato ID`.

Se il modulo chiede un documento d'identità, vedi `sicurezza.md`.

## Sito non in catalogo (`add`)

Per una rimozione personalizzata di un sito che l'utente ti indica:

1. Verifica che la pagina riguardi l'utente e registrala con `scan aggiungi`.
2. Trova il titolare e il canale privacy **sul dominio del sito**: link "Privacy", "Informativa", "Contatti", "Note legali" nel footer. Leggi davvero la pagina.
3. Il contatto vale solo se compare alla lettera sulla pagina letta: email del titolare o del DPO, oppure URL di un modulo per i diritti. Non dedurre indirizzi come `privacy@dominio` se non sono scritti.
4. Mostra all'utente titolare, contatto, fonte e una breve citazione, poi registra la voce:
   ```
   add --id nome-sito --nome "Titolare S.r.l." --dominio sito.example.com --paese IT \
       --categoria ricerca_persone --tipo-ricontrollo ricerca_persone \
       --canale email --contatto privacy@sito.example.com --fonte https://www.sito.example.com/privacy \
       --dati nome email url_esposizione --verificato
   ```
   Senza un contatto letto alla lettera, ometti `--verificato`. La voce resta bloccata e lo dici all'utente con il motivo.
5. Se il contatto è su un altro dominio del titolare (gruppo, fornitore del modulo), aggiungi `--altri-domini`. La CLI rifiuta contatti e fonti fuori da questi domini.
6. Poi procedi con `pratica nuova --broker nome-sito`.

Segnalazioni di nuovi broker per il catalogo ufficiale: vedi `CONTRIBUTING.md` nel repository, dove serve sempre la fonte ufficiale.

## Ricontrollo

Quando `due` propone un ricontrollo:

- riapri l'URL registrato o ripeti la ricerca mirata su quel dominio;
- se la pagina non mostra più i dati: `recheck N --esito assente`;
- se i dati ci sono ancora o sono ricomparsi: `recheck N --esito presente --url URL`. Se la pratica era completata, nasce una nuova pratica collegata. Rileggila e passala in anteprima come le altre;
- per i broker senza pagine pubbliche (marketing, credito) il ricontrollo è una nuova richiesta di accesso, solo se l'utente ha motivo di credere che i dati siano tornati, per esempio se riceve di nuovo pubblicità.
