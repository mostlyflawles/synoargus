# Backlog

Det som är gjort tas bort härifrån. Numren (S, B, D, K) är från granskningen av 1.2.0 bygge 24, 2026-12-30.
Repot är publikt. Därför står säkerhetspunkterna bara med nummer och område. Vad felen är står i granskningsrapporten, som ägaren har.

## Måsten

### Bygge 26: inloggning och säkerhet
- **S6** Första starten av en ny installation. Viktigast, eftersom appen är publik.
- **S3** Kontroll av NAS:ens certifikat, och https i guiden.
- **S4** Inloggningar och utloggning.
- **S5** `SYNOARGUS_UNLOCK`.
- **S7** Svar och spärrar vid inloggning.
- **S9** Gränser för storlek, tid och antal.
- **S10** Det importen visar om SSO.
- **S11** Konverteraren. Den används inte just nu men ska finnas kvar.
- **S12** Det webhook-nyckeln ger tillgång till.
- **S13** Bilder i webbläsaren, rådata och ett värde på kamerasidan.
- **S17** Rättigheter på `history.db` och bilderna.
- **S18** Kamerans strömadress på sidan.
- **B9** Svarar NAS:en med något oväntat kan felet bli en teknisk text i stället för en förklaring (`app/synology.py`, `_call`).
- **B10** SynoArgus loggar aldrig ut från NAS:en (`app/synology.py`).

### Bygge 27: sidorna
- **B1** Svarar inte NAS:en står det "Hämtar…" utan slut. Sätt en tidsgräns, längre för modellbyte och utvärdering (`api()` i `app.js`).
- **B2** Bilderna har svenska ord även på engelska (`app/filters.py`).
- **B3** Tillbaka i helskärm på Översikt lämnar hela sidan där webbläsaren saknar egen helskärm, t.ex. iPhone.
- **B5** Bevakning: "Någon dröjer kvar" prövas inte igen om AI:n först såg ett fordon (`app/watch.py`).
- **B7** Händelser: går det inte att hämta fler, eller att byta filter, visas inget fel.
- **B8** Bevakning: varje hämtad bild ligger kvar i minnet tills sidan stängs (`watch.js`).

## Förslag

### Bygge 27: utseende
- **D1** Större tryckytor på telefon: Hjälp, Ytterligare inställningar, Visa rådata, Platshållare och länkarna i guiden. Målet är 44 px.
- **D2** Översiktens tidslinje: strecket för nu och larmen har nästan samma färg.
- **D3** Förklara tidslinjens färger på en rad under den.
- **D4** Rita pausknappen som ikon.
- **D5** Sidan Testa säger "med inställningarna ovan". Skriv "med kamerans inställningar".
- **D6** Egen ruta i stället för webbläsarens vid borttagning (10 ställen).
- **D8** Kalibreringens staplar visar inga värden på telefon. Skriv ut högsta timmen.

### Senare
- **S16** Egen användare i containern. Måste provas med grafikkretsen och rättigheterna i `data`.
- **K1** Dela upp `app/main.py`.
- **K2** Standardvärdena för notifieringar finns på två ställen (`KIND_DEFAULTS` i `app.js`).
- **K3** SQLite i egen tråd.
- **K4** Lås versionerna i `requirements.txt`.
- **D7** Utseende direkt i koden (116 ställen) flyttas till stilmallen när sidorna ändå ändras.
- Gå igenom de 50 ställen som säkerhetsskanningen inte följde upp.
- `synoargus-container.sh` är bara provad mot en låtsas-docker. Rätta om något ser annorlunda ut på NAS:en.
