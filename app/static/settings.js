/* SynoArgus – listan Inställningar och sidorna under System. Laddas efter app.js. */
'use strict';

Object.assign(EN, {
  'Radera allt': 'Delete everything',
  'Övervakning': 'Monitoring', 'System': 'System', 'Anslutning': 'Connection', 'AI-modell': 'AI model', 'Inloggning och säkerhet': 'Login and security',
  'App och språk': 'App and language', 'Fel': 'Error', 'Hämtar…': 'Loading…', 'Alla inställningar': 'All settings',
  '1 kamera på': '1 camera on', '{n} kameror på': '{n} cameras on', '{n} av': '{n} off', 'Inga kameror tillagda': 'No cameras added',
  '{n} på': '{n} on', 'Ingen notifiering är på': 'No notification is on', 'Pågår på {cam}': 'Running on {cam}', 'Nu: {m}': 'Now: {m}',
  'Inloggad som {u}': 'Logged in as {u}', 'Kan inte logga in': 'Cannot log in', 'Sparar i {d} dagar': 'Keeps {d} days', 'Sparar för alltid': 'Keeps for ever', 'högst {m} MB': 'at most {m} MB',
  'Bara tjänstekontot kan logga in': 'Only the service account can log in', 'Alla DSM-konton kan logga in': 'All DSM accounts can log in', '{n} konton kan logga in': '{n} accounts can log in',
  '1 konto kan logga in': '1 account can log in', 'Exportera och importera': 'Export and import',
  'Kameran är på': 'The camera is on', 'Av = SynoArgus analyserar inte kameran och larmar inte.': 'Off = SynoArgus does not analyse the camera and does not alarm.',
  'Vad ger en händelse?': 'What gives an event?', 'Zoner och område': 'Zones and area', 'Testa': 'Test', 'Rörelse': 'Motion', 'Kalibrering': 'Calibration', 'Koppling': 'Link',
  'alla lägen': 'all modes', 'Inga typer valda – kameran larmar aldrig': 'No types selected – the camera never alarms', '1 zon': '1 zone', '{n} zoner': '{n} zones', 'Inga zoner': 'No zones',
  'analysområde ritat': 'analysis area drawn', 'hela bilden analyseras': 'the whole picture is analysed', 'Ta en bild eller visa live': 'Take a picture or show live',
  'Kunde inte läsas': 'Could not be read', 'Regeln behöver rättas': 'The rule needs fixing', 'Regel finns i Surveillance Station': 'Rule exists in Surveillance Station',
  'Regeln pekar på en gammal adress': 'The rule points to an old address', 'Ingen regel – kameran larmar inte': 'No rule – the camera does not alarm', 'Sköts av kameran själv': 'Handled by the camera itself',
  'Känslighet {s} · tröskel {t}': 'Sensitivity {s} · threshold {t}', 'Inte gjord': 'Not done', 'Pågår till {d}': 'Running until {d}', 'Klar – se förslaget': 'Done – see the proposal',
  'Kräver en regel för kameran i Surveillance Station (se Koppling).': 'Requires a rule for the camera in Surveillance Station (see Link).',
  'Lägre känslighet': 'Lower sensitivity', 'Högre känslighet': 'Higher sensitivity', 'Lägre tröskel': 'Lower threshold', 'Högre tröskel': 'Higher threshold',
  'Analyserad bild': 'Analysed picture', 'Kalibreringens längd': 'Length of the calibration', 'Typ av notifiering': 'Type of notification', 'Lägets namn': 'Name of the mode', 'Förstora bilden från {c}': 'Enlarge the picture from {c}', 'Bild': 'Picture',
  'Notifieringar som pekar på {c}: {n}. Ändra eller ta bort dem.': 'Notifications that point to {c}: {n}. Change or remove them.',
  'Regeln för {c} finns kvar i Surveillance Station. Ta bort den där, under Action Rule.': 'The rule for {c} is still in Surveillance Station. Remove it there, under Action Rule.',
  'Kunde inte ta bort kameran: {e}': 'Could not remove the camera: {e}', 'Kunde inte logga ut: {e}': 'Could not log out: {e}',
  'Hoppades över – utvärdering av modeller pågick': 'Skipped – models were being evaluated',
  'Kryptera anslutningen (TLS)': 'Encrypt the connection (TLS)', 'Kontrollera certifikatet': 'Check the certificate',
  'Sidan är öppnad utan kryptering (http). Lösenordet kan läsas av den som avlyssnar nätet. Använd https om du når SynoArgus utanför hemnätet.': 'The page is opened without encryption (http). Anyone listening on the network can read the password. Use https if you reach SynoArgus from outside your home network.',
  'SynoArgus är låst': 'SynoArgus is locked', 'Inställningsfilen är skadad och går inte att läsa. Inget skrivs över.': 'The settings file is damaged and cannot be read. Nothing is overwritten.',
  'Gör så här: Öppna mappen data i SynoArgus-mappen på din NAS med File Station. Ersätt config.json med en fungerande kopia, till exempel från Hyper Backup. Starta sedan om SynoArgus i Container Manager.': 'Do this: Open the folder data in the SynoArgus folder on your NAS with File Station. Replace config.json with a working copy, for example from Hyper Backup. Then restart SynoArgus in Container Manager.',
  'Har du ingen kopia: flytta undan config.json och config.json.bak och starta om. Då börjar installationen från början.': 'If you have no copy: move config.json and config.json.bak away and restart. The setup then starts from the beginning.',
  'Försök igen': 'Try again', 'SynoArgus adress (för länkar i larm och webhooks)': 'SynoArgus address (for links in alarms and webhooks)',
  'Kontrollera certifikatet för SSO': 'Check the certificate for SSO', 'Slå av bara om din NAS har ett eget, självsignerat certifikat.': 'Turn off only if your NAS has its own self-signed certificate.',
  'Inloggade enheter': 'Logged-in devices', 'Loggar ut alla webbläsare och telefoner, även den här.': 'Logs out all browsers and phones, including this one.', 'Logga ut överallt': 'Log out everywhere',
  'Logga ut alla enheter, även den här?': 'Log out all devices, including this one?',
  'Nyckel till webhooks': 'Key for webhooks', 'Nyckeln ingår i alla adresser som andra system anropar. Byt den om någon obehörig kan ha sett en adress. Reglerna i Surveillance Station uppdateras om kontot får göra det. Adresser i andra system, t.ex. Homey, måste du byta själv.': 'The key is part of every address that other systems call. Change it if someone unauthorised may have seen an address. The rules in Surveillance Station are updated if the account is allowed to. Addresses in other systems, e.g. Homey, you must change yourself.',
  'Byt nyckel': 'Change key', 'Byta nyckel? Alla gamla adresser slutar fungera direkt.': 'Change the key? All old addresses stop working at once.', 'Nyckeln är bytt.': 'The key has been changed.',
  'Uppdaterade regler: {c}.': 'Updated rules: {c}.', 'Kunde inte uppdatera regeln för {c}. Öppna kameran > Koppling och uppdatera adressen.': 'Could not update the rule for {c}. Open the camera > Link and update the address.',
  'Adresser för styrning': 'Addresses for control', 'Adresser för lägen och bevakning finns på sidorna Lägen och Bevakning.': 'Addresses for modes and watch are on the pages Modes and Watch.',
  'Du får se vad som ändras innan något sparas.': 'You see what changes before anything is saved.', 'Det här ändras': 'This changes', 'Filen ändrar ingenting.': 'The file changes nothing.',
  'Läggs till': 'Added', 'Tas bort': 'Removed', 'Ändras': 'Changed', 'Inställningar som ändras': 'Settings that change', 'Lägesbyten': 'Mode changes',
  'NAS-adressen byts från {a} till {b}.': 'The NAS address changes from {a} to {b}.', 'Vem som får logga in ändras från {a} till {b}.': 'Who may log in changes from {a} to {b}.', 'alla': 'everyone',
  'Nyckeln till webhooks byts. Adresser i andra system slutar fungera.': 'The key for webhooks changes. Addresses in other systems stop working.',
  'Lösenord som måste skrivas in igen efteråt, eftersom adressen är en annan: {n}.': 'Passwords that must be entered again afterwards, because the address is different: {n}.',
  'Ersätt inställningarna': 'Replace the settings', '{a} skickar till {b}': '{a} sends to {b}', 'Kunde inte läsa filen: {e}': 'Could not read the file: {e}',
  'Nytt certifikat': 'New certificate', 'Nytt certifikat att godkänna': 'New certificate to approve', 'En server visar ett annat certifikat än det som är sparat': 'A server shows another certificate than the saved one',
  'Kryssa i om NAS:en har ett certifikat från en vanlig utfärdare, t.ex. Let\'s Encrypt. Utan kryss sparar SynoArgus NAS:ens certifikat vid första kontakten och skickar inte lösenordet om det byts.': 'Tick this if the NAS has a certificate from an ordinary issuer, e.g. Let\'s Encrypt. Otherwise SynoArgus saves the certificate of the NAS at the first contact and does not send the password if it changes.',
  'Adressen börjar med http: lösenordet skickas utan kryptering på hemnätet. Använd hellre https och port 5001.': 'The address starts with http: the password is sent without encryption on the home network. Use https and port 5001 instead.',
  'Listan är tom: alla konton på NAS:en kan logga in, se kamerorna och ändra allt. Skriv de konton som ska få logga in.': 'The list is empty: every account on the NAS can log in, see the cameras and change everything. Enter the accounts that may log in.',
  'Stängs ett konto av i DSM är det inloggat här tills du tar bort det ur listan eller loggar ut överallt.': 'An account that is disabled in DSM stays logged in here until you remove it from the list or log out everywhere.',
  'Byt även nyckeln till webhooks': 'Change the key for webhooks too', 'Den som har varit inloggad kan ha sett nyckeln. Kryssa i om någon obehörig har varit inne. Adresser i andra system måste du sedan byta själv.': 'Anyone who has been logged in may have seen the key. Tick this if someone unauthorised has been in. You must then change the addresses in other systems yourself.',
  'Nyckeln byts också: alla gamla adresser slutar fungera direkt.': 'The key changes too: all old addresses stop working at once.',
  '{a} visar ett annat certifikat': '{a} shows another certificate', 'Inget lösenord skickas dit förrän du har godkänt bytet. Har du bytt certifikat i DSM eller installerat om NAS:en är det väntat. Annars kan någon annan utge sig för att vara NAS:en: godkänn då inte.': 'No password is sent there until you have approved the change. If you have changed the certificate in DSM or reinstalled the NAS, this is expected. Otherwise someone else may be pretending to be the NAS: do not approve then.',
  'Jämför med certifikatet i DSM: öppna NAS:en i webbläsaren, tryck på hänglåset och läs fingeravtrycket SHA-256.': 'Compare with the certificate in DSM: open the NAS in the browser, press the padlock and read the SHA-256 fingerprint.',
  'Nytt': 'New', 'Sparat': 'Saved', 'Godkänn det nya certifikatet': 'Approve the new certificate', 'Certifikatet är godkänt': 'The certificate is approved',
  'på': 'on', '{x} ändras från {a} till {b}.': '{x} changes from {a} to {b}.', 'Logga in med SSO': 'Log in with SSO',
  'SynoArgus svarar inte. Kontrollera nätet och försök igen.': 'SynoArgus does not answer. Check the network and try again.', 'Kan inte nå SynoArgus. Kontrollera nätet och försök igen.': 'Cannot reach SynoArgus. Check the network and try again.',
  'Engångskod från loggen': 'One-time code from the log', 'Koden visar att det är du som installerar. Den står i DSM: Container Manager > Container > synoargus > Logg.': 'The code shows that it is you who installs. It is in DSM: Container Manager > Container > synoargus > Log.',
  'För många försök, vänta 5 minuter': 'Too many attempts, wait 5 minutes', 'Händelserna kunde inte hämtas: {e}': 'The events could not be fetched: {e}',
  'Föregående': 'Previous', 'Nästa': 'Next', 'Visa {c} i helskärm': 'Show {c} in full screen',
});

/* ---------------------------------------------------------------- ikoner och rader */
const ICONS = {
  camera: '<path d="M4 7h11a2 2 0 0 1 2 2v6a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zM17 11l5-3v8l-5-3"/>',
  bell: '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
  eye: '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  moon: '<path d="M20 14A8 8 0 1 1 10 4a7 7 0 0 0 10 10z"/>',
  link: '<path d="M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1M14 10a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  disk: '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  save: '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
  app: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  zone: '<path d="M4 8V4h4M16 4h4v4M20 16v4h-4M8 20H4v-4"/><rect x="8" y="8" width="8" height="8"/>',
  play: '<path d="M7 4l13 8-13 8z"/>',
  motion: '<path d="M2 12h4l3-8 5 16 3-8h5"/>',
  tune: '<path d="M4 7h10M18 7h2M4 17h2M10 17h10"/><circle cx="16" cy="7" r="2"/><circle cx="8" cy="17" r="2"/>',
};
const svgIcon = n => `<svg class="ico" viewBox="0 0 24 24" width="22" height="22" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICONS[n]}</svg>`;
/* en rad i en lista: ikon, namn och läge. st = {text} eller {bad} (rött) */
function menuRow(id, icon, name, st = {}, on = false) {
  return `<button type="button" class="mrow" data-go="${esc(id)}" ${on ? 'aria-current="page"' : ''}>${svgIcon(icon)}<span class="mtext"><b>${esc(name)}</b>
    <span class="mstat ${st.bad ? 'err' : ''}">${st.bad ? '⚠ ' : ''}${esc(st.bad || st.text || '')}</span></span><span class="mchev" aria-hidden="true">›</span></button>`;
}

const SET_GROUPS = [
  ['Övervakning', [['cameras', 'camera', 'Kameror'], ['notifiers', 'bell', 'Notifiering'], ['watch', 'eye', 'Bevakning'], ['modes', 'moon', 'Lägen']]],
  ['System', [['connection', 'link', 'Anslutning'], ['ai', 'chip', 'AI-modell'], ['storage', 'disk', 'Lagring'], ['login', 'lock', 'Inloggning och säkerhet'], ['backup', 'save', 'Säkerhetskopia'], ['app', 'app', 'App och språk']]],
];
const onlyServiceAccount = () => {
  const c = S.cfg, au = (c.auth.allowed_users || []).map(u => u.toLowerCase());
  return !!au.length && c.auth.dsm_login && au.every(u => u === (c.synology.user || '').toLowerCase());
};
/* nya SSO-inloggningar kontrollerar certifikatet; äldre behåller det de hade */
const ssoTlsShown = () => { const s = S.cfg.auth.sso; return s.enabled ? !!S.ssoTls : s.verify_tls !== false; };
function setStatus() {
  const c = S.cfg, cams = Object.values(c.cameras || {}), on = cams.filter(x => x.enabled).length, no = (c.notifiers || []).filter(n => n.enabled).length;
  const users = (c.auth.allowed_users || []).length;
  return {
    cameras: cams.length ? { text: t(on === 1 ? '1 kamera på' : '{n} kameror på', { n: on }) + (cams.length > on ? ' · ' + t('{n} av', { n: cams.length - on }) : '') } : { bad: t('Inga kameror tillagda') },
    notifiers: no ? { text: t('{n} på', { n: no }) } : { bad: t('Ingen notifiering är på') },
    watch: { text: S.state.watch ? t('Pågår på {cam}', { cam: S.state.watch }) : t('Inte igång') },
    modes: { text: c.mode?.current ? t('Nu: {m}', { m: modeName(c.mode.current) }) : '' },
    connection: S.syn?.certificates?.length ? { bad: t('Nytt certifikat att godkänna') } : S.syn && !S.syn.ok ? { bad: t('Kan inte logga in') } : { text: t('Inloggad som {u}', { u: c.synology.user }) },
    ai: { text: c.detector.model },
    storage: { text: (c.storage.days_to_keep ? t('Sparar i {d} dagar', { d: c.storage.days_to_keep }) : t('Sparar för alltid')) + (c.storage.max_mb ? ', ' + t('högst {m} MB', { m: c.storage.max_mb }) : '') },
    login: onlyServiceAccount() ? { bad: t('Bara tjänstekontot kan logga in') } : { text: !users ? t('Alla DSM-konton kan logga in') : t(users === 1 ? '1 konto kan logga in' : '{n} konton kan logga in', { n: users }) },
    backup: { text: t('Exportera och importera') },
    app: { text: (S.lang === 'en' ? 'English' : 'Svenska') + ' · ' + (c.timezone || 'UTC').replace(/_/g, ' ') },
  };
}
function drawSetNav() {
  const box = $('#setNav'); if (!box || box.hidden || !S.cfg) return;
  const st = setStatus();
  const html = `<h2>${t('Inställningar')}</h2>` + SET_GROUPS.map(([g, rows]) => `<h3>${t(g)}</h3><div class="menu">${rows.map(([id, icon, name]) => menuRow(id, icon, t(name), st[id], id === S.sub)).join('')}</div>`).join('');
  if (box._html === html) return;                       // rita inte om i onödan: fokus ligger kvar
  const focus = box.contains(document.activeElement) ? document.activeElement.dataset.go : null;
  box._html = html; box.innerHTML = html; box.setAttribute('aria-label', t('Alla inställningar'));
  if (focus) box.querySelector(`[data-go="${focus}"]`)?.focus();
}
$('#setNav').addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b) go('settings', b.dataset.go); });

/* ---------------------------------------------------------------- sidorna under System */
/* varje sida: html, body (det som sparas) och eventuellt after (körs när sidan ritats) */
const SET_PAGES = {
  connection: {
    title: 'Anslutning',
    html: c => `<div id="connCard"></div>
      <div class="panel"><h3>Surveillance Station</h3><div class="grid">
        <label class="f">${t('NAS-adress')}<input name="syn.url" value="${esc(c.synology.url)}"></label>
        <label class="f">${t('Användare')}<input name="syn.user" value="${esc(c.synology.user)}" autocomplete="off"></label>
        <label class="f">${t('Lösenord')}<input name="syn.password" type="password" value="${esc(c.synology.password)}" autocomplete="new-password"></label>
        <label class="f">${t('Bildkvalitet')}<select name="syn.quality">${[['high', t('Hög')], ['balanced', t('Balanserad')], ['low', t('Låg bandbredd')]].map(([v, l]) => `<option value="${v}" ${c.synology.quality === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
        <p class="hint-box">${t('Motsvarar strömprofilerna i Surveillance Station. Hög (huvudströmmen) ger AI:n flest pixlar och rekommenderas; Balanserad och Låg kan vara kamerans mindre extraström, där personer långt bort blir för små.')}</p>
      </div>
      <label class="check"><input type="checkbox" name="syn.verify_tls" ${c.synology.verify_tls ? 'checked' : ''}> ${t('Kontrollera HTTPS-certifikat')}</label>
      <p class="hint-box under">${t('Kryssa i om NAS:en har ett certifikat från en vanlig utfärdare, t.ex. Let\'s Encrypt. Utan kryss sparar SynoArgus NAS:ens certifikat vid första kontakten och skickar inte lösenordet om det byts.')}</p>
      ${/^http:/i.test(c.synology.url) ? `<p class="hint-box under">⚠ ${t('Adressen börjar med http: lösenordet skickas utan kryptering på hemnätet. Använd hellre https och port 5001.')}</p>` : ''}
      <label class="check"><input type="checkbox" name="syn.notify_login" ${c.synology.notify_login !== false ? 'checked' : ''}> ${t('Skicka notis om SynoArgus inte kan logga in')}</label>
      <p class="hint-box under">${t('Till alla aktiva notifieringar, och en till när det fungerar igen.')}</p></div>
      <div class="panel"><label class="f">${t('SynoArgus adress (för länkar i larm och webhooks)')}<input name="public_url" value="${esc(c.public_url)}" placeholder="http://192.168.1.10:8686"></label></div>`,
    body: (val, chk) => ({ synology: { url: val('syn.url').trim(), user: val('syn.user').trim(), password: val('syn.password'), quality: val('syn.quality'), verify_tls: chk('syn.verify_tls'), notify_login: chk('syn.notify_login') }, public_url: val('public_url').trim() }),
    after: () => { drawConnCard(); pollSynology().then(drawConnCard); },
    saved: async () => {             // prova inloggningen direkt, så att ett fel syns här
      try { const st = await api('/api/synology/retry', { method: 'POST' }); setSynPill(st); if (!st.ok) toast(synText(st), true); } catch (e) { toast(e.message, true); }
      drawConnCard();
    },
  },
  ai: {
    title: 'AI-modell',
    html: c => {
      const models = S.models.length ? S.models : [{ name: c.detector.model, source: 'builtin' }], cams = Object.keys(c.cameras || {}), d = c.defaults;
      const n = (k, label, extra) => `<label class="f">${t(label)}<input type="number" name="def.${k}" ${extra} value="${d[k]}"></label>`;
      return `<div class="panel"><div class="grid">
        <label class="f">${t('Modell')}<select name="det.model">${models.map(m => `<option value="${esc(m.name)}" ${c.detector.model === m.name ? 'selected' : ''}>${esc(m.name)} – ${modelHint(m.name)} (${m.source === 'user' ? t('egen') : t('inbyggd')})</option>`).join('')}</select><span class="hint">${t('Jämför modellerna med Utvärdera modeller nedan – under 1 s per bild är bra. Egna modeller (t.ex. YOLO26) läggs till med konverteraren, se guiden på GitHub.')}</span></label>
        <label class="f">${t('Beräkning')}<select name="det.device">${[['AUTO', t('Automatiskt (grafikkrets om den finns)')], ['GPU', t('Grafikkrets')], ['CPU', t('Processor')]].map(([v, l]) => `<option value="${v}" ${c.detector.device === v ? 'selected' : ''}>${l}</option>`).join('')}</select></label>
        <p class="muted small" id="modelHint" hidden role="status" style="grid-column:1/-1;margin:0"></p>
      </div></div>
      <div class="panel"><h3>${t('Utvärdera modeller')}</h3>
        <p class="muted small" style="margin-top:0">${t('Tar en bild från kameran och låter varje installerad modell analysera den med kamerans inställningar. Larm och bevakning pausas medan det pågår. Utvärdera gärna under olika ljusförhållanden.')}</p>
        <div class="row">
          <select id="evCam" data-nosave style="width:auto" aria-label="${t('Kamera')}">${cams.map(x => `<option>${esc(x)}</option>`).join('')}</select>
          <label class="check"><input type="checkbox" id="evBoth" data-nosave> ${t('Jämför processor och grafikkrets')}</label>
          <button type="button" class="btn" id="evStart" ${cams.length ? '' : 'disabled'}>${t('Utvärdera')}</button>
          <button type="button" class="btn" id="evCancel" hidden>${t('Avbryt')}</button>
          <button type="button" class="btn" id="evDelete" hidden>${t('Radera')}</button>
        </div>
        <div id="evProg" class="small muted" role="status"></div>
        <div id="evGrid" class="evgrid"></div></div>
      <div class="panel"><h3>${t('Standardvärden för kameror')}</h3><div class="grid">
        ${n('threshold', 'Säkerhet minst (%)', 'min="10" max="95"')}${n('min_width', 'Minsta bredd (px)', 'min="0"')}${n('min_height', 'Minsta höjd (px)', 'min="0"')}
        ${n('cooldown_s', 'Tyst efter larm (s)', 'min="0"')}${n('delay_s', 'Minsta tid mellan analyser (s)', 'min="0"')}${n('max_snapshots', 'Antal bilder vid rörelse', 'min="1" max="5"')}${n('snapshot_interval_ms', 'Tid mellan bilder (ms)', 'min="100" step="100"')}
      </div></div>`;
    },
    // modellen skickas bara när den byts: standardvärdena ska gå att spara även om modellfilen saknas
    body: val => ({ ...(val('det.model') !== S.cfg.detector.model || val('det.device') !== (S.cfg.detector.device || 'AUTO') ? { detector: { model: val('det.model'), device: val('det.device') } } : {}),
      defaults: Object.fromEntries(['threshold', 'min_width', 'min_height', 'cooldown_s', 'delay_s', 'max_snapshots', 'snapshot_interval_ms'].map(k => [k, Number(val('def.' + k))])) }),
    after: form => {                 // byte av AI-modell: tala om att det kan ta tid att spara
      const m = form.elements['det.model'], d = form.elements['det.device'];
      const hint = () => {
        if (S.saving) return;
        $('#modelHint').textContent = t('Modellen laddas när du sparar. Första gången kan ta upp till en minut.');
        $('#modelHint').hidden = m.value === S.cfg.detector.model && d.value === (S.cfg.detector.device || 'AUTO');
      };
      SET_PAGES.ai.hint = hint;
      m.addEventListener('change', hint); d.addEventListener('change', hint);
      drawEvaluate();
    },
    saving: b => {                   // modellen laddas innan servern svarar
      if (!b.detector) return;
      S.saving = '⏳ ' + t('Laddar modell…');
      $('#modelHint').textContent = S.saving; $('#modelHint').hidden = false;
    },
    // gick modellen inte att ladda är valet ändå sparat
    failed: async b => { if (b.detector) await loadConfig(); return !!b.detector && S.cfg.detector.model === b.detector.model && (S.cfg.detector.device || 'AUTO') === b.detector.device; },
  },
  storage: {
    title: 'Lagring',
    html: c => `<div class="panel"><div class="grid">
        <label class="f">${t('Spara bilder i (dagar)')}<input type="number" name="sto.days_to_keep" min="0" value="${c.storage.days_to_keep}"><span class="hint">${t('0 = spara för alltid')}</span></label>
        <label class="f">${t('Högst (MB)')}<input type="number" name="sto.max_mb" min="0" step="100" value="${c.storage.max_mb ?? 2000}"><span class="hint">${t('0 = ingen gräns. Det som inträffar först gäller – de äldsta händelserna tas bort.')}</span></label>
      </div>
      <label class="check"><input type="checkbox" name="sto.save_empty" ${c.storage.save_empty ? 'checked' : ''}> ${t('Spara även analyser utan larm')}</label>
      <p class="small muted" id="stoUsage" style="margin:10px 0 0">…</p></div>
      <p><button type="button" class="btn danger" id="clearEvents">${t('Rensa alla händelser')}</button></p>`,
    body: (val, chk) => ({ storage: { days_to_keep: Number(val('sto.days_to_keep')), max_mb: Number(val('sto.max_mb') || 0), save_empty: chk('sto.save_empty') } }),
    after: () => {
      const show = async () => { let s = ''; try { s = usageText(await api('/api/storage')); } catch (e) { /* */ } if ($('#stoUsage')) $('#stoUsage').textContent = s; };
      show();
      $('#clearEvents').onclick = async () => {
        if (!await askYes(t('Radera alla händelser och bilder? Det går inte att ångra.'), t('Radera allt'))) return;
        try { const r = await api('/api/events', { method: 'DELETE' }); toast(t('{n} händelser raderades', { n: r.deleted })); show(); } catch (e) { toast(e.message, true); }
      };
    },
  },
  login: {
    title: 'Inloggning och säkerhet',
    html: c => {
      const sso = c.auth.sso, cams = Object.keys(c.cameras || {});
      return `<div class="panel"><h3>${t('Vem får logga in i SynoArgus?')}</h3>
        <label class="check"><input type="checkbox" name="auth.dsm_login" ${c.auth.dsm_login ? 'checked' : ''}> ${t('Logga in med DSM-konto')}</label>
        <label class="f" style="margin-top:8px">${t('Tillåtna DSM-konton (kommaseparerat, tomt = alla)')}<input name="auth.allowed_users" autocapitalize="off" value="${esc((c.auth.allowed_users || []).join(', '))}"></label>
        ${!(c.auth.allowed_users || []).length ? `<p class="small err" style="margin:8px 0 0">⚠ ${t('Listan är tom: alla konton på NAS:en kan logga in, se kamerorna och ändra allt. Skriv de konton som ska få logga in.')}</p>` : ''}
        <p class="muted small" style="margin:8px 0 0">${t('Stängs ett konto av i DSM är det inloggat här tills du tar bort det ur listan eller loggar ut överallt.')}</p>
        ${onlyServiceAccount() ? `<p class="small err" style="margin:8px 0 0">⚠ ${t('Bara tjänstekontot {u} får logga in. Byts dess lösenord kommer du inte in i SynoArgus. Lägg till ditt eget DSM-konto.', { u: esc(c.synology.user) })}</p>` : ''}
      </div>
      <div class="panel"><h3>Synology SSO</h3>
        <p class="muted small" style="margin-top:0">${t('Installera SSO Server i DSM, aktivera OIDC och lägg till SynoArgus som app med omdirigerings-URI nedan.')}</p>
        <label class="check"><input type="checkbox" name="sso.enabled" ${sso.enabled ? 'checked' : ''}> ${t('Aktivera SSO')}</label>
        <div class="grid" style="margin-top:8px">
          <label class="f">${t('Issuer / Well-known-adress')}<input name="sso.issuer" value="${esc(sso.issuer)}" placeholder="https://nas:5001/webman/sso"></label>
          <label class="f">${t('Klient-id (Application ID)')}<input name="sso.client_id" value="${esc(sso.client_id)}"></label>
          <label class="f">${t('Klienthemlighet (Application Secret)')}<input name="sso.client_secret" type="password" value="${esc(sso.client_secret)}" autocomplete="new-password"></label>
          <label class="f">${t('Omdirigerings-URI')}<input name="sso.redirect_url" value="${esc(sso.redirect_url || (S.triggerBase + '/auth/sso/callback'))}"></label>
        </div>
        <label class="check"><input type="checkbox" name="sso.verify_tls" ${ssoTlsShown() ? 'checked' : ''}> ${t('Kontrollera certifikatet för SSO')}</label>
        <p class="hint-box under">${t('Slå av bara om din NAS har ett eget, självsignerat certifikat.')}</p></div>
      <div class="panel"><h3>${t('Inloggade enheter')}</h3><p class="muted small" style="margin-top:0">${t('Loggar ut alla webbläsare och telefoner, även den här.')}</p>
        <label class="check" style="margin-bottom:10px"><input type="checkbox" id="logoutKey" data-nosave> ${t('Byt även nyckeln till webhooks')}</label>
        <p class="hint-box under">${t('Den som har varit inloggad kan ha sett nyckeln. Kryssa i om någon obehörig har varit inne. Adresser i andra system måste du sedan byta själv.')}</p>
        <button type="button" class="btn danger" id="logoutAll" style="margin-top:10px">${t('Logga ut överallt')}</button></div>
      <div class="panel"><h3>${t('Nyckel till webhooks')}</h3><p class="muted small" style="margin-top:0">${t('Nyckeln ingår i alla adresser som andra system anropar. Byt den om någon obehörig kan ha sett en adress. Reglerna i Surveillance Station uppdateras om kontot får göra det. Adresser i andra system, t.ex. Homey, måste du byta själv.')}</p>
        <button type="button" class="btn danger" id="rotate">${t('Byt nyckel')}</button><div id="rotateOut" role="status"></div></div>
      <div class="panel"><h3>${t('Adresser för styrning')}</h3>
        <p class="muted small" style="margin-top:0">${t('Slå på eller av analysen per kamera, t.ex. från Homey. Surveillance Station påverkas inte.')} ${t('Adresser för lägen och bevakning finns på sidorna Lägen och Bevakning.')}</p>
        <div class="grid">
          <label class="f">${t('Kamera')}<select id="ctlCam" data-nosave><option value="all">${t('Alla kameror')}</option>${cams.map(x => `<option value="${esc(x)}">${esc(x)}</option>`).join('')}</select></label>
          <label class="f">${t('Åtgärd')}<select id="ctlAct" data-nosave><option value="off">${t('Slå av')} (off)</option><option value="on">${t('Slå på')} (on)</option><option value="toggle">${t('Växla')} (toggle)</option><option value="status">${t('Visa läge')} (status)</option></select></label>
        </div><div style="margin-top:10px" id="ctlUrlBox"></div></div>`;
    },
    body: (val, chk) => ({ auth: { dsm_login: chk('auth.dsm_login'), allowed_users: val('auth.allowed_users'),
      sso: { enabled: chk('sso.enabled'), issuer: val('sso.issuer').trim().replace(/\/\.well-known\/openid-configuration$/, ''), client_id: val('sso.client_id').trim(), client_secret: val('sso.client_secret'), redirect_url: val('sso.redirect_url').trim(),
        ...(chk('sso.verify_tls') !== ssoTlsShown() ? { verify_tls: chk('sso.verify_tls') } : {}) } } }),
    after: () => {
      const url = () => { $('#ctlUrlBox').innerHTML = copyRow('ctlUrl', `${S.triggerBase}/api/control?token=${encodeURIComponent(S.cfg.trigger_token)}&camera=${encodeURIComponent($('#ctlCam').value)}&action=${$('#ctlAct').value}`); };
      $('#ctlCam').onchange = url; $('#ctlAct').onchange = url; url();
      $('#logoutAll').onclick = async () => {
        const key = $('#logoutKey').checked;
        if (!await askYes(t('Logga ut alla enheter, även den här?') + (key ? ' ' + t('Nyckeln byts också: alla gamla adresser slutar fungera direkt.') : ''), t('Logga ut överallt'))) return;
        try {
          const r = await api('/api/logout-all', { method: 'POST', body: { new_key: key } });
          if (r.key?.failed.length) await askYes(t('Kunde inte uppdatera regeln för {c}. Öppna kameran > Koppling och uppdatera adressen.', { c: r.key.failed.join(', ') }), t('Stäng'), { danger: false, no: '' });
          S.dirty = null; S.state.logged_in = false; render(); } catch (e) { toast(e.message, true); }
      };
      $('#rotate').onclick = async () => {
        if (!await askYes(t('Byta nyckel? Alla gamla adresser slutar fungera direkt.'), t('Byt nyckel'))) return;
        $('#rotate').disabled = true;
        try {
          const r = await api('/api/token/rotate', { method: 'POST' });
          await loadConfig(); if (!$('#rotateOut')) return;
          url();
          $('#rotateOut').innerHTML = `<p class="okc small">✓ ${t('Nyckeln är bytt.')} ${r.updated.length ? esc(t('Uppdaterade regler: {c}.', { c: r.updated.join(', ') })) : ''}</p>`
            + (r.failed.length ? `<p class="warnbox">⚠ ${esc(t('Kunde inte uppdatera regeln för {c}. Öppna kameran > Koppling och uppdatera adressen.', { c: r.failed.join(', ') }))} ${esc(r.error || '')}</p>` : '');
        } catch (e) { toast(e.message, true); }
        if ($('#rotate')) $('#rotate').disabled = false;
      };
    },
  },
  backup: {
    title: 'Säkerhetskopia',
    html: () => `<div class="panel"><h3>${t('Exportera')}</h3>
        <label class="check"><input type="checkbox" id="expSecrets" data-nosave> ${t('Ta med lösenord och nycklar')}</label>
        <p class="hint-box under">${t('Kryssar du i innehåller filen lösenord i klartext. Förvara den säkert.')}</p>
        <button type="button" class="btn" id="expBtn">${t('Exportera')}</button></div>
      <div class="panel"><h3>${t('Importera')}</h3><p class="muted small" style="margin-top:0">${t('Du får se vad som ändras innan något sparas.')}</p>
        <button type="button" class="btn" id="impBtn">${t('Importera')}…</button><input type="file" id="impFile" data-nosave accept="application/json,.json" hidden>
        <div id="impOut" tabindex="-1"></div></div>`,
    after: () => {
      $('#expBtn').onclick = () => { location.href = `/api/export?secrets=${$('#expSecrets').checked ? 1 : 0}`; };
      $('#impBtn').onclick = () => $('#impFile').click();
      $('#impFile').onchange = async e => {
        const f = e.target.files[0], out = $('#impOut'); e.target.value = ''; out.innerHTML = '';
        if (!f) return;
        let data, p;
        try { data = JSON.parse(await f.text()); } catch (err) { return toast(t('Filen kunde inte läsas'), true); }
        try { p = await api('/api/import?preview=1', { method: 'POST', body: data }); }
        catch (err) { out.innerHTML = `<p class="err">${esc(t('Kunde inte läsa filen: {e}', { e: err.message }))}</p>`; return; }
        out.innerHTML = importHtml(p); out.focus();
        $('#impNo').onclick = () => { out.innerHTML = ''; $('#impBtn').focus(); };
        if ($('#impYes')) $('#impYes').onclick = async () => {
          $('#impYes').disabled = true;
          try {
            const r = await withPassword(pw => api('/api/import', { slow: true, method: 'POST', body: { ...data, _confirm: pw } }));
            toast(t('Importerat: {c} kameror, {n} notifieringar', { c: r.cameras, n: r.notifiers }));
            await sleep(800); location.reload();
          } catch (err) { toast(err.message, true); if ($('#impYes')) $('#impYes').disabled = false; }
        };
      };
    },
  },
  app: {
    title: 'App och språk',
    html: c => `<div class="panel"><h3>${t('Språk och tidszon')}</h3><div class="grid">
        <label class="f">${t('Språk')}<select name="language"><option value="sv" ${S.lang === 'sv' ? 'selected' : ''}>Svenska</option><option value="en" ${S.lang === 'en' ? 'selected' : ''}>English</option></select></label>
        <label class="f">${t('Tidszon')}<select name="timezone">${tzOptions(c.timezone || 'UTC')}</select><span class="hint">${t('Används för klockslag i larm och filnamn.')}</span></label></div></div>
      <div class="panel"><h3>${t('Översikt')}</h3>
        <label class="check"><input type="checkbox" name="ov.sound" ${c.overview?.sound !== false ? 'checked' : ''}> ${t('Ljud på direkt i helskärm')}</label>
        <p class="hint-box under">${t('Webbläsare kan kräva ett tryck innan ljud spelas.')}</p>
        <label class="check"><input type="checkbox" name="ov.debug" ${c.overview?.debug ? 'checked' : ''}> ${t('Visa rådata för felsökning i Översikt')}</label></div>
      <div class="panel"><h3>${t('Installera som app')}</h3>
        <p class="muted small" style="margin-top:0">${t('Lägg SynoArgus på hemskärmen eller skrivbordet, med egen ikon och eget fönster.')}</p><div id="pwaBox"></div></div>`,
    body: (val, chk) => ({ language: val('language'), timezone: val('timezone').trim() || 'UTC', overview: { sound: chk('ov.sound'), debug: chk('ov.debug') } }),
    after: () => drawPwa(),
    saved: body => {
      if (body.language === S.lang) return;
      try { localStorage.setItem('synoargus.lang', body.language); } catch (e) { /* */ }
      S.dirty = null; location.reload();
    },
  },
};

/* lista grupperad per världsdel; webbläsarens tidszon överst */
function tzOptions(cur) {
  let zones = [], mine = '';
  try { zones = Intl.supportedValuesOf('timeZone'); } catch (e) { zones = ['UTC', 'Europe/Stockholm', 'Europe/London', 'America/New_York']; }
  try { mine = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { /* */ }
  zones = [...new Set([cur, 'UTC', ...zones])];
  const groups = {}, opt = z => `<option value="${esc(z)}" ${z === cur ? 'selected' : ''}>${esc(z.replace(/_/g, ' '))}</option>`;
  zones.filter(z => z !== mine).forEach(z => { const g = z.includes('/') ? z.split('/')[0] : 'UTC'; (groups[g] = groups[g] || []).push(z); });
  return (mine ? `<optgroup label="${esc(t('Den här webbläsarens tidszon'))}">${opt(mine)}</optgroup>` : '')
    + Object.keys(groups).sort().map(g => `<optgroup label="${esc(g)}">${groups[g].sort().map(opt).join('')}</optgroup>`).join('');
}

function drawConnCard() {
  const box = $('#connCard'); if (!box) return;
  const st = S.syn, certs = st?.certificates || [];
  box.innerHTML = certs.map((c, i) => `<div class="panel errbox" role="alert"><h3>⚠ ${t('{a} visar ett annat certifikat', { a: esc(c.address) })}</h3>
    <p class="small">${t('Inget lösenord skickas dit förrän du har godkänt bytet. Har du bytt certifikat i DSM eller installerat om NAS:en är det väntat. Annars kan någon annan utge sig för att vara NAS:en: godkänn då inte.')}</p>
    <p class="small">${t('Jämför med certifikatet i DSM: öppna NAS:en i webbläsaren, tryck på hänglåset och läs fingeravtrycket SHA-256.')}</p>
    <p class="small" style="overflow-wrap:anywhere"><b>${t('Nytt')}:</b> <code>${esc(c.new)}</code><br><b>${t('Sparat')}:</b> <code>${esc(c.old)}</code></p>
    <button type="button" class="btn danger" data-cert="${i}">${t('Godkänn det nya certifikatet')}</button></div>`).join('') + (!st || st.ok || certs.some(c => S.cfg.synology.url.toLowerCase().startsWith(c.address)) ? '' : `<div class="panel errbox" role="alert"><h3>⚠ ${t('Kan inte logga in')}</h3><p>${esc(synText(st))}</p>
    <p class="small">${t('SynoArgus slutar försöka efter ett inloggningsfel, så att DSM inte spärrar adressen. Larm och bevakning fungerar inte under tiden.')}</p>
    <button type="button" class="btn primary" id="connRetry">${t('Försök igen')}</button></div>`);
  $$('[data-cert]', box).forEach(b => b.onclick = async () => {
    const c = certs[Number(b.dataset.cert)]; b.disabled = true;
    try {
      const r = await withPassword(pw => api('/api/certificate/trust', { method: 'POST', body: { address: c.address, fingerprint: c.new, confirm: pw } }));
      setSynPill(r); toast(r.ok ? t('Certifikatet är godkänt') : synText(r), !r.ok);
    } catch (e) { toast(e.message, true); }
    drawConnCard();
  });
  if ($('#connRetry')) $('#connRetry').onclick = async () => {
    $('#connRetry').disabled = true;
    try { const r = await api('/api/synology/retry', { method: 'POST' }); setSynPill(r); toast(r.ok ? t('Inloggad i Surveillance Station') : synText(r), !r.ok); } catch (e) { toast(e.message, true); }
    drawConnCard();
  };
}

/* vad en import ändrar */
function importHtml(p) {
  const names = { synology: 'Surveillance Station', auth: 'Inloggning och säkerhet', detector: 'AI-modell', defaults: 'Standardvärden för kameror', storage: 'Lagring', overview: 'Översikt',
    public_url: 'SynoArgus adress (för länkar i larm och webhooks)', language: 'Språk', timezone: 'Tidszon', modes: 'Lägen', mode_auto: 'Lägesbyten' };
  const noti = n => t('{a} skickar till {b}', { a: n.name, b: n.to || KIND_NAMES[n.type] || n.type });
  const rows = [['Kameror', p.cameras, x => x], ['Notifiering', p.notifiers, noti], ['Bevakning', p.watches, x => x]].flatMap(([title, d, f]) =>
    [['Läggs till', d.add], ['Ändras', d.change], ['Tas bort', d.remove]].filter(([, l]) => l.length).map(([k, l]) => `<tr><td>${t(title)}</td><td class="${k === 'Tas bort' ? 'err' : ''}">${t(k)}</td><td>${l.map(x => esc(f(x))).join('<br>')}</td></tr>`));
  if (p.sections.length) rows.push(`<tr><td>${t('Inställningar')}</td><td>${t('Ändras')}</td><td>${p.sections.map(k => esc(t(names[k] || k))).join(', ')}</td></tr>`);
  const who = l => (l || []).join(', ') || t('alla'), warn = [];
  if (p.nas.from !== p.nas.to) warn.push(t('NAS-adressen byts från {a} till {b}.', { a: p.nas.from || '–', b: p.nas.to || '–' }));
  if (who(p.users.from) !== who(p.users.to)) warn.push(t('Vem som får logga in ändras från {a} till {b}.', { a: who(p.users.from), b: who(p.users.to) }));
  if (p.sign_in) {
    const a = p.sign_in.from, b = p.sign_in.to, on = x => t(x ? 'på' : 'av'), diff = (k, title, f = x => x || '–') => { if (a[k] !== b[k]) warn.push(t('{x} ändras från {a} till {b}.', { x: t(title), a: f(a[k]), b: f(b[k]) })); };
    diff('dsm', 'Logga in med DSM-konto', on); diff('sso', 'Logga in med SSO', on); diff('issuer', 'Issuer / Well-known-adress'); diff('client', 'Klient-id (Application ID)');
    diff('redirect', 'Omdirigerings-URI'); if (a.sso || b.sso) diff('tls', 'Kontrollera certifikatet för SSO', on);
  }
  if (p.nas_tls && p.nas_tls.from !== p.nas_tls.to) warn.push(t('{x} ändras från {a} till {b}.', { x: t('Kontrollera HTTPS-certifikat') + ' (NAS)', a: t(p.nas_tls.from ? 'på' : 'av'), b: t(p.nas_tls.to ? 'på' : 'av') }));
  if (p.token) warn.push(t('Nyckeln till webhooks byts. Adresser i andra system slutar fungera.'));
  if (p.missing.length) warn.push(t('Lösenord som måste skrivas in igen efteråt, eftersom adressen är en annan: {n}.', { n: p.missing.join(', ') }));
  if (p.confirm) warn.push(t('Lösenordet för {u} behövs för att importera filen.', { u: p.confirm }));
  const any = rows.length || warn.length;
  return `<h3 style="margin-top:16px">${t('Det här ändras')}</h3>${any ? `${rows.length ? `<table>${rows.join('')}</table>` : ''}${warn.map(w => `<p class="warnbox">⚠ ${esc(w)}</p>`).join('')}` : `<p class="muted">${t('Filen ändrar ingenting.')}</p>`}
    <div class="row" style="margin-top:12px">${any ? `<button type="button" class="btn danger" id="impYes">${t('Ersätt inställningarna')}</button>` : ''}<button type="button" class="btn" id="impNo">${any ? t('Avbryt') : t('Stäng')}</button></div>`;
}

function renderSettings() {
  const P = SET_PAGES[S.sub]; if (!P) { S.sub = 'cameras'; return render(); }
  main.innerHTML = `<h2>${t(P.title)}</h2><form id="setForm" autocomplete="off">${P.html(S.cfg)}${P.body ? `<button class="btn primary save-orig" id="setSave">${t('Spara')}</button>` : ''}</form>`;
  const form = $('#setForm');
  if (P.after) P.after(form);
  if (!P.body) { form.addEventListener('submit', e => e.preventDefault()); return; }
  const f = form.elements, body = () => P.body(n => f[n].value, n => f[n].checked);
  // jämför det som står i fälten, inte det som skickas: det senare beror på vad som är sparat
  const vals = () => JSON.stringify([...f].filter(x => x.name).map(x => x.type === 'checkbox' ? x.checked : x.value));
  let snap = vals();
  S.dirty = () => $('#setForm') === form && vals() !== snap; S.saveBtn = '#setSave';
  form.addEventListener('submit', async e => {
    e.preventDefault();
    const b = body(), sent = vals(), btn = $('#setSave'), here = () => $('#setForm') === form;
    if (btn.disabled) return;
    btn.disabled = true;
    if (P.saving) { P.saving(b); refreshSave(); }
    try {
      await withPassword(pw => api('/api/settings', { slow: !!b.detector, method: 'PUT', body: { ...b, confirm: pw } }));
      snap = sent;                     // det som ändrades under tiden är fortfarande osparat
      await loadConfig(); toast(t('Sparat'));
      if (P.saved && here()) P.saved(b);
      if (S.sub === 'login' && here() && !isDirty()) render();      // SSO-valet och varningen följer det som sparades
    } catch (err) {
      toast(err.message, true);
      try { if (P.failed && await P.failed(b)) snap = sent; } catch (e2) { /* */ }
    }
    btn.disabled = false;
    if (here()) { S.saving = ''; if (P.hint) P.hint(); }
    refreshSave();
  });
}
