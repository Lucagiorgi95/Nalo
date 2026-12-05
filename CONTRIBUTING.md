# Contribuire

Grazie! Le regole sotto esistono perché Nalo scrive a titolari reali a nome di persone reali.

## Regole

1. **Mai dati personali** nel repository, nelle issue o nelle PR: né tuoi né di altri. Nei test usa solo dati fittizi e domini `example.com`, `example.org` o `example.net`. La CI controlla file e cronologia.
2. **Ogni broker richiede una fonte ufficiale** che hai aperto davvero: l'informativa privacy o la pagina dei diritti **sul dominio del titolare**. Il contatto (email o URL del modulo) deve comparire alla lettera in quella pagina. Niente indirizzi dedotti come `privacy@dominio` se non sono scritti, niente elenchi copiati da altri servizi o progetti.
3. Senza fonte verificabile la voce entra con `"verificato": false`, canale `manuale` e una nota sul motivo. Resta bloccata per l'invio.
4. Nessuna funzione che serva a cercare informazioni su altre persone, ad aggirare CAPTCHA o termini d'uso, o a inviare senza conferma.
5. Solo libreria standard di Python (3.11+) nel codice del plugin.

## Aggiungere o correggere un broker

1. Apri una issue con il modello "Nuovo broker" (fonte e citazione testuale) oppure una PR.
2. Modifica `plugins/nalo/skills/nalo/data/catalogo.json`: compila tutti i campi dello schema (`catalogo.schema.json`) e metti la data di oggi in `ultima_verifica`.
3. `dati_richiesti`: solo ciò che serve al titolare per trovarti. `nome` è sempre presente.
4. Se il contatto o il modulo stanno su un altro dominio del titolare, aggiungilo in `altri_domini` e spiega il legame in `note`.
5. Rigenera la copertura e verifica:
   ```sh
   python plugins/nalo/skills/nalo/scripts/nalo.py catalogo valida
   python plugins/nalo/skills/nalo/scripts/nalo.py catalogo copertura > plugins/nalo/skills/nalo/references/catalogo.md
   python -m unittest discover -s tests -p "test_*.py"
   ```
6. Nella PR incolla l'URL della fonte e la frase che contiene il contatto.

## Codice

- Test per ogni cambiamento di comportamento (`tests/`), eseguiti davvero prima della PR.
- Se cambi il comportamento della skill, aggiorna o aggiungi un caso in `plugins/nalo/evals/`.
- Aggiorna `CHANGELOG.md`.

Contribuendo accetti che il tuo contributo sia distribuito con licenza Apache-2.0.
