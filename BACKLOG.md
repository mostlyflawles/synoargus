# Backlog

Det som är gjort tas bort härifrån. Numren (S, B, D, K) är från granskningen av 1.2.0 bygge 24, 2026-12-30.
Repot är publikt. Därför står säkerhetspunkterna bara med nummer och område. Vad felen är står i granskningsrapporten, som ägaren har.

## Måsten

- Prova bygge 26 och 27 på den riktiga NAS:en och telefonen: inloggning, larm, livebild, tidslinjen i Översikt och att *Status* inte visar något fel. Testerna har bara en låtsas-NAS.
- Prova konverteraren hela vägen nästa gång den används. Kontrollen är provad med riktiga modellfiler, men inte exporten till OpenVINO.

## Förslag

### Senare
- **S16** Egen användare i containern. Måste provas med grafikkretsen och rättigheterna i `data`.
- **K1** Dela upp `app/main.py`.
- **K2** Standardvärdena för notifieringar finns på två ställen (`KIND_DEFAULTS` i `app.js`).
- **K3** SQLite i egen tråd.
- **K4** Lås versionerna i `requirements.txt`.
- **D7** Utseende direkt i koden (116 ställen) flyttas till stilmallen när sidorna ändå ändras.
- Gå igenom de 50 ställen som säkerhetsskanningen inte följde upp.
- `synoargus-container.sh` är bara provad mot en låtsas-docker. Rätta om något ser annorlunda ut på NAS:en.
