# Lume: cataloghi da canali, versione locale

## Revisione Veezie del 09/11/2026

Analisi non ufficiale. Non affiliato a Veezie.st né da esso approvato. I marchi appartengono ai loro proprietari.

Il riferimento visivo è l'app ospite Veezie, con schermate desktop e telefono già catturate in `reference-parity/screens`. Per il player il riferimento verificato è l'overlay Windows reso in Edge a 1440×900 con un titolo di prova. La versione Google/Android TV di Veezie resta da osservare con il telecomando reale.

Manteniamo il fondo #131212, le superfici #1f1f1f e #303030, l'accento #ff9800 e il font Mulish nelle viste del catalogo. Il dettaglio desktop usa il fondale misurato fino a 575 px e lascia la trama in una colonna leggibile. Il player adotta la tipografia di sistema, la progressione #ff6800 su una traccia di 3 px, i pulsanti centrali 56/72 px con distanza 48 px e la locandina 84×122 px. Su telefono le misure si riducono e le aree tattili restano almeno 44 px sui comandi del player. Impostazioni e sorgenti appaiono in pannelli centrati sul video.

Su TV le frecce verticali del player muovono il focus per fasce, fra testata, comandi centrali e timeline. Sinistra/destra regolano il seek quando il video ha il focus e navigano fra i pulsanti quando i comandi sono selezionati. Il ritorno dal menu laterale ripristina il controllo della pagina quando è ancora visibile. Indietro chiude prima regolazione o pannello, poi il player. I tasti multimediali mantengono l'azione diretta. La verifica usa tastiera in modalità TV a 720p e 1080p. Motore di riproduzione, avanzamento e recupero sorgenti restano quelli di Lume.

## Estensione telefono e Android/Google TV

Correzione player TV dalla foto del dispositivo: la barra comandi diventa un overlay sul video, senza fascia riservata in basso. Durante la riproduzione scompare dopo3secondi di inattività; pausa/fine video la mantengono visibile. Telecomando, mouse o tocco la richiamano. Su TV, OK o freccia giù con barra nascosta mostrano i comandi e portano il focus a Play senza interrompere il film. Il focus viene riportato al video prima di nascondere i comandi. Nessuna variazione alle sorgenti o all'avanzamento.

La versione online mantiene Mulish, palette scura, rail e locandine esistenti. Su telefono: installazione PWA, safe area, comandi da almeno44px. Su TV: modalità esplicita, focus bianco/arancione leggibile a distanza, spostamento geometrico con frecce, OK per attivare, Indietro per chiudere player/dettagli. Il launcher Android espone Lume senza sostituire il launcher di sistema. Riferimento visivo resta la UI già misurata e verificata, nessuna nuova direzione grafica.

Vercel ospita interfaccia e API stateless: preferiti, profili e progressi risiedono nel browser del dispositivo e viaggiano nella singola richiesta autenticata. Nessun disco server condiviso tra utenti; niente sincronizzazione automatica tra dispositivi. Un codice privato protegge API e video. MPV, cartelle Windows e download in background rimangono nella versione PC e vengono dichiarati indisponibili online. Il player usa richieste HLS separate in streaming; il funzionamento effettivo da un datacenter va verificato contro le sorgenti.

## Revisione richiesta: parità visiva e funzionale

Il 02/11/2026 Gabriele chiede esplicitamente grafica e funzionalità identiche a Veezie senza pubblicità. La UI precedente, con topbar persistente e catalogo unico, non soddisfa questa richiesta. Riferimenti aggiornati catturati dall'app pubblica ospite in reference-parity/screens; inventario distinto tra osservato, statico e non provato in PARITA.md. Le indicazioni seguenti prevalgono sulla prima specifica sottostante.

Riprodurre: rail di60px con gruppo logo/navigazione centrato verticalmente, voci Cerca/Home/Esplora/Watchlists/Canali/Impostazioni; niente topbar permanente sulla home. Hero a tutta larghezza alto circa440px con backdrop panoramico e sfumature verso fondo e testo, pulsanti bianchi/grigi e puntini del carosello. Contenuto a x75px e titoli sezioni20px peso500. File orizzontali di locandine, numeri delineati nella Top10, tessere piattaforme larghe160px alte85px. Ricerca in schermata dedicata. Esplora con tab Film/Serie, categorie e filtri. Impostazioni con gruppi arancioni e righe larghe su fondo #1f1f1f, titolo20px e spiegazione14px, selettore a destra. Watchlists e Visti con tab Film/Serie, selezione multipla e rimozione; stati vuoti coerenti. Dettaglio a pagina ampia con backdrop, metadati, cast, stagioni/episodi, sorgenti e azioni. Player con controlli propri, tracce, sottotitoli e cambio episodio, preservando HLS funzionante.

Font: usare Mulish open source da fonte indipendente e licenza OFL se reperibile; non copiare il file Muli distribuito da Veezie. Identità Lume autonoma: non viene copiato il logo Veezie né simulata l'affiliazione; nomi piattaforme in testo se non è disponibile un asset utilizzabile. Le risorse visive dei titoli vengono richieste ai canali a runtime, non incorporate nella distribuzione. I dati dei cataloghi cambiano: somiglianza valutata su misure, gerarchia e componenti, non sull'identità di un poster in un dato giorno.

Tutti i controlli mostrati devono eseguire una funzione reale. Servizi Trakt/Real-Debrid/TorBox/account cloud richiedono credenziali o backend proprio: non usare token dell'originale né pulsanti che fingono una connessione. Nessuna barriera pubblicitaria o modulo ads. Parità completa dichiarabile solo per le righe effettivamente verificate; integrazioni esterne non configurate restano esplicite nella matrice di verifica.

Il riferimento esplicito è Veezie.st: screenshot e misure in ../../docs/brand/app.veezie.st. Questa specifica precede l'implementazione dell'app vera e sostituisce l'obiettivo limitato della prova di stile.

Azioni principali: importare la lista di canali indicata dall'utente, cercare un titolo nei canali, scegliere un risultato e una sorgente, riprodurre nell'app. Mostrare lo stato effettivo di ogni canale e le cause dei fallimenti. Nessun finto catalogo e nessun successo simulato.

Stile: fondo #131212, superfici #1f1f1f e #303030, bianco principale, testo secondario #aaaaaa, arancione #ff9800, pulsante principale bianco. Segoe UI locale con gerarchie 14/17/20/32px, titoli di film resi come testo; evitare la grande intestazione serif della prima prova perché non è la tipografia UI Veezie. Rail laterale 60px, sottolineatura arancione della voce attiva. File di locandine 2:3 e dettagli con backdrop. Le immagini remote appartengono alle fonti e non sono incorporate nella distribuzione.

Desktop: rail fisso, ricerca visibile in alto, hero derivato da contenuti reali, catalogo con griglia densa e sezioni per canale. Canali in pannello con importazione lista, aggiunta manuale, aggiornamento e diagnosi individuale. Dettaglio titolo in dialogo con sorgenti/episodi selezionabili. Player sopra il dettaglio. Preferiti e avanzamento persistenti.

Mobile 390px: rail ridotto e area contenuti fluida, ricerca e controlli da 44px, griglia di due colonne, dialoghi a larghezza disponibile; nessuna eccedenza del documento. Focus visibile e Escape per chiudere; reduced motion rispettato.

Identità indipendente Lume, senza logo Veezie né sorgenti copiati. La misura di riferimento è analisi non ufficiale. Token normalizzati dalla precedente estrazione; risorse e gerarchie si adattano ai cataloghi veri.

Tecnologia iniziale: server Python locale su loopback, renderer HTML/CSS/JS locale, player HTML5 con HLS.js se disponibile; fallback al MPV già installato sul PC per codec/sorgenti compatibili. Nessuna pagina di host incorporata e nessun SDK pubblicitario. L'assenza di annunci nel video stesso non è garantibile.

## Revisione del 5 novembre 2026

La Home conserva il rail da 60 px (275 px aperto) e il fondale a tutta larghezza. Le file hanno scorrimento orizzontale a tocco e frecce ai bordi su desktop. I puntini del carosello sono raggiungibili con la tastiera e il carosello aspetta finché l’utente ha il focus sui suoi comandi. «Più info» apre la scheda. «Riproduci» avvia un film o porta agli episodi della serie.

La lente apre la scelta Film/Serie TV in una schermata sovrapposta. Dopo la scelta si apre la ricerca a tutto schermo, con intestazione da 17 px, campi alti 54 px e azioni Cerca/Pulisci. Indietro recupera la vista di partenza. I risultati provengono dai canali Lume, filtrati per tipo e anno. Si mantengono Mulish, fondo #131212, superficie #1f1f1f, superficie elevata #303030, bianco e accento #ff9800.

La scheda distingue l’avvio automatico dalla lista host. Per le serie si sceglie una stagione quando i dati la identificano, poi un episodio. Il player riusa il resolver, conserva il contesto dell’episodio quando si cambia host e mostra i comandi sopra il film. Su telefono i controlli principali mantengono un’area di tocco di almeno 44 px.

Analisi non ufficiale di Veezie. Riferimenti osservati nel browser: home e ricerca pubbliche su app.veezie.st/new/ (REA ev_ac0d7b0bc844a442ecd095568f74cd19db349c25df679294af2b23b03cd38c68 e ev_dacceb9e83eb3d4ef03e6013f89c76407817d1d8918f346cc346d7b731d201ed), catture desktop e mobile in reference-parity/screens. Pacchetto Windows 1.0.18 riesaminato con REA (ev_c9a96ef0735dbd41ecc84739d94c62c51a81546dc5cad07bdc3f78d7adfa2d10, copertura statica parziale). La scheda e il flusso Episodi/Host si basano sul template pubblico e sulla documentazione Veezie. I cataloghi e il motore di riproduzione sono quelli di Lume.

## Player a schermo intero

Riferimento per questa revisione: overlay Windows di Veezie 1.0.18 (player-overlay.html del pacchetto analizzato da REA, evidenza ev_c9a96ef0735dbd41ecc84739d94c62c51a81546dc5cad07bdc3f78d7adfa2d10). L’analisi statica mostra titolo e host sopra il video, controlli circolari centrali per pausa e salto di dieci secondi, locandina e timeline arancione #ff6800 in basso. Lume ricostruisce questa gerarchia con icone proprie, testo Mulish bianco e gradienti neri. Le icone sono SVG su griglia 24×24, con pausa a due barre e il numero 10 centrato nelle frecce. Le icone di audio e schermo intero cambiano con lo stato. Le opzioni di audio, sottotitoli, qualità e velocità si aprono dall’ingranaggio e si chiudono con un clic o un tocco all’esterno. Comandi da almeno 44 px su telefono e riapparizione al tocco, al mouse o al telecomando.

All’avvio di un film o di un episodio Lume richiede lo schermo intero con il clic dell’utente. Se il dispositivo lo impedisce, il player occupa la finestra. Indietro dal player ripristina la pagina. La pagina sottostante è bloccata finché il player è aperto, così il film occupa anche lo spazio della barra di scorrimento. La prova visiva usa un video sintetico e le misure del pacchetto, senza risorse Veezie incorporate.

## Navigazione con il telecomando

Riferimento di verifica: ciao.mp4 in Download, 79 secondi. La registrazione mostra lo spostamento del contenuto al focus del menu laterale e l’apertura della tastiera appena si entra in ricerca. In modalità TV il menu si espande sopra la pagina senza riposizionarla. Le frecce scelgono un controllo nella riga o colonna, seguono le locandine nelle file e mantengono il focus dentro le finestre aperte.

OK attiva i pulsanti o entra nella regolazione di un cursore o di un selettore. In regolazione, sinistra e destra cambiano il valore e OK o Indietro confermano. Su e giù escono dalla regolazione e spostano il focus. La timeline salta di dieci secondi, il volume del 5%. La tastiera si apre quando si conferma un campo. Nell’APK TV il player occupa l’area immersiva della WebView e mantiene i comandi di Lume.

Nel recupero da un errore di decodifica, il player TV nasconde il segnaposto nativo finché non torna disponibile un fotogramma. Se il recupero fallisce, rende di nuovo raggiungibili i comandi e la scelta della sorgente.
