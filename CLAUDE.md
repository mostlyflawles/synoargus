# CLAUDE.md

Läs först, före varje granskning och bygge:

1. `BACKLOG.md` – det som ska göras. Ta med punkterna i listan till ägaren.
2. `README.md` och `docs/guide.md` – vad appen gör och hur den installeras.

Utgå från koden:

- Koden i repon, senaste `main` på GitHub, är facit. Utgå inte från tidigare filer, zip-filer eller vad en chatt minns.
- Ta reda på vad som ändrats sedan senaste kända bygge, innan du granskar eller bygger. Jämför med `git log`, `git diff` och `CHANGELOG.md`.
- Utvärdera ändringarna och ta med dem i listan till ägaren: vad som är nytt, och om något av det påverkar arbetet.

Svara på svenska. Bygg bara när ägaren skriver "bygg". Pusha aldrig utan att ägaren skriver "deploya".

## Om SynoArgus

SynoArgus följer **inte** ramverket RV. Det är en Docker-container (Python, FastAPI) på en Synology-NAS, ingen Cloudflare-app.
Repot är publikt: inga uppgifter om hemmet, inga namn, adresser, lösenord eller nycklar i kod, tester eller exempel.

Tester (kör alla före leverans):

- `python tests/run_all.py` kör allt. En fil: `python tests/test_notify.py`.
- Testerna använder låtsasversioner av httpx och FastAPI i `tests/fakes`. Bara `test_http.py` kör den riktiga servern, och
  hoppas över om paketen i `requirements.txt` (utom openvino) inte är installerade. Installera dem före en leverans.
- Riktig NAS, kamera, AI-modell och Docker-image kan inte provas i testerna. Säg det vid leverans.

Delarna:

- `app/main.py` är servern. `app/engine.py` tar emot larm och analyserar, `app/dispatch.py` avgör vilka notifieringar som skickas
  och när, `app/notifiers.py` skickar dem.
- `app/net.py` är spärren mot adresser till de egna tjänsterna. Allt som skickas till en adress som någon har skrivit in går genom den.
- `app/tls.py` minns NAS:ens och SSO-serverns certifikat. Alla anrop dit med lösenord ska ta sitt `verify` därifrån.
- `app/auth.py` avgör vilka inloggningar som gäller. Ändras `auth` i inställningarna ska `end_sessions` anropas i samma sparning.
- `app/validate.py` kontrollerar alla inställningar. Ett nytt fält måste in där och i `DEFAULTS` i `app/config.py`.
- `config.json` innehåller `secret`, `session_epoch`, `sessions` och `pins` som aldrig får lämna servern (`INTERNAL` i `app/main.py`).
- `app/static/` är sidan, i ren JavaScript. `S.dirty` säger om något är osparat; en ny vy med fält ska sätta den.

Regler:

- Höj `APP_BUILD` och datumet i `app/version.py` vid varje bygge och skriv i `CHANGELOG.md` (på engelska). Ägaren bestämmer versionsnumret.
- Repot är publikt: beskriv inte säkerhetsfel som inte är rättade.
- Alla texter ska finnas på svenska och engelska: `EN` i `app/i18n.py`, `app.js`, `overview.js`, `settings.js` och `watch.js`, och båda språken i `guide.js`.
- Ett fel från en notifiering som inte går över av sig självt ska vara `notifiers.Final`, annars görs tre nya försök.
- NAS-adress och vem som får logga in kräver lösenordet (`sensitive_change` i `app/main.py`). Ett nytt fält som påverkar inloggningen ska in där.
- En tagg `v1.3.0` bygger `latest`, en tagg med bindestreck (`v1.3.1-test`) bygger en testversion.
