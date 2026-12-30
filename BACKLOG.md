# Backlog

Det som är gjort tas bort härifrån. Numren (S, B, D, K) är från granskningen av 1.2.0 bygge 24, 2026-12-30.
Repot är publikt. Därför står säkerhetspunkterna bara med nummer och område. Vad felen är står i granskningsrapporten, som ägaren har.

## Måsten

- Prova bygge 26 på den riktiga NAS:en: inloggning, larm, livebild och att *Status* inte visar något fel. Testerna har bara en låtsas-NAS.
- Prova konverteraren hela vägen nästa gång den används. Kontrollen är provad med riktiga modellfiler, men inte exporten till OpenVINO.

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
