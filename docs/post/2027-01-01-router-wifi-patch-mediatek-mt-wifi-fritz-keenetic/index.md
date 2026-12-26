---
title: "Router Wi-Fi: la patch c'è, ma non arriva"
date: 2027-01-01
math: false
excerpt: >-
    Il driver Wi-Fi proprietario di MediaTek lascia entrare chiunque in una rete
    WPA3 senza password, e alcune correzioni non arrivano mai nei firmware dei
    produttori. GL.iNet si fa bucare dal proprio cloud, FRITZ! scansiona il suo
    FRITZ!OS con l'IA e trova 5.000 segnalazioni, Keenetic aggiorna lo stesso
    driver MediaTek ogni poche settimane. Il problema non è il codice chiuso: è
    chi lo mantiene davvero.
---

> Lo stesso driver, due destini: colabrodo in un router, corretto in poche settimane in un altro. In breve:
>
> 📡 **SAEnguine**: nel driver Wi-Fi proprietario di MediaTek, `mt_wifi`, si entra in una rete **WPA3 senza password**, si ricavano le chiavi di sessione in **circa 10 secondi** e si riavvia il router con **due o tre pacchetti**.
>
> 🧩 Alcune correzioni MediaTek le ha già nei suoi sorgenti, ma **non arrivano nei firmware dei produttori**: la stessa catena degli SDK che ho descritto per le ONT.
>
> ☁️ **GL.iNet**: una falla nel cloud di gestione remota ha permesso di installare malware sui router collegati. La porta d'ingresso non era il firmware, era il servizio del produttore.
>
> 🤖 **FRITZ!** scansiona il suo FRITZ!OS con l'IA e trova **oltre 5.000 segnalazioni**. Scrive tutto il suo stack in casa, eppure le falle ci sono lo stesso, e su cosa corregge dice pochissimo.
>
> 🔄 **Keenetic** usa lo stesso driver MediaTek, ma **ha corretto la CVE-2026-79062 un mese prima del bollettino pubblico** e rilascia aggiornamenti circa ogni settimana.
>
> 🇪🇺 Con il **CRA** i router sono prodotti importanti di Classe I: supporto dichiarato, gestione delle vulnerabilità e segnalazione entro 24 ore di quelle sfruttate.

Due settimane fa ho scritto che [le ONT GPON e XGS-PON girano su kernel di dieci anni fa](/post/2026-12-15-ont-gpon-xgs-pon-firmware-kernel-obsoleti-peter-pon/), perché il software dipende da SDK proprietari che il produttore del chip non porta avanti e che il produttore del dispositivo non può aggiornare da solo.

Proprio in quei giorni è uscito SAEnguine, che mostra lo stesso meccanismo su un pezzo di software molto più esposto di un demone OMCI: **il driver Wi-Fi di un router**, raggiungibile da chiunque sia nel raggio del segnale. Nello stesso periodo GL.iNet ha dovuto gestire un'intrusione partita dal proprio cloud, e FRITZ! ha annunciato di aver passato il proprio sistema operativo al setaccio con l'IA.

Messi insieme, questi casi dicono una cosa precisa. Non che tutti i router proprietari siano insicuri: Keenetic dimostra il contrario. E nemmeno che basti scriversi lo stack in casa: FRITZ! lo fa, e le falle restano. Ma che **uno stack proprietario è sicuro solo quanto l'impegno di chi lo mantiene**, e che quando il codice passa di mano lungo la catena chip → SDK → produttore → firmware, le correzioni si perdono.

## SAEnguine: entrare in una rete WPA3 senza password

Il 12 dicembre 2026 Mohammed al-Ramadany ha pubblicato su oss-security[^oss_saenguine] una lista di vulnerabilità in `mt_wifi`, il driver proprietario con cui MediaTek gestisce la modalità access point dei suoi chip Wi-Fi. Il resoconto completo si chiama **SAEnguine**[^saenguine], dal nome di SAE, l'handshake di WPA3.

### Un driver che fa tutto da solo

Per capire perché è grave bisogna sapere come funziona di solito il Wi-Fi su un router Linux. Il lavoro è diviso in due:

- il **driver** sposta i pacchetti;
- **`hostapd`**, un programma open source che gira fuori dal kernel, gestisce gli accessi: autenticazione, handshake a 4 vie, SAE di WPA3, generazione delle chiavi.

`hostapd` esiste da vent'anni ed è stato analizzato da generazioni di ricercatori. `mt_wifi` invece fa tutto da sé, **dentro il kernel**: analizza ogni frame di gestione, esegue gli handshake WPA2 e WPA3, implementa WPS e genera le chiavi con un proprio generatore di numeri casuali. Il codice non è pubblico: le uniche copie consultabili sono finite in fork di OpenWrt di terze parti su GitHub, ed è su quelle che si basano i link al sorgente del resoconto.

Un bug in `hostapd` fa crashare un processo; un bug in `mt_wifi` è un bug nel kernel, raggiungibile da chiunque possa mandare un frame radio al router, prima di qualsiasi autenticazione.

### Cosa è stato trovato

Tutto quello che segue è stato provato via radio contro un GL.iNet Flint 2 (GL-MT6000) con firmware 4.11.4, l'ultima versione stabile al momento della pubblicazione, che contiene `mt_wifi` 7.6.7.1. L'attaccante non conosce la password.

| # | Problema | Effetto |
|---|---|---|
| 1 | Una richiesta di associazione con un **elemento WPS di 6 byte** viene accettata senza controllare i parametri di sicurezza, **anche con WPS disattivato** | primo passo per entrare senza password |
| 1b | Un'associazione rifiutata lascia tracce nel record della stazione: la successiva avvia un handshake con una **chiave master di 32 byte a zero** | accesso alla rete, WPA3 e WPA2, in 32–40 tentativi |
| 2 | Chi si associa con il MAC di un client WPA3 che si era connesso ed è uscito viene accettato **senza rifare SAE** | accesso alla rete senza tentativi |
| 3 | Frame di dati in chiaro accettati prima della fine dell'handshake | iniezione di traffico (CVE-2025-20674) |
| 4 | Il generatore casuale usato per SAE è un **LFSR a 32 bit** inizializzato una volta dal contatore di sistema | da una sola connessione WPA3 catturata, **la chiave di sessione in circa 10 secondi** di ricerca |
| 5 | La chiave di gruppo coincide con il nonce di gruppo | chiave di gruppo prevedibile |
| 6 | Un frame di autenticazione o un frame a 4 indirizzi falsificato **cancella un client connesso** | disconnessione che aggira la protezione dei frame di gestione (PMF) |
| 7 | Due dereferenziazioni di puntatore nullo raggiungibili prima dell'autenticazione | **riavvio del router con 2–3 frame** |
| 8 | Il controllo PMF legge un byte diverso da quello usato per smistare il frame | aggiramento di PMF per i frame di azione |

Oltre a questi, il resoconto elenca **altri 47 problemi** trovati con il fuzzing in emulazione e leggendo il binario, **17 dei quali di sicurezza della memoria**, più alcuni nel firmware che gira sul chip Wi-Fi stesso.

Il punto 4 merita una nota. Il kernel Linux ha un ottimo generatore crittografico di numeri casuali: `mt_wifi` non lo usa e si porta il suo. Un generatore con 2³² stati possibili si esplora per intero in pochi secondi, e da lì si ricavano i segreti che WPA3 doveva proteggere. Lo stesso generatore era già noto dal 2017 per WPS, grazie a pixiewps, ed è all'origine della CVE-2023-32831[^cve_2023_32831] sul PIN WPS. La correzione di MediaTek per quella CVE ha lasciato il generatore al suo posto, ed è ancora lì nei sorgenti 7.6.7.3 e 8.3.1.2.

Il punto 1 smonta anche un consiglio classico. «Disattiva WPS» non serve: il driver decide se un client è WPS guardando un proprio flag, attivo su ogni rete con SSID visibile che non sia limitata a WEP o TKIP, e ignora l'impostazione reale.

### Le correzioni che si perdono per strada

La parte più interessante, per chi ha letto l'articolo sulle ONT, è dove stanno le correzioni.

La **CVE-2025-20674**[^cve_2025_20674], l'iniezione di pacchetti del punto 3, ha un punteggio CVSS di 9,8 ed è stata presentata da Wei-Che Kao di DEVCORE a Hexacon nell'ottobre 2025. MediaTek l'ha corretta nei sorgenti 7.6.7.3 e 8.3.1.2. Eppure **nessuno dei firmware 7.6.x esaminati, di nessun produttore, contiene la correzione**. Tra i firmware Wi-Fi 7, quelli di GL.iNet ce l'hanno e quello dello Xiaomi BE5000 no.

L'autore lo riassume così:

> alcuni di questi bug sono stati corretti nei sorgenti di MediaTek e le correzioni non sono mai arrivate nei firmware che i produttori distribuiscono, e almeno una correzione manca dai sorgenti più recenti di MediaTek stessa. In altri casi, un produttore distribuisce una correzione che né MediaTek né gli altri produttori hanno.

È esattamente la catena delle ONT. Il produttore del chip scrive un SDK, lo consegna ai produttori dei dispositivi, ognuno lo modifica per conto suo e lo congela in un firmware. Quando MediaTek corregge un bug, la correzione deve fare tutto il percorso a ritroso: nuovo SDK, integrazione, test, firmware, rilascio, installazione. Basta che un anello si fermi, e il router resta vulnerabile per sempre.

[![Infografica: secondo NVD la CVE-2025-20674 è pubblicata dal 2 giugno 2025, CVSS 9,8, sfruttabile da remoto; il resoconto SAEnguine scrive che i sorgenti MediaTek 7.6.7.3 contengono la correzione, ma nessuno dei firmware 7.6.x esaminati, di nessun produttore, la contiene](/post/2027-01-01-router-wifi-patch-mediatek-mt-wifi-fritz-keenetic/wifi-patch-non-arriva.svg)](/post/2027-01-01-router-wifi-patch-mediatek-mt-wifi-fritz-keenetic/wifi-patch-non-arriva.png)

### Il bollettino di dicembre

MediaTek pubblica un bollettino di sicurezza mensile[^mtk_bulletin]. Quello di dicembre 2026, uscito il 7 dicembre e aggiornato il 18, contiene **32 vulnerabilità nel componente `wlan`**. Due spiccano:

- la **CVE-2026-79062**, un heap overflow raggiungibile prima dell'autenticazione, su una decina di chip da MT7613 a MT7996. La segnalazione è esterna e risale a settembre, ma l'11 dicembre il ricercatore che l'ha trovata scriveva su oss-security[^oss_79062] che il record CVE era ancora in stato *RESERVED*, mentre MediaTek, ipTIME (112 modelli di router) e Keenetic avevano già pubblicato le correzioni e TP-Link aspettava il record per uscire con il proprio avviso;
- la **CVE-2027-20593**, aggiunta con l'aggiornamento del 18 dicembre: un **aggiramento dell'autenticazione** (CWE-288) per un controllo dei permessi mancante, su MT7613, MT7615, MT7629, MT7915, MT7916, MT7981 e MT7986. È marcata come scoperta interna e non cita SAEnguine, ma arriva sei giorni dopo, sugli stessi chip.

Una CVE nel bollettino del produttore del chip, però, è solo il primo anello. Per sapere se il tuo router è protetto serve che il produttore del router la integri, e che lo dica.

### Una pubblicazione senza coordinamento

SAEnguine è stato pubblicato senza avvisare prima MediaTek o i produttori, con il codice delle prove di concetto incluso. L'autore lo motiva così: i bug non sono sottili, **gli LLM hanno abbassato la barriera** per trovarli e quindi probabilmente non è il primo ad averli visti, e un periodo di attesa non garantirebbe una correzione, visto che alcune esistono già e non sono mai arrivate a destinazione. Dichiara anche che gli LLM lo hanno aiutato a trovare la maggior parte dei problemi e a scrivere l'articolo.

Si può discutere a lungo sulla scelta. Ma l'argomento di fondo è difficile da smontare: se una correzione già scritta impiega anni ad arrivare nei firmware, o non ci arriva mai, novanta giorni di embargo cambiano poco.

### Chi è colpito, e chi no

Il resoconto cita router **GL.iNet, ASUS, Xiaomi, TP-Link e Cudy**, con prove di alcuni problemi trovate nei loro binari. Secondo analisi riportate dalla stampa e ancora da confermare, il driver sarebbe anche negli access point Ubiquiti UniFi e TP-Link Omada, mentre nel firmware di MikroTik ci sarebbe solo quello open source[^globaleye].

Due distinzioni contano:

- i router **Wi-Fi 7** esaminati usano `hostapd` per gli accessi, quindi non sono esposti ai bug più gravi delle prove di concetto. L'autore descrive però un modo, letto nel binario e non provato, per raggiungere di nuovo parte dei bug di memoria del driver;
- **OpenWrt** usa il driver open source `mt76` insieme a `hostapd`, e non contiene `mt_wifi`. Resta il firmware chiuso che gira sul chip Wi-Fi, che è lo stesso e in cui il resoconto ha trovato qualche problema.

Sapere quale driver gira sui propri access point, però, non è scontato. La sera del 14 dicembre credativ, un'azienda tedesca di servizi open source, ha **spento del tutto il Wi-Fi del proprio ufficio**, dopo l'avviso del red team di Aachen, e solo dopo è andata a controllare l'hardware[^credativ]. I loro access point usavano un altro chipset con il driver open source di Linux, e la mattina dopo il Wi-Fi è tornato. Ma, scrivono, rifarebbero la stessa cosa: finché non sai con certezza quale chip e quale driver usa un dispositivo, spegnere il Wi-Fi è l'unica misura immediata sensata.

![Lo schermo all'ingresso dell'ufficio credativ il 14 dicembre 2026: «WLAN ist abgeschaltet. Ja, das WLAN hat die IT bewusst abgeschaltet, bitte schaut in eure Mails!», cioè «Il Wi-Fi è spento. Sì, l'IT lo ha spento di proposito, guardate le vostre mail!»](credativ-wlan-abgeschaltet.avif)

*«Il Wi-Fi è spento. Sì, l'IT lo ha spento di proposito, guardate le vostre mail!» Foto: [credativ](https://www.credativ.de/en/blog/credativ-inside/critical-vulnerabilities-in-the-mediatek-wi-fi-driver-why-we-turned-off-our-office-wi-fi/).*

C'è anche un'ironia: il GL-MT6000 usato per i test è uno dei router meglio supportati da OpenWrt, e l'autore lo consiglia proprio per quello.

## GL.iNet: quando la porta d'ingresso è il cloud

Il caso GL.iNet non riguarda il Wi-Fi. Il 20 novembre 2026 l'azienda ha comunicato un accesso non autorizzato a router e dispositivi KVM collegati a **GoodCloud**, il suo servizio di gestione remota[^glinet]. Dal suo avviso, aggiornato il 26 novembre, emergono tre problemi distinti:

- il servizio di messaggistica MQTT di GoodCloud aveva un **errore di configurazione nelle autorizzazioni**: un client poteva mandare messaggi di gestione ai dispositivi di altri utenti;
- sui router, un difetto nella gestione dell'input di AstroWarp, la funzione SD-WAN, permetteva di **eseguire comandi come root, anche con AstroWarp disattivato**;
- il terminale remoto RTTY poteva essere spinto a saltare la verifica del certificato TLS del server.

Qualcuno ha sfruttato il primo per arrivare al secondo e installare malware. GL.iNet ha chiuso il percorso lato cloud il giorno stesso e rilasciato firmware che rimuovono il malware noto. Il 26 novembre ha aggiunto che stava indagando anche su un **malware più vecchio**, trovato in uno script di avvio, con file datati fino a settembre 2025; al momento dell'avviso non sapeva ancora come fosse arrivato sui dispositivi né se fosse collegato all'incidente.

L'avviso è dettagliato, e va riconosciuto. Ma la lezione è un'altra: **ogni funzione cloud è un pezzo di stack in più**, che l'utente non vede e non controlla. Un router può avere il firmware più aggiornato del mondo, ma se il servizio del produttore può mandargli comandi, la sua sicurezza è quella del servizio. E un comando che arriva come root anche con la funzione spenta dice molto su quanto quella parte di codice fosse stata guardata.

## FRITZ!: lo stack è suo, le falle pure

FRITZ!, l'ex AVM, sembra l'esempio opposto: un produttore che scrive in casa il proprio sistema operativo, FRITZ!OS, lo usa su tutta la gamma e lo aggiorna in automatico. Niente SDK di terzi da aspettare, niente catena che si spezza. Eppure è la prova che possedere lo stack non basta.

### Agosto 2023: il 7590

A fine agosto 2023, sul forum di FibraClick[^fibraclick] sono comparse segnalazioni di FRITZ!Box 7590, nella versione internazionale, a cui qualcuno aveva cancellato le credenziali della connessione e cambiato la password dell'interfaccia. Il sospetto, mai confermato pubblicamente, era che i dispositivi colpiti avessero l'interfaccia web raggiungibile da Internet sulla porta 443. AVM ha parlato di «un certo numero di casi», ha detto che non era stato possibile rubare dati né accedere alla rete di casa e che non c'erano indicazioni di attacchi mirati[^smartworld].

All'inizio di settembre è arrivato FRITZ!OS **7.57**, e la 7.31 per i modelli più vecchi, descritto come «aggiornamento necessario di stabilità e sicurezza», con i dettagli rimandati «a un secondo momento»[^indomus][^borncity]. Il 5 settembre il CERT federale tedesco ha pubblicato l'avviso WID-SEC-2023-2262: una vulnerabilità di gravità alta, CVSS 7,3, sfruttabile da remoto, in tutte le versioni precedenti alla 7.57. Secondo l'analisi di heise[^heise], l'attacco era possibile anche con l'accesso remoto disattivato. Quei «dettagli» non sono mai arrivati: AVM non ha pubblicato una descrizione tecnica, né allora né dopo.

E qui sta il problema. Chi ha seguito il caso da vicino sostiene che la 7.57 **non abbia corretto la falla**, ma solo evitato che una configurazione cancellata da remoto lasciasse il router bloccato e senza connessione: il sintomo, non la causa. Non posso confermarlo né smentirlo, ed è proprio questo il punto: senza una descrizione di cosa è stato corretto, l'avviso del CERT-Bund dice solo che le versioni precedenti alla 7.57 sono vulnerabili, non che la 7.57 non lo sia. A tre anni di distanza, l'unica fonte su cosa sia successo davvero resta un thread di un forum italiano.

L'aggiornamento è arrivato anche alla **FRITZ!Box 7390**, un modello di quasi quindici anni prima, e va riconosciuto. Ma un aggiornamento di cui non si sa cosa corregge vale quanto la fiducia che si ha in chi lo pubblica.

### Dicembre 2026: 5.000 segnalazioni con l'IA

A dicembre 2026 FRITZ! ha annunciato[^fritz_press] di aver aggiunto ai propri controlli **scansioni di sicurezza basate sull'IA**, combinando modelli di frontiera in cloud con modelli locali su hardware proprio, perché il codice di FRITZ!OS resti sotto il suo controllo. Il comunicato indica come prossimi Claude Mythos in cloud e GLM 5.3 su un'istanza dedicata; secondo quanto riportato da FAZ e ripreso da Red Hot Cyber[^rhc], sono stati proprio questi due modelli a trovare le segnalazioni.

I numeri: **oltre 5.000 «finding»**. FRITZ! precisa che non tutti sono vulnerabilità, che ciascuno viene valutato a mano e che «l'ultimo FRITZ!OS contiene già tutte le correzioni rilevanti». Secondo l'amministratore delegato Jan Oetjen, citato da FAZ, alcune vulnerabilità reali erano già state corrette in FRITZ!OS 8.50, distribuito da fine settembre 2026, ma verificare e lavorare le altre richiederà ancora diversi mesi.

Le due affermazioni non si contraddicono del tutto, ma nemmeno combaciano: se servono mesi per verificare, «tutte le correzioni rilevanti» vale per quelle verificate finora. E non si sa quante vulnerabilità reali ci fossero, su quali modelli, con quali CVE.

FRITZ! presenta tutto questo come un punto di forza: **uno stack unico**, scritto e mantenuto in casa, si scansiona per intero e si corregge una volta per tutti i modelli. In teoria è vero. Ma il dato che resta è un altro: migliaia di segnalazioni in un codice che FRITZ! ha scritto da sé, che nessun MediaTek le ha passato e che nessuno fuori dall'azienda può leggere, e mesi per smaltirle. Lo stack proprietario fatto in casa non è più pulito di quello comprato: è solo meno guardato. E il metodo di comunicazione è rimasto quello del 2023: fidatevi, aggiornate.

## Keenetic: proprietario, ma mantenuto

Keenetic è il caso più istruttivo, perché sta in mezzo. Molti dei suoi router usano chip MediaTek e **il driver Wi-Fi proprietario di MediaTek**, lo stesso stack che SAEnguine ha fatto a pezzi. Eppure il risultato è molto diverso.

Le note di rilascio di KeeneticOS[^keenetic_52] sono pubbliche, dettagliate e frequenti. Nel canale di sviluppo esce una versione circa ogni settimana, e ognuna elenca le librerie aggiornate e le CVE corrette. Qualche voce degli ultimi mesi, per la Keenetic Hero (KN-1011):

- **27 ottobre**: corretta una vulnerabilità di esecuzione di codice remota **prima dell'autenticazione** nel supporto PPP, tramite pacchetti LCP malformati;
- **5 novembre**, KeeneticOS 5.2 Beta 3: «aggiornato il driver wireless di MediaTek per correggere più vulnerabilità, tra cui CVE-2026-68603, CVE-2026-68624 e CVE-2026-79062». **Un mese prima** che MediaTek pubblicasse il bollettino;
- **18 novembre**: corretto un accesso fuori dai limiti di memoria nel driver wireless che poteva far riavviare il sistema;
- **8 e 14 dicembre**: una vulnerabilità del kernel che permetteva al traffico IPv6 di aggirare i filtri, nginx, libexpat, permessi sui file.

La data del 5 novembre è il dettaglio che conta. MediaTek dichiara di avvisare i produttori almeno due mesi prima della pubblicazione: Keenetic ha usato quel tempo: ha integrato la correzione e l'ha distribuita prima che la vulnerabilità diventasse pubblica. È esattamente il percorso che, per la CVE-2025-20674, non si è mai completato negli altri firmware.

[![Infografica: le note di rilascio di KeeneticOS 5.2 Beta 3 del 5 novembre 2026 riportano l'aggiornamento del driver wireless di MediaTek con la correzione della CVE-2026-79062; il bollettino di sicurezza di MediaTek che la pubblica è del 7 dicembre 2026](/post/2027-01-01-router-wifi-patch-mediatek-mt-wifi-fritz-keenetic/keenetic-prima-del-bollettino.svg)](/post/2027-01-01-router-wifi-patch-mediatek-mt-wifi-fritz-keenetic/keenetic-prima-del-bollettino.png)

Anche Keenetic ha dei limiti, e vanno detti:

- la **politica di supporto**[^keenetic_lifecycle] promette almeno 3 anni di aggiornamenti completi e almeno 4 di sole correzioni critiche di sicurezza dal lancio del modello, non dall'acquisto; dopo 5 anni gli aggiornamenti possono fermarsi del tutto, e con loro i servizi cloud;
- nelle build del 14 e del 23 dicembre **non c'è ancora nessuna voce che riguardi SAEnguine**, pubblicato il 12. Il driver è lo stesso: vedremo quanto ci mette;
- le voci citate sono del canale di sviluppo: sul canale stabile arrivano dopo.

Ma il punto resta: lo stesso driver chiuso, in mano a un produttore che lo segue, riceve le correzioni in poche settimane.

## Cosa insegnano quattro casi diversi

| | Chi scrive lo stack | Chi lo aggiorna | Trasparenza | Il punto debole |
|---|---|---|---|---|
| **Driver `mt_wifi` nei router di molti produttori** | MediaTek, poi ogni produttore lo modifica | dipende da ogni anello della catena | bassa: le correzioni non sono tracciabili | correzioni scritte e mai arrivate |
| **GL.iNet** | OpenWrt modificato + driver MediaTek + cloud proprio | GL.iNet | buona dopo l'incidente | il servizio cloud |
| **FRITZ!** | FRITZ! stessa, per intero | FRITZ!, in automatico | bassa: «aggiornate, i dettagli dopo» | falle nel codice fatto in casa, e nessuno sa cosa è stato corretto |
| **Keenetic** | Keenetic + driver MediaTek | Keenetic, circa ogni settimana | alta: note con le CVE | il driver resta quello di MediaTek |

Il titolo di questo articolo è volutamente provocatorio, e va precisato. **Il codice proprietario non è insicuro in quanto tale.** È insicuro quando:

- nessuno lo guarda: `mt_wifi` reimplementa nel kernel quello che `hostapd` fa da vent'anni sotto gli occhi di tutti, e si porta dietro un generatore casuale che `hostapd` non userebbe mai;
- passa di mano: ogni copia modificata di un SDK è un ramo che deve ricevere le correzioni separatamente, e prima o poi qualcuno smette di farlo;
- il produttore del dispositivo non lo possiede: può integrare quello che MediaTek gli manda, ma non correggerlo da solo né sapere cosa manca.

Keenetic funziona perché si prende la responsabilità dell'integrazione e degli aggiornamenti, e lo dimostra pubblicando cosa corregge e quando. FRITZ! dimostra il contrario: scriversi lo stack in casa non serve, se poi le falle restano e nessuno può verificare cosa è stato chiuso. È la stessa conclusione dell'articolo sulle ONT, vista dal lato opposto: là Peter Pon e odi-oss risolvevano il problema riscrivendo lo stack, qui Keenetic lo risolve mantenendolo.

## L'IA accorcia i tempi, ma solo da una parte

SAEnguine e FRITZ! sono due facce della stessa notizia. Un ricercatore singolo, con l'aiuto degli LLM, trova in un driver chiuso decine di vulnerabilità che erano lì da anni. Un produttore, con gli stessi strumenti, trova 5.000 segnalazioni nel proprio codice.

**Trovare le vulnerabilità costa sempre meno. Correggerle costa come prima.** FRITZ! parla di mesi per verificare le segnalazioni; MediaTek corregge nei suoi sorgenti, ma la correzione deve ancora attraversare tutta la catena. E chi attacca ha gli stessi strumenti di chi difende, senza dover verificare niente a mano né rilasciare un firmware.

In questo scenario lo stack proprietario mal mantenuto perde il suo ultimo vantaggio, la «sicurezza per oscurità». Leggere un binario, emularlo e passarlo al fuzzing era un lavoro da specialisti con mesi a disposizione; oggi è alla portata di molte più persone. Se il codice non è pubblico, chi lo trova per primo non sarà necessariamente chi lo vuole correggere.

## CRA: cosa cambia per i router

C'è una frase che ho sentito e che vale più di qualsiasi articolo del regolamento:

> **Con il CRA non è più come prima: un produttore ha un debito con la comunità per i prossimi 5 anni. Deve garantire che il suo software resti sicuro.**

Per vent'anni un aggiornamento di sicurezza è stato una **gentilezza**. Il produttore lo concedeva quando voleva, per i modelli che voleva, finché gli conveniva. Qualcuno, come Keenetic, lo faceva; tanti altri hanno venduto il router, incassato e chiuso il capitolo. Quando arrivava una falla, la risposta era un silenzio, oppure un «compratene uno nuovo».

Il CRA trasforma quella gentilezza in un **debito**. Si contrae il giorno in cui il prodotto viene messo in vendita, e si paga a rate, una correzione dopo l'altra, per almeno cinque anni. Non si estingue perché il driver l'ha scritto MediaTek, perché l'SDK è vecchio o perché il modello non è più a listino. Chi mette il proprio marchio sulla scatola risponde di tutto quello che c'è dentro.

Non è un debito impossibile da pagare. Qualcuno lo ha già fatto, vent'anni fa, senza che nessuno lo obbligasse. Nel 2004 Microsoft **tolse buona parte degli sviluppatori da Longhorn**, il sistema che sarebbe diventato Windows Vista, e li mise a lavorare su **Windows XP Service Pack 2**: non il solito pacchetto di correzioni, ma una revisione della sicurezza di un sistema già venduto, su rete, memoria, posta e navigazione. «In base a quello che è successo nell'ultimo anno sul fronte della sicurezza», spiegò Microsoft, «abbiamo spostato risorse dallo sviluppo di Longhorn per consegnare il Service Pack 2»[^infoworld_sp2]. La beta di Longhorn slittò dalla metà del 2004 all'inizio del 2005, e da lì Vista accumulò ritardo su ritardo. Nel 2006 il responsabile di Windows Client lo rivendicava così: «abbiamo deciso che era più importante migliorare la sicurezza dei prodotti che i clienti avevano già, piuttosto che accelerare l'arrivo di Vista»[^rcp_vista].

Il prodotto nuovo può aspettare, quello già venduto no. È esattamente il principio che il CRA mette per iscritto. Ed è esattamente quello che non succede quando una correzione di `mt_wifi` resta per anni nei sorgenti di MediaTek senza mai arrivare sui router che la gente ha in casa.

E i creditori non sono solo i clienti. Sono i vicini di casa nel raggio del Wi-Fi, gli operatori, chiunque si trovi dall'altra parte di una rete costruita su milioni di router che nessuno aggiorna più.

Ne ho parlato [nell'articolo sul Cyber Resilience Act](/post/2026-10-11-cyber-resilience-act-responsabilita-software-open-source/) e in quello sulle ONT. Per i router il quadro è chiaro: sono **prodotti importanti di Classe I**, quindi non basta l'autovalutazione dei prodotti di default. Tre obblighi toccano direttamente i casi di questo articolo:

- **un periodo di supporto dichiarato**, di norma di almeno 5 anni, con aggiornamenti di sicurezza gratuiti. Keenetic oggi promette 4 anni di correzioni critiche, uno in meno. Per molti router con `mt_wifi` la risposta onesta oggi sarebbe: finché MediaTek manda le patch e finché qualcuno le integra;
- **la gestione delle vulnerabilità** per tutta la durata del supporto, inclusi i componenti di terze parti. Un produttore che distribuisce un driver chiuso ne risponde come se l'avesse scritto lui. «Aspettiamo MediaTek» non è una politica;
- **la segnalazione entro 24 ore delle vulnerabilità attivamente sfruttate**, in vigore dall'11 settembre 2026. L'incidente GoodCloud, un attacco reale con malware installato su dispositivi venduti in Europa, è il tipo di evento per cui questa regola è stata scritta.

C'è anche la **SBOM**. Se ogni firmware dichiarasse la versione di `mt_wifi` che contiene, sapere se il proprio router è esposto a SAEnguine richiederebbe un minuto, non un'analisi del binario.

## Cosa fare in pratica

Per chi ha un router con chip MediaTek:

- **capire quale driver usa**. Se il firmware è OpenWrt ufficiale, il driver è `mt76` con `hostapd`, e i problemi del driver non ci sono. Se è il firmware originale del produttore, con buona probabilità è `mt_wifi`;
- **installare OpenWrt**, se il modello è supportato. È il consiglio dell'autore di SAEnguine ed è anche il mio: è l'unico modo per passare dal driver chiuso a quello aperto senza cambiare hardware. Il firmware del chip Wi-Fi resta chiuso, ma la superficie d'attacco si riduce molto;
- **aggiornare comunque**, appena esce qualcosa. Ma non contare sull'aggiornamento: per alcuni modelli non arriverà;
- **non affidarsi a «disattiva WPS» o «passa a WPA3»**: con questo driver non bastano.

Per tutti:

- **disattivare la gestione cloud e l'accesso remoto** se non servono. Ogni servizio del produttore che può parlare con il router è un pezzo di stack in più;
- **trattare il Wi-Fi come una rete meno fidata**: rete ospiti separata per gli ospiti e per i dispositivi IoT, servizi sensibili non esposti alla LAN senza autenticazione;
- **quando si compra un router**, guardare la pagina della politica di supporto e le note di rilascio degli ultimi mesi. Un produttore che pubblica le CVE corrette ogni settimana dice molto più di un «sicurezza migliorata».

## Fraintendimenti comuni

- ❌ **I router proprietari sono insicuri, quelli open source sicuri** → **Falso**. Keenetic usa lo stesso driver chiuso di MediaTek e lo corregge in poche settimane; un firmware open source abbandonato è vulnerabile quanto uno chiuso. Conta chi mantiene lo stack.

- ❌ **Se WPS è disattivato sono al sicuro** → **Falso**, con `mt_wifi`. Il driver accetta l'elemento WPS anche con WPS spento.

- ❌ **WPA3 mi protegge** → **Non qui**. Con questo driver si entra anche nelle reti solo WPA3, e le chiavi di sessione WPA3 si ricavano da una connessione catturata.

- ❌ **Se MediaTek ha pubblicato la correzione, il mio router è a posto** → **Falso**. La CVE-2025-20674 è corretta nei sorgenti MediaTek e manca in tutti i firmware 7.6.x esaminati. Conta solo il firmware installato.

- ❌ **OpenWrt risolve tutto** → **Quasi**. Toglie `mt_wifi` e usa `mt76` con `hostapd`, ma il firmware del chip Wi-Fi resta quello chiuso di MediaTek.

- ❌ **5.000 vulnerabilità in FRITZ!OS** → **Falso**. Sono 5.000 segnalazioni prodotte dall'IA, che FRITZ! sta verificando a mano: quante siano vulnerabilità reali non è stato detto.

- ❌ **Il cloud del produttore è più sicuro dell'accesso remoto fatto da me** → **Non necessariamente**. Nel caso GoodCloud è stato proprio il cloud a far entrare l'attaccante, anche sui router con la funzione interessata disattivata.

📚 **Fonti e approfondimenti**

[^oss_saenguine]: [oss-security – MediaTek mt_wifi AP driver: WPA2/WPA3 authentication bypass, SAE key recovery, pre-auth DoS, and more](https://www.openwall.com/lists/oss-security/2026/12/12/5)
[^saenguine]: [subjective.work – SAEnguine: Wifi Auth Bypass (and more) on Mediatek Routers](https://subjective.work/blog/saenguine/en.html)
[^cve_2023_32831]: [NVD – CVE-2023-32831](https://nvd.nist.gov/vuln/detail/CVE-2023-32831)
[^cve_2025_20674]: [NVD – CVE-2025-20674](https://nvd.nist.gov/vuln/detail/CVE-2025-20674)
[^mtk_bulletin]: [MediaTek – Product Security Bulletin, December 2026](https://corp.mediatek.com/product-security-bulletin/December-2026)
[^oss_79062]: [oss-security – Stuck CVE record: CVE-2026-79062 (MediaTek WiFi driver)](https://seclists.org/oss-sec/2026/q4/1092)
[^glinet]: [GL.iNet – Security Notice: GoodCloud Remote Management Incident](https://www.gl-inet.com/en-it/blogs/blog/glinet-security-notice-2026-11-20)
[^fibraclick]: [FibraClick – Qualcosa sta compromettendo il funzionamento di alcuni router AVM FRITZ!Box 7590](https://forum.fibra.click/d/43490-qualcosa-sta-compromettendo-il-funzionamento-di-alcuni-router-avm-fritzbox-7590)
[^smartworld]: [SmartWorld – Vulnerabilità nei modem router FRITZ!Box](https://www.smartworld.it/news/vulnerabilita-modem-router-fritz-box.html)
[^indomus]: [inDomus – AVM, rilasciato aggiornamento FRITZ!OS 7.57 per i modem/router FRITZ!Box](https://indomus.it/news/hot-avm-rilasciato-aggiornamento-fritzos-7-57-per-i-modem-router-fritzbox/)
[^borncity]: [Born's Tech and Windows World – Security update to FRITZ!OS 7.57 (7.31) closes serious vulnerability](https://borncity.com/win/2023/09/05/fritz-os-7-57-7-31-als-sicherheitsupdate-schliet-schwerwiegende-sicherheitslcke/)
[^heise]: [heise – Fritzbox-Sicherheitsleck analysiert: Risiko sogar bei deaktiviertem Fernzugriff](https://www.heise.de/hintergrund/Fritzbox-Sicherheitsleck-analysiert-Risiken-und-Gegenmassnahmen-9323225.html)
[^fritz_press]: [FRITZ! – FRITZ! expands its security concept to include AI-based scans for FRITZ!OS](https://about.fritz.com/en/press/press-releases/2026/12/fritz-expands-its-security-concept-to-include-ai-based-scans-for-fritzos)
[^rhc]: [Red Hot Cyber – FRITZ! trova 5.000 vulnerabilità con l'AI: il cloud sì, ma non è per tutto](https://www.redhotcyber.com/post/fritz-trova-5-000-vulnerabilita-con-lai-il-cloud-si-ma-non-e-per-tutto/)
[^keenetic_52]: [Keenetic – KeeneticOS 5.2, note di rilascio per Keenetic Hero (KN-1011)](https://support.keenetic.com/hero/kn-1011/en/9188-latest-development-release.html)
[^globaleye]: [Global Eye 24 – MediaTek access point driver flaws allow WPA2/WPA3 authentication bypass](https://globaleye24.com/news/mediatek-access-point-driver-flaws-allow-wpa2-wpa3-authentication-bypass-5129)
[^credativ]: [credativ – Critical vulnerabilities in the MediaTek Wi-Fi driver: Why we turned off our office Wi-Fi](https://www.credativ.de/en/blog/credativ-inside/critical-vulnerabilities-in-the-mediatek-wi-fi-driver-why-we-turned-off-our-office-wi-fi/)
[^infoworld_sp2]: [InfoWorld – Microsoft concentrating first on a security-focused Service Pack 2 for Windows XP (2004)](https://www.infoworld.com/article/2207223/longhorn-beta-likely-to-slip-into-2005-2.html)
[^rcp_vista]: [RCPmag – Security Woes Hamper Microsoft Release (2006)](https://rcpmag.com/Articles/2006/03/24/Security-Woes-Hamper-Microsoft-Release.aspx)
[^keenetic_lifecycle]: [Keenetic – Product lifecycle support policy](https://support.keenetic.com/hero/kn-1011/en/21960-product-lifecycle-support-policy.html)
