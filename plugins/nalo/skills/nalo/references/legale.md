# Basi legali (UE e Italia)

> **Non è consulenza legale.** Sintesi operativa con citazioni testuali brevi
> dalle fonti ufficiali, lette il 5 e 6 dicembre 2026. In caso di dubbio vale il
> testo ufficiale. Per casi complessi rivolgiti a un professionista o al Garante.

## Fonti

| Fonte | URL |
|---|---|
| GDPR, Reg. (UE) 2016/679, testo italiano | https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:32016R0679 |
| GDPR, testo inglese | https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32016R0679 |
| Reg. (CEE, Euratom) 1182/71 sui termini | https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:31971R1182 |
| Garante: esercizio dei diritti | https://www.garanteprivacy.it/home/diritti/come-agire-per-tutelare-i-tuoi-dati-personali |
| Garante: reclamo | https://www.garanteprivacy.it/diritti/come-agire-per-tutelare-i-tuoi-dati-personali/reclamo |
| Garante: modello di reclamo (PDF) | https://www.garanteprivacy.it/garante/document?ID=9041366 |
| Garante: modello di reclamo (DOCX) | https://www.garanteprivacy.it/garante/document?ID=9041356 |
| EDPB, Linee guida 01/2022 sul diritto di accesso | https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-012022-data-subject-rights-right-access_en |

## Diritti usati da Nalo

| Articolo | Cosa dice (citazione dal testo italiano) | Uso in Nalo |
|---|---|---|
| 15, par. 1, lett. g) | "qualora i dati non siano raccolti presso l'interessato, tutte le informazioni disponibili sulla loro origine" | Ogni richiesta chiede la fonte dei dati |
| 17 | diritto alla cancellazione | Modello `cancellazione` |
| 17, par. 3 | eccezioni: a) "per l'esercizio del diritto alla libertà di espressione e di informazione"; b) "per l'adempimento di un obbligo legale..."; c) sanità pubblica; d) archiviazione, ricerca, statistica; e) "per l'accertamento, l'esercizio o la difesa di un diritto in sede giudiziaria" | Campo `limitazioni` del catalogo; vedi sotto |
| 19 | "Il titolare del trattamento comunica a ciascuno dei destinatari cui sono stati trasmessi i dati personali" le cancellazioni | Ogni richiesta chiede di avvisare i destinatari e di indicarli |
| 21, par. 1 | opposizione per motivi connessi alla situazione particolare | Motivo indicato nei modelli: nessun rapporto con il titolare |
| 21, par. 2 | marketing diretto: "l'interessato ha il diritto di opporsi in qualsiasi momento" | Nessuna motivazione necessaria |
| 21, par. 3 | dopo l'opposizione "i dati personali non sono più oggetto di trattamento per tali finalità" | |
| 12, par. 3 | risposta "al più tardi entro un mese dal ricevimento della richiesta stessa"; "Tale termine può essere prorogato di due mesi, se necessario"; il titolare "informa l'interessato di tale proroga, e dei motivi del ritardo, entro un mese dal ricevimento della richiesta" | `dates.scadenza_risposta`, `proroga_ammessa` |
| 12, par. 5 | "Se le richieste dell'interessato sono manifestamente infondate o eccessive" il titolare può addebitare un contributo o rifiutare | Nalo non ripete la stessa richiesta: a 60/90 giorni ricontrolla e basta |
| 12, par. 6 | se il titolare "nutra ragionevoli dubbi circa l'identità" può chiedere informazioni aggiuntive | Stato `info_richieste`: decide l'utente |
| 77 | l'interessato "ha il diritto di proporre reclamo a un'autorità di controllo" | `escalate` |

## Calcolo dei termini

Reg. 1182/71, art. 3, par. 2, lett. c): un termine in mesi scade nel giorno con la stessa data di quello da cui decorre. Se quel giorno manca nel mese finale, "the period shall end with the expiry of the last hour of the last day of that month". Art. 3, par. 4: se l'ultimo giorno è festivo, sabato o domenica, "the period shall end with the expiry of the last hour of the following working day".

Scelte di Nalo, tutte prudenti, cioè mai prima del termine legale:

- la decorrenza è la data di invio registrata;
- un mese dopo il 31 gennaio è il 28 o 29 febbraio;
- con la proroga si contano tre mesi dal ricevimento;
- si applicano i festivi nazionali italiani a tutti i titolari;
- quando il titolare chiede informazioni (art. 12, par. 6), il termine riparte dalla data in cui l'utente le fornisce. Il testo del GDPR non lo dice in modo esplicito. Lo UK GDPR (art. 12, par. 6, testo vigente su legislation.gov.uk) consente al titolare di "delay dealing with the request until the identity is confirmed". Le linee guida EDPB 01/2022 non sono state verificate su questo punto perché il PDF non era leggibile in automatico. Se il titolare chiede informazioni chiaramente superflue, segnala all'utente che può contestarlo.

## Quando la cancellazione non spetta (art. 17, par. 3)

Non promettere la cancellazione. Spiega il motivo e proponi l'alternativa:

| Caso | Esempio | Cosa proporre |
|---|---|---|
| Sistemi di informazioni creditizie (SIC) | CRIF, Experian Italia, CTC | Accesso (art. 15) per vedere i dati; rettifica se sono errati o non aggiornati. Secondo CRIF ed Experian, i dati corretti "si cancelleranno automaticamente" alla scadenza dei tempi del codice di condotta (fino a 60 mesi). Il testo del codice di condotta non è stato verificato. |
| Obbligo di legge | conservazione fiscale o contabile | Opposizione al marketing; limitazione del trattamento |
| Elenchi telefonici | PagineBianche, Das Örtliche | Il titolare rimanda all'operatore telefonico: chiedi all'operatore di non comparire in elenco |
| Attività giornalistica | articoli di stampa | Fuori dall'ambito di Nalo: non fare richieste automatiche. Il testo degli artt. 136-137 del Codice privacy non è stato verificato |
| Contenzioso | dati usati in una causa | Accesso e limitazione |

## Reclamo al Garante (art. 77)

Dalla pagina ufficiale del Garante:

- canali: PEC a `protocollo@pec.gpdp.it`, raccomandata A/R al Garante per la protezione dei dati personali, Piazza Venezia 11, 00187 Roma, oppure consegna a mano. Per il reclamo non sono indicati email ordinaria né modulo online;
- firma: digitale o autenticata. Con firma autografa va allegata "copia di un documento di riconoscimento dell'interessato/a in corso di validità". Il documento va all'autorità, mai al broker;
- costo: "La presentazione del reclamo è gratuita.";
- contenuto: nel modello ufficiale si indicano le "eventuali richieste già rivolte sulla questione al Titolare del trattamento". Per questo Nalo propone il reclamo solo dopo la richiesta e il sollecito, o dopo un rifiuto.

Un residente in Italia può rivolgersi al Garante anche per titolari di altri paesi UE. Per i titolari nel Regno Unito vedi `regno-unito.md`.

## Minimizzazione

- Nalo raccoglie solo nome, varianti, email, telefono e città, e manda a ogni titolare solo i campi elencati in `dati_richiesti`.
- Mai documento d'identità o codice fiscale di iniziativa. Se il titolare li chiede (art. 12, par. 6), fermati e chiedi all'utente se procedere. Suggerisci di oscurare i campi superflui (numero del documento, foto se non serve, codice fiscale) e di aggiungere una filigrana: "Copia per [titolare], solo per verifica identità, [data]".
