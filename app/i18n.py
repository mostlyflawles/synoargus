"""Översättning av texter från servern (felmeddelanden, logg). Svenska är grundspråk."""
from contextvars import ContextVar

from .config import config

# Språket för svaret på ett anrop från webbläsaren (felmeddelanden). Larmtexter följer inställningen.
request_lang = ContextVar("request_lang", default=None)

EN = {
    # allmänt / inloggning
    "Installationen är inte klar": "Setup is not finished",
    "Inte inloggad": "Not logged in",
    "Fel token": "Wrong token",
    "Redan installerad": "Already set up",
    "Installationen kan bara göras från hemnätet": "Setup can only be done from the local network",
    "Adressen måste börja med http:// eller https://": "The address must start with http:// or https://",
    "Kunde inte ansluta till Surveillance Station: {e}": "Could not connect to Surveillance Station: {e}",
    "Kunde inte nå NAS:en: {e}": "Could not reach the NAS: {e}",
    "Ditt DSM-konto: {e}": "Your DSM account: {e}",
    "För många försök, vänta 5 minuter": "Too many attempts, wait 5 minutes",
    "Inloggning med DSM-konto är avstängd, använd SSO": "DSM account login is disabled, use SSO",
    "Kontot har inte behörighet till SynoArgus": "This account is not allowed to use SynoArgus",
    "Du ({me}) måste finnas med bland tillåtna konton": "You ({me}) must be in the list of allowed accounts",
    "Minst ett inloggningssätt måste vara på": "At least one login method must be enabled",
    "Sparat, men modellen kunde inte laddas: {e}": "Saved, but the model could not be loaded: {e}",
    "Okänd typ av notifiering": "Unknown notification type",
    "Spara notifieringen först": "Save the notification first",
    "Inget skickades": "Nothing was sent",
    "Bilden finns inte": "Image not found",
    "Okänd kamera": "Unknown camera",
    "Ogiltig tidszon: {tz}": "Invalid time zone: {tz}",
    "Filen är inte en SynoArgus-export": "The file is not a SynoArgus export",
    "Okänd åtgärd (on, off, toggle eller status)": "Unknown action (on, off, toggle or status)",
    "Hittade inga värden för rörelsedetektering": "No motion detection values found",
    "Ogiltiga värden": "Invalid values",
    "Rörelsedetekteringen sköts av kameran, inte av Surveillance Station": "Motion detection is handled by the camera, not by Surveillance Station",
    "Surveillance Station sparade inte värdena (har nu {s}/{t})": "Surveillance Station did not save the values (now {s}/{t})",
    "Det finns redan en SynoArgus-regel för kameran": "There is already a SynoArgus rule for this camera",
    "Skapa först en regel med webhook för valfri kamera i Surveillance Station. Den används som mall.": "First create a rule with a webhook for any camera in Surveillance Station. It is used as a template.",
    "Surveillance Station tog emot anropet men regeln syns inte. Skapa den manuellt.": "Surveillance Station accepted the call but the rule does not show up. Create it manually.",
    "Kontot behöver profilen Administrator i Surveillance Station för att läsa och skapa regler. Du kan slå på det tillfälligt, skapa eller uppdatera reglerna och sedan byta tillbaka – reglerna fortsätter att fungera.": "The account needs the Administrator profile in Surveillance Station to read and create rules. You can enable it temporarily, create or update the rules and then switch back – the rules keep working.",
    "Kontot behöver profilen All-Object Manager (eller Administrator) i Surveillance Station för att läsa och ändra rörelsedetekteringen.": "The account needs the All-Object Manager (or Administrator) profile in Surveillance Station to read and change motion detection.",
    "Varning: en befintlig regel försvann efter ändringen. Kontrollera Action Rules i Surveillance Station.": "Warning: an existing rule disappeared after the change. Check Action Rules in Surveillance Station.",
    "Regeln skapades inte som en ny regel. Kontrollera Action Rules i Surveillance Station.": "The rule was not created as a new rule. Check Action Rules in Surveillance Station.",
    # synology
    "Fel användarnamn eller lösenord": "Wrong username or password",
    "Kontot är inaktiverat eller ett gästkonto": "The account is disabled or a guest account",
    "Kontot saknar behörighet": "The account lacks permission",
    "Engångskod (tvåstegsverifiering) krävs": "One-time code (2-step verification) required",
    "Engångskoden stämmer inte": "The one-time code is wrong",
    "Tvåstegsverifiering måste aktiveras för kontot": "2-step verification must be enabled for the account",
    "För många försök, IP-adressen är spärrad": "Too many attempts, the IP address is blocked",
    "Lösenordet har gått ut": "The password has expired",
    "Lösenordet måste bytas": "The password must be changed",
    "Kontot är låst": "The account is locked",
    "Okänt fel": "Unknown error",
    "Ogiltiga parametrar": "Invalid parameters",
    "API:t finns inte": "The API does not exist",
    "Metoden finns inte": "The method does not exist",
    "API-versionen stöds inte": "The API version is not supported",
    "Behörighet saknas (har kontot rätt till Surveillance Station?)": "Permission denied (does the account have access to Surveillance Station?)",
    "Sessionen har gått ut": "The session has expired",
    "Inloggad från flera ställen": "Logged in from several places",
    "Sessionen är ogiltig": "The session is invalid",
    "Synology-anslutningen är inte inställd": "The Synology connection is not set up",
    "Kameran \"{name}\" finns inte i Surveillance Station": "The camera \"{name}\" does not exist in Surveillance Station",
    "Oväntat svar från Synology ({code}, {ctype})": "Unexpected response from Synology ({code}, {ctype})",
    "Kunde inte nå DSM på {url}: {e}": "Could not reach DSM at {url}: {e}",
    "NAS:en svarar inte": "The NAS does not answer",
    "SynoArgus kan inte logga in i Surveillance Station: {why}. Larm och bevakning fungerar inte förrän det är löst. Kontrollera användare och lösenord under Inställningar > Anslutning.":
        "SynoArgus cannot log in to Surveillance Station: {why}. Alarms and watches do not work until this is solved. Check the user and password under Settings > Connection.",
    "SynoArgus är inloggad i Surveillance Station igen.": "SynoArgus is logged in to Surveillance Station again.",
    "{text} (DSM-kod {code})": "{text} (DSM code {code})",
    # logg
    "Okänd kamera (lägg till den under Inställningar > Kameror)": "Unknown camera (add it under Settings > Cameras)",
    "Inget av intresse ({ms} ms)": "Nothing of interest ({ms} ms)",
    "Inget av intresse": "Nothing of interest",
    "1 bild": "1 image",
    "{n} bilder": "{n} images",
    "AI {ms} ms": "AI {ms} ms",
    "totalt {ms} ms": "total {ms} ms",
    "Larm: {types}": "Alarm: {types}",
    "Fel: {e}": "Error: {e}",
    "Testkamera": "Test camera",
    "manuellt": "manually", "schema": "schedule",
    "Läge: {a} → {b} ({src})": "Mode: {a} → {b} ({src})",
    "Rörelse: analyserar": "Motion: analysing",
    "Rörelse: ignoreras ({why})": "Motion: ignored ({why})",
    "kameran avstängd": "camera disabled", "läge {m}": "mode {m}", "tyst period": "quiet period",
    "för tätt": "too frequent", "upptagen": "busy",
    "Okänt läge": "Unknown mode",
    "Ingen färdig kalibrering": "No finished calibration", "Ingen kalibrering pågår": "No calibration is running", "Inget förslag": "No proposal",
    "Okänd åtgärd": "Unknown action", "En kalibrering pågår redan": "A calibration is already running",
    "En kalibrering pågår redan på {cam}. Stoppa den eller vänta tills den är klar.":
        "A calibration is already running on {cam}. Stop it or wait until it has finished.",
    "Rörelse: i kö (kalibrering pågår)": "Motion: queued (calibration running)",
    "Home Mode {s} – väntar på schemat": "Home Mode {s} – waiting for the schedule",
    "på": "on", "av": "off",
    "Ogiltigt värde: {field}": "Invalid value: {field}",
    "Bevakningen är inte igång": "The watch is not running",
    "Ingen inspelning": "No recording",
    "En utvärdering pågår redan": "An evaluation is already running",
    "utvärdering av modeller pågår": "model evaluation running",
    "Bevakningen pausad (utvärdering av modeller)": "The watch is paused (model evaluation)",
    "Bevakningen fortsätter": "The watch continues",
    "Kontot saknar behörighet att läsa inspelningar i Surveillance Station. Ge kontot rätt att visa inspelningar (t.ex. profilen All-Object Manager).":
        "The account may not read recordings in Surveillance Station. Give it the right to view recordings (e.g. the All-Object Manager profile).",
    "Okänd notifiering": "Unknown notification", "Notifieringen är avstängd": "The notification is turned off",
    "Händelsen finns inte (längre)": "The event does not exist (any more)",
    "skickad utan bekräftelse": "sent without confirmation",
    "Okänd åtgärd (start, stop eller status)": "Unknown action (start, stop or status)",
    "Rita en zon och spara bevakningen först": "Draw a zone and save the watch first",
    "En kalibrering pågår på {cam}. Bevakning och kalibrering kan inte köras samtidigt.":
        "A calibration is running on {cam}. Watch and calibration cannot run at the same time.",
    "En bevakning pågår på {cam}. Bevakning och kalibrering kan inte köras samtidigt.":
        "A watch is running on {cam}. Watch and calibration cannot run at the same time.",
    "En bevakning pågår redan på {cam}. Stoppa den först.": "A watch is already running on {cam}. Stop it first.",
    "Bevakningen startade ({src})": "The watch started ({src})",
    "Bevakningen stoppades ({src})": "The watch stopped ({src})",
    "händelse": "event", "tidsgräns": "time limit", "fel": "error", "inställningarna saknas": "settings missing",
    "Ankomst till zonen": "Arrival at the zone", "Stilla i zonen": "Quiet in the zone",
    "Rörelse i zonen igen": "Motion in the zone again",
    "Lämnar zonen, mot kameran": "Leaving the zone, towards the camera",
    "Lämnar zonen, åt annat håll": "Leaving the zone, in another direction",
    "Någon kommer in i bild": "Someone enters the picture", "Någon dröjer kvar": "Someone lingers",
    "Bevakningen har pågått länge": "The watch has been running for a long time",
    "Någon har stannat vid zonen": "Someone has stopped at the zone",
    "Någon dröjer kvar i bild": "Someone lingers in the picture",
    "Stilla i zonen i {s} s": "Quiet in the zone for {s} s",
    "Bevakningen har pågått i {m} min": "The watch has been running for {m} min",
    "Fordon i bild – ignoreras": "Vehicle in the picture – ignored",
    "Ingen i zonen längre": "Nobody in the zone any more",
    # 1.2
    "Inställningsfilen är skadad. Återställ config.json (se Felsökning i guiden) och starta om.":
        "The settings file is damaged. Restore config.json (see Troubleshooting in the guide) and restart.",
    "Fel användarnamn eller lösenord. Stämmer uppgifterna kan kontot sakna behörighet eller vara spärrat: orsaken står i loggen.":
        "Wrong username or password. If they are right, the account may lack permission or be blocked: the reason is in the log.",
    "Ändringen kom från en annan sida än SynoArgus och stoppades. Använder du en egen adress? Skriv den som adress till SynoArgus under Inställningar.":
        "The change came from another page than SynoArgus and was stopped. Do you use your own address? Enter it as the address of SynoArgus under Settings.",
    "Adressen för {what} är ändrad. Skriv lösenordet eller nyckeln igen, så att det sparade inte skickas till fel ställe.":
        "The address for {what} has changed. Enter the password or key again, so that the saved one is not sent to the wrong place.",
    "Logga in med SSO först. Då vet du att det fungerar innan DSM-inloggningen stängs av.":
        "Log in with SSO first. Then you know that it works before the DSM login is turned off.",
    "Adressen till SSO-servern måste börja med https://": "The address of the SSO server must start with https://",
    "Surveillance Station lämnade ingen känslighet och tröskel för kameran, så det finns inget att kalibrera. Kontrollera att rörelsedetekteringen sköts av Surveillance Station.":
        "Surveillance Station returned no sensitivity and threshold for the camera, so there is nothing to calibrate. Check that motion detection is handled by Surveillance Station.",
    "Bilden från kameran har orimliga mått ({w} x {h})": "The image from the camera has unreasonable dimensions ({w} x {h})",
    "Bevakningen får ingen ny bild från kameran": "The watch gets no new image from the camera",
    "Bevakningen får bilder från kameran igen": "The watch gets images from the camera again",
    "omstart": "restart",
    "hände {t}": "happened at {t}",
    "Inget svar inom {s} s": "No answer within {s} s",
    "Skriv lösenordet som är sparat för {u} i Surveillance Station för att bekräfta ändringen.":
        "Enter the password that is saved for {u} in Surveillance Station to confirm the change.",
    "Fel lösenord. Skriv det som är sparat för {u} i Surveillance Station.":
        "Wrong password. Enter the one that is saved for {u} in Surveillance Station.",
    "NAS:en godtog inte det nya lösenordet: {e} Vill du spara det ändå, skriv det gamla lösenordet för {u}.":
        "The NAS did not accept the new password: {e} To save it anyway, enter the old password for {u}.",
    "Surveillance Station slog inte på regeln. Slå på den i Action Rules i Surveillance Station.":
        "Surveillance Station did not turn the rule on. Turn it on under Action Rules in Surveillance Station.",
    # 1.3.0 bygge 26
    "Videoadressen är ändrad. Skriv lösenordet i den igen, så att det sparade inte skickas till fel ställe.":
        "The video address has changed. Enter the password in it again, so that the saved one is not sent to the wrong place.",
    "Fel engångskod. Den står i loggen för containern synoargus i Container Manager.":
        "Wrong one-time code. It is in the log of the synoargus container in Container Manager.",
    "Anropet kom från en annan sida än SynoArgus": "The request came from another page than SynoArgus",
    "AI:n visar redan livebilder i andra fönster. Stäng dem först.":
        "The AI already shows live images in other windows. Close them first.",
    "Certifikatet har ändrats igen eller är redan godkänt. Ladda om sidan.":
        "The certificate has changed again or is already approved. Reload the page.",
    "Notifieringen är inte inställd på att skickas när den anropas":
        "The notification is not set to be sent when called",
    "Notifieringen kunde inte skickas. Orsaken står under Händelser.":
        "The notification could not be sent. The reason is under Events.",
    "NAS:en visar ett annat certifikat än det som är sparat": "The NAS shows another certificate than the saved one",
    "NAS:en visar ett annat certifikat än det som är sparat. Lösenordet skickades därför inte. Vad du gör åt det står i guiden, under Felsökning.":
        "The NAS shows another certificate than the saved one. The password was therefore not sent. The guide explains what to do, under Troubleshooting.",
    "NAS:en visar ett annat certifikat än det som är sparat. Lösenordet skickades därför inte. Har du bytt certifikat: godkänn det under Inställningar > Anslutning.":
        "The NAS shows another certificate than the saved one. The password was therefore not sent. If you have changed the certificate, approve it under Settings > Connection.",
    "NAS:en svarar inte. Vänta en stund och försök igen. Orsaken står i loggen.":
        "The NAS does not answer. Wait a moment and try again. The reason is in the log.",
    "Inspelningen är för stor eller tar för lång tid att hämta": "The recording is too large or takes too long to fetch",
    "Det finns för lite ledigt utrymme för att hämta inspelningen": "There is too little free space to fetch the recording",
    "Synology skickade ett svar som SynoArgus inte förstår": "Synology sent an answer that SynoArgus does not understand",
}


def lang():
    """SynoArgus språk: larmtexter, loggar och notifieringar."""
    return config.get("language") or "sv"


def tr(msg, /, **kw):
    if (request_lang.get() or lang()) == "en":
        msg = EN.get(msg, msg)
    return msg.format(**kw) if kw else msg
