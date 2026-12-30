/* SynoArgus – guide (visas under fliken Guide). Samma innehåll som docs/guide.md på GitHub. */
'use strict';
window.GUIDE = {
  sv: {
    title: 'Guide',
    intro: 'Så här ställer du in SynoArgus, steg för steg. Installationen av själva containern beskrivs i README på GitHub.',
    sections: [
      ['start', 'Kom igång', `
<p>SynoArgus analyserar en bild när Surveillance Station upptäcker rörelse och larmar bara om AI:n hittar det du valt (person, bil, katt …).</p>
<ol>
  <li><b>Kameror:</b> under <b>Inställningar &gt; Kameror</b> hämtas kamerorna från Surveillance Station. Saknas någon, tryck <i>Hämta från Surveillance Station</i>.</li>
  <li><b>Regel i Surveillance Station:</b> varje kamera behöver en Action Rule som anropar SynoArgus vid rörelse. Tryck <i>Skapa regel</i> under kameran (kräver profilen <b>Administrator</b> för SynoArgus-användaren – du kan slå på den tillfälligt). Eller skapa den för hand, se <a href="#g-regel">Regel för hand</a>.</li>
  <li><b>Vad ska registreras som händelse:</b> välj typer per kamera och tryck <b>Spara</b>.</li>
  <li><b>Notifiering:</b> lägg till minst en under <b>Inställningar &gt; Notifiering</b>, spara och tryck <i>Skicka test</i>.</li>
  <li><b>Testa:</b> gå framför kameran. Under <b>Status &gt; Logg</b> syns varje anrop från Surveillance Station och vad som hände.</li>
</ol>`],
      ['cam', 'Ställa in en kamera', `
<ul>
  <li><b>Aktiv i läge</b> – i vilka lägen kameran är aktiv (inga valda = alla). Se <a href="#g-modes">Lägen</a>.</li>
  <li><b>Vad ska registreras som händelse?</b> – vilka typer som ger en händelse och en notis. Fler typer finns under <i>Lägg till annan typ…</i></li>
  <li><b>Ytterligare inställningar</b> – fälten nedan ligger under en knapp som är stängd från början.</li>
  <li><b>Säkerhet minst (%)</b> – hur säker AI:n måste vara. Börja runt 50–60. Tomt fält = standardvärdet under Inställningar &gt; AI-modell.</li>
  <li><b>Minsta bredd/höjd</b> – ignorera små träffar långt bort (i pixlar i bilden).</li>
  <li><b>Tyst efter larm</b> – inga nya larm under X sekunder efter ett larm.</li>
  <li><b>Minsta tid mellan analyser</b> – begränsar belastningen om Surveillance Station reagerar hela tiden.</li>
  <li><b>Antal bilder vid rörelse</b> – syns inget på första bilden tas en till (upp till antalet). Under Status &gt; Logg står t.ex. <i>Inget av intresse (2 bilder, AI 230 ms, totalt 1650 ms)</i>: AI-tiden är per bild, totalt räknas också bildhämtningen och pausen mellan bilderna. Ett larm avbryter direkt och går därför fortare.</li>
  <li><b>Analysområde</b> – välj <i>Rita analysområde</i> och dra en ruta. AI:n tittar då bara där, men i full upplösning. Annars krymps hela bilden till modellens storlek (t.ex. 640 px) och en person långt bort blir bara några pixlar. Ta med hela området där någon kan dyka upp. Fungerar bäst med <i>Bildkvalitet Hög</i> under Inställningar &gt; Anslutning, som är huvudströmmen.</li>
  <li><b>Uteslutningszoner</b> – tryck <i>Hämta bild</i> och dra rutor, t.ex. över grannens uppfart. <i>Helt inom</i> ignorerar föremål som ligger helt i zonen, <i>Berör</i> allt som rör vid den.</li>
</ul>
<h4>Testa och livebild</h4>
<p><i>Ta bild och analysera</i> visar exakt vad AI:n ser och varför varje träff skulle eller inte skulle larma – utan att skicka något. Osparade inställningar används, så du kan prova dig fram. <i>Live</i> visar en löpande bild, med <i>Visa AI</i> ritas rutorna ut.</p>
<h4 id="g-md">Rörelsedetektering i Surveillance Station</h4>
<p>SynoArgus läser <b>känslighet</b> och <b>tröskel</b> från Surveillance Station och kan ändra dem i steg om 5. Tryck <i>Starta mätning</i> och gå framför kameran – mätaren blinkar varje gång Surveillance Station reagerar.</p>
<ul>
  <li><b>Känslighet</b> (1–99): hur mycket en pixel måste ändras. Högre = små ändringar räknas.</li>
  <li><b>Tröskel</b> (1–99): hur stor del av området som måste ändras. Lägre = mindre ytor räcker.</li>
  <li>Kräver profilen <b>All-Object Manager</b> (eller Administrator) och att kameran har detekteringskälla <i>By Surveillance Station</i>.</li>
</ul>
<h4 id="g-regel">Regel för hand</h4>
<ol>
  <li>Kopiera adressen under kameran &gt; <b>Koppling</b>.</li>
  <li>Surveillance Station &gt; <b>Action Rule</b> &gt; <b>Lägg till</b>: regeltyp <i>Triggered</i>, åtgärdstyp <i>Interruptible</i>.</li>
  <li>Händelse: källa <i>Kamera</i>, din kamera, <i>Motion detected</i>.</li>
  <li>Åtgärd: enhet <b>Webhook</b>, adressen du kopierade, metod <b>GET</b>, 1 gång. Tryck <i>Skicka test</i> – en rad dyker upp under Status &gt; Logg.</li>
  <li>I Surveillance Station &gt; Home Mode &gt; Inställningar &gt; Action Rule ska SynoArgus-regeln vara <b>ikryssad</b> (aktiv även i Home Mode). När det ska larma styrs med lägen i SynoArgus.</li>
</ol>`],
      ['noti', 'Notifiering', `
<p>Lägg till så många du vill under <b>Inställningar &gt; Notifiering</b>. Varje notifiering kan begränsas till vissa kameror, typer och lägen. Spara och tryck <i>Skicka test</i>. En gul varning visas om filtret aldrig kan matcha.</p>
<ul>
  <li><b>Pushbullet</b> – Access Token från pushbullet.com &gt; Settings. Enhets-id är inte modellnamnet: pushbullet.com &gt; Devices, klicka på enheten och ta det som står efter <code>#devices/</code>.</li>
  <li><b>Telegram</b> – skapa en bot med <b>@BotFather</b>, skicka ett meddelande till den och hämta <code>chat.id</code> från <code>https://api.telegram.org/bot&lt;token&gt;/getUpdates</code>.</li>
  <li><b>ntfy</b> – installera appen och prenumerera på ett svårgissat ämne. Prioritet 5 bryter igenom Stör ej.</li>
  <li><b>E-post</b> – valfri SMTP-server. Gmail: <code>smtp.gmail.com</code>, port 587, STARTTLS och ett applösenord.</li>
  <li><b>Webhook</b> – valfri adress. GET, eller POST/PUT med JSON (valfritt med bild).</li>
  <li><b>MQTT</b> – publiceras på <code>synoargus/&lt;kamera&gt;/notification</code> som JSON.</li>
</ul>
<h4>Platshållare</h4>
<p>I adresser och texter kan du använda <code>%kamera%</code>, <code>%vad%</code>, <code>%vad_en%</code>, <code>%antal%</code>, <code>%meddelande%</code>, <code>%säkerhet%</code>, <code>%tid%</code>, <code>%datum%</code> och <code>%bild%</code> (engelska namn fungerar också). Klicka på en platshållare under fältet för att lägga in den.</p>
<h4>Exempel: Homey</h4>
<p>Webhook, metod GET, adress <code>https://webhook.homey.app/&lt;homey-id&gt;/synoargus?tag=%kamera%;%vad%</code>. Bocka ur <i>Skicka bild</i>. I Homey: <i>När</i> Logik &gt; <i>En webhook anropas</i>, händelse <code>synoargus</code>. Taggen blir t.ex. <i>OutDoor2-Backyard;Person</i>.</p>
<h4 id="g-request">Skicka bara när den anropas</h4>
<p>Med <b>Skicka: Bara när den anropas (webhook)</b> skickas notifieringen inte när något händer. Ett annat system (hemautomation, skript …) får bestämma, t.ex. "skicka bara om ingen är hemma":</p>
<ol>
  <li>En vanlig notifiering, t.ex. en webhook med <code>%händelse_nr%</code>, talar om händelsen för ditt system.</li>
  <li>Ditt system anropar adressen som visas under notifieringen: <code>/api/notify?token=…&amp;notifier=&lt;namn&gt;&amp;event=&lt;nr&gt;</code>. Då skickas den med händelsens bild och text. Med <code>&amp;text=…</code> ersätts texten. Utan <code>event</code> skickas den senaste händelsen som väntar. Det gäller bara notifieringar som är inställda på att skickas när de anropas, och bara deras kameror och typer.</li>
  <li><b>Skicka ändå efter X min</b> skickar den ändå om ingen har anropat (markeras <i>skickad utan bekräftelse</i>). 0 = aldrig.</li>
</ol>
<p>Under Händelser visar ⏳ notifieringar som väntar på anrop. En notifiering utan filter (alla kameror, typer och lägen) får en gul varning.</p>
<p>Går en notifiering inte att skicka försöker SynoArgus igen efter 15 sekunder, 1 minut och 5 minuter. Texten säger då när det hände, och under Händelser står <i>försöker igen 14:32</i>. Fel som inte går över av sig själva, t.ex. fel nyckel, ger inga nya försök.</p>`],
      ['overview', 'Översikt (experimentell)', `
<p>Fliken <b>Översikt</b> visar alla kameror samtidigt, ungefär som Multi View i Surveillance Station.</p>
<ul>
  <li>Översikt är startsidan när du öppnar SynoArgus.</li>
  <li><b>Layout</b> 1, 1 × 2, 1 × 3, 2 × 2 eller 2 × 3. Valet sparas i webbläsaren. Fler kameror än rutor ger flera sidor (‹ ›).</li>
  <li><b>Tryck på en kamera</b> för helskärm. Om ljudet ska vara på direkt ställer du in under <i>Inställningar &gt; App och språk</i>; <i>Ljud</i> slår av och på. <b>Zooma</b> genom att nypa med två fingrar, med + och − eller genom att dubbeltrycka; dra för att flytta bilden och ⟲ återställer.</li>
  <li><b>Tryck på datum och tid</b> under knapparna för att välja en tidpunkt att spela upp från.</li>
  <li>Inspelningar spelas upp en minut i taget. SynoArgus hämtar varje bit från Surveillance Station till en tillfällig fil på NAS:en, så att den börjar spela direkt och bara hämtas en gång. Varje ruta spelar för sig. Står en video still laddas den om (tre försök).</li>
  <li>Saknas inspelning visas SynoArgus egen bild från händelsen, med texten <i>Bild från händelsen – ingen inspelning</i>.</li>
  <li><b>Tidslinjen</b> längst ned visar inspelningar från Surveillance Station (blå) och SynoArgus larm (orange). Pilen och strecket i mitten är tiden som visas. Dra den för att spela upp från den tiden. Knapparna: <b>pil och klocka</b> föregående händelse (i live: den senaste), <i>−1 min</i>, <i>−10 s</i>, <b>⏸/▶</b>, <i>+10 s</i>, <i>+1 min</i> och <b>klocka och pil</b> nästa händelse. Ryms inte alla knappar på en rad hamnar händelseknapparna på en egen rad. En händelse spelas från 3 s före. Paus i live fryser bilden; ▶ går tillbaka till live. Under knapparna står datum och tid för det som visas, och bredvid <b>LIVE</b>. Hjälptexten finns under <i>Hjälp</i>.</li>
</ul>
<h4>Bra att veta</h4>
<ul>
  <li>Livevideon går via <b>go2rtc</b> som finns i containern och bara lyssnar inuti den. Webbläsaren pratar bara med SynoArgus, och bara inloggade ser video.</li>
  <li>Adressen till strömmen hämtas från Surveillance Station. Visas en kamera inte kan du ange en egen adress under <b>Kameror &gt; Videoström för Översikt</b> (t.ex. kamerans egen RTSP-adress).</li>
  <li>Ljud kräver AAC eller G.711 (PCMA/PCMU) från kameran. Webbläsare startar ofta video utan ljud tills man trycker.</li>
  <li>Går livevideon inte att spela visas en bild varannan sekund i stället.</li>
  <li>Tidslinjen visar allt som Surveillance Station har spelat in, även när SynoArgus inte har larmat. Saknar NAS:en start- och sluttid i svaret läses tiden ur filnamnet.</li>
  <li>Inspelningar kräver att SynoArgus-kontot får se inspelningar i Surveillance Station (fel 105 = saknar behörighet).</li>
  <li>Varje kamera i live är en ström från NAS:en. Fyra kameror samtidigt belastar en DS918+ något – stäng fliken när du inte tittar.</li>
  <li>Står uppspelningen still laddas den om automatiskt. Går det inte efter tre försök visas <i>Uppspelningen fastnade</i> – tryck ▶ för att försöka igen.</li>
  <li><i>Visa rådata för felsökning</i> (slås på under <i>Inställningar &gt; App och språk</i>) visar vad Surveillance Station svarar, utan lösenord och strömnycklar, och de senaste uppspelningarna. <i>Testa hämtning från Surveillance Station</i> provar olika sätt att hämta en bit av en inspelning och visar hur många sekunder video varje sätt gav.</li>
</ul>`],
      ['modes', 'Lägen och Home Mode', `
<p>SynoArgus har ett aktuellt <b>läge</b> – från början <i>Hemma</i>, <i>Natt</i> och <i>Borta</i>. Byt namn och lägg till egna under <b>Inställningar &gt; Lägen</b>.</p>
<ul>
  <li><b>Per kamera</b> (<i>Aktiv i läge</i>) – i vilka lägen kameran är aktiv. Inga valda = alla.</li>
  <li><b>Per notifiering</b> (<i>Bara i läge</i>) – i vilka lägen den skickas. Inga valda = alla.</li>
  <li>Läget syns i headern. Klicka på det för att byta under Status.</li>
</ul>
<h4>Vem byter läge?</h4>
<p>Det som ändrar läget senast gäller:</p>
<ul>
  <li><b>Manuellt</b> – i headern eller under Status.</li>
  <li><b>Webhook</b> – <code>/api/mode?token=…&amp;mode=natt</code>, t.ex. från Homey. Adressen byggs under Lägen.</li>
  <li><b>Följ Home Mode</b> – t.ex. Home Mode på → Hemma, av → Borta (kontrolleras var 20:e sekund).</li>
  <li><b>Schema</b> – vid en viss tid vissa dagar.</li>
</ul>
<h4>Schema med återgång</h4>
<p>I schemat kan du välja ett läge, <b>↩ Följ Home Mode</b> eller <b>↩ Föregående läge</b>.</p>
<ul>
  <li>Från ett schemabyte tills schemat återgår <b>väntar Home Mode-ändringar</b>.</li>
  <li><b>↩ Följ Home Mode</b> går till det läge Home Mode anger just då (är Home Mode okänt: läget före schemat).</li>
  <li><b>↩ Föregående läge</b> går tillbaka till läget före schemat.</li>
  <li>Byter du läge <b>för hand eller via webhook</b> gäller det direkt och väntan upphör.</li>
</ul>
<p><b>Exempel:</b> Följ Home Mode (på → Hemma, av → Borta) och schemat <i>Natt</i> 01:00 och <i>↩ Följ Home Mode</i> 06:00, alla dagar. Går du hemifrån 03:00 är det fortfarande Natt till 06:00, sedan Borta. Kommer du hem 05:00 blir det Hemma 06:00.</p>
<p><b>Exempel på filter:</b> utekameror larmar i alla lägen, hallen bara i Natt och Borta. Telegram skickas bara i Natt och Borta, Homey-webhooken får allt (t.ex. för att tända lampor).</p>`],
      ['calib', 'Kalibrering (experimentell)', `
<p>Kalibreringen mäter under 12–72 timmar hur kameran beter sig och föreslår känslighet och tröskel för Surveillance Station. Den finns längst ned under varje kamera.</p>
<ul>
  <li>Var 30:e sekund tas två bilder med en sekunds mellanrum. SynoArgus mäter själv hur mycket som ändras i detekteringsområdet och AI:n avgör om ett mål syns och rör sig.</li>
  <li>Varje reaktion från Surveillance Station loggas med AI-resultat.</li>
  <li><b>Jag går förbi nu</b> tar <b>3 bilder per sekund i 90 sekunder</b> – gå genom bilden under tiden. Rörelsen mäts mellan bilder 1 sekund isär och AI:n analyserar så många bilder den hinner.</li>
  <li>Under de 90 sekunderna <b>går kalibreringen före larm</b>: larm från alla kameror ställs i kö och kan komma upp till 90 sekunder sent. Headern visar <i>Kalibrerar – larm fördröjs</i>.</li>
  <li><b>En kamera i taget.</b> Kalibrera kamerorna efter varandra – färdiga rapporter finns kvar.</li>
  <li>Inga bilder sparas, bara statistik.</li>
</ul>
<h4>Så gör du</h4>
<ol>
  <li>Starta (24 h är lagom) under ett vanligt dygn.</li>
  <li>Gå förbi kameran 2–3 gånger med <i>Jag går förbi nu</i>, gärna både dag och kväll. Ett tomt hus ger bara brus.</li>
  <li>När rapporten är klar: läs förslaget och tryck <i>Använd förslaget</i>. <i>Ångra</i> återställer de gamla värdena.</li>
  <li>Kontrollera med rörelsemätaren och kör gärna en ny kalibrering.</li>
</ol>
<p class="muted">Förslaget ändrar högst ±10 i steg om 5, missar aldrig fler mål än i dag och används aldrig automatiskt. Det är en uppskattning – Synology beskriver inte sin algoritm.</p>`],
      ['watch', 'Bevakning (experimentell)', `
<p>Bevakningen håller koll på en <b>zon</b> i bilden – t.ex. en gunga, en uteplats eller en grind – och säger till när något avviker. Den bygger på <b>rörelse</b>, inte på AI, och fungerar därför även i mörker och när den som bevakas är liten i bilden. Den finns under <b>Inställningar &gt; Bevakning</b>.</p>
<ol>
  <li>Välj kamera, tryck <i>Hämta bild</i> och dra en ruta runt det som ska bevakas. Ta med lite marginal.</li>
  <li>Välj vilka händelser som ska ge en notis och tryck <b>Spara</b>.</li>
  <li>Slå på <i>Testläge</i> första gången: händelserna loggas på sidan utan att något skickas.</li>
  <li>Starta för hand eller med webhooken längst ned (t.ex. från Homey när någon går ut). Lägg till <code>&amp;occupied=1</code> om zonen redan är upptagen vid start.</li>
</ol>
<h4>Händelser</h4>
<ul>
  <li><b>Ankomst till zonen</b> – någon rör sig fram till zonen och stannar där.</li>
  <li><b>Aktivitet upphör</b> – zonen har varit stilla i X sekunder utan att någon lämnat den (någon sitter still).</li>
  <li><b>Aktivitet återupptas</b> – rörelse i zonen igen.</li>
  <li><b>Lämnar zonen, mot kameran</b> – någon går från zonen och kommer närmare.</li>
  <li><b>Lämnar zonen, åt annat håll</b> – någon går från zonen åt något annat håll.</li>
  <li><b>Någon kommer in i bild</b> – rörelse som inte började vid zonen. <i>Bara när zonen är upptagen</i> gör att den som själv går till zonen inte larmar. <i>Ignorera fordon</i> frågar AI:n vad som rör sig.</li>
  <li><b>Dröjer kvar</b> – den som kom in i bild stannar vid zonen, stannar någon annanstans eller är kvar länge.</li>
  <li><b>Bevakningen har pågått länge</b> – en påminnelse.</li>
  <li><b>Ingen i zonen längre</b> – bara med <i>Kontrollera närvaro med AI</i>: AI:n har inte sett någon i zonen på X sekunder.</li>
</ul>
<h4>Närvaro med AI</h4>
<p>Rörelse syns inte när någon sitter helt stilla. Med <b>Kontrollera närvaro med AI</b> tittar AI:n i zonen varannan sekund: så länge den ser en person räknas zonen som upptagen, även utan rörelse, och den som går iväg upptäcks säkrare. Det kostar mer processor, så välj en liten modell.</p>
<h4>Visa vad bevakningen ser</h4>
<p>Under status visas bilder per sekund, hur stor del av zonen som rör sig och hur många bilder som var <b>dubbletter</b> (samma bild som förra gången). Många dubbletter betyder att Surveillance Station inte hinner ta nya bilder – sänk bilder per sekund. <i>Visa vad bevakningen ser</i> ritar ut rörelsen och zonen i bilden. Är zonen större än halva bilden visas en varning: en stor zon gör att mer räknas som ljusändring.</p>
<p>Varje händelse har egen tidsgräns, egen text, tystnadstid och val av notifieringar (inga valda = alla som gäller kameran). Gör t.ex. en egen ntfy-notifiering med prioritet 5 och välj den för de händelser som ska väcka dig. <i>Stoppa bevakningen när detta händer</i> avslutar bevakningen automatiskt, t.ex. vid <i>Lämnar zonen, mot kameran</i>.</p>
<p>I notifieringar finns <code>%händelse%</code> (texten) och <code>%händelse_id%</code> (t.ex. <code>leave_toward</code>). <code>%vad%</code> innehåller också texten.</p>
<h4>Exempel: barn på gungan</h4>
<p>Zon runt gungställningen. Homey startar bevakningen när barnet går ut. <i>Aktivitet upphör</i> efter 60 s, <i>Någon kommer in i bild</i> efter 3 s (bara när zonen är upptagen, ignorera fordon), <i>Dröjer kvar</i> efter 12 s och <i>Lämnar zonen, åt annat håll</i> till den skarpa notifieringen. <i>Lämnar zonen, mot kameran</i> stoppar bevakningen.</p>
<h4>Bra att veta</h4>
<ul>
  <li>Den som står eller sitter helt stilla syns inte som rörelse. Det är ankomsten och tiden som upptäcks.</li>
  <li>Skuggor i låg sol, regn, snö och strålkastare kan ge falska <i>Någon kommer in i bild</i>. Lägg uteslutningszoner (under Kameror) över träd och vägar.</li>
  <li>En bevakning åt gången, och inte samtidigt som en kalibrering. Vanliga larm fungerar som vanligt. Efter en omstart av containern fortsätter bevakningen av sig själv, om inte tiden har gått ut. Kommer inga bilder på en minut får du veta det, och en gång till när de är tillbaka.</li>
  <li>Sidan visar bilder per sekund och tid per bild, så att du ser belastningen. Det är ett hjälpmedel, inte en garanti.</li>
</ul>`],
      ['other', 'Övrigt', `
<ul>
  <li><b>Adresser för styrning</b> (under Inloggning och säkerhet) – slå på eller av analysen per kamera, t.ex. från Homey: <code>/api/control?token=…&amp;camera=all&amp;action=off</code>. Surveillance Station påverkas inte.</li>
  <li><b>AI-modell</b> – börja med en s-modell. Under 1 s per bild (se <i>Ta bild och analysera</i>) är bra. Egna modeller (t.ex. YOLO26) läggs till med konverteraren, se guiden på GitHub. Efter byte av modell kan det ta upp till en minut att spara första gången (modellen förbereds för grafikkretsen) – det står under modellvalet.</li>
  <li><b>Utvärdera modeller</b> – välj en kamera och tryck på <b>Utvärdera</b>. Inställningen under Beräkning används som den står, även osparad. <b>Avbryt</b> stoppar efter modellen som körs just då. Varje kamera har sin senaste utvärdering sparad – byt kamera i listan för att se den; <b>Radera</b> tar bort den. SynoArgus tar <b>en</b> bild och låter varje installerad modell analysera den med kamerans inställningar. Varje modell visas med bilden och AI-rutorna, tid per bild, laddtid, processor eller grafikkrets, vad den hittade och om den skulle ha larmat. <i>Jämför processor och grafikkrets</i> kör varje modell på båda. <i>Använd den här modellen</i> väljer den – tryck sedan Spara. Korten sorteras efter modellens namn. <b>★ rekommenderas</b> sitter på den med bäst avvägning: bland modellerna som hittade det kameran letar efter, och som inte är mer än dubbelt så långsamma som den snabbaste (minst 500 ms tillåts), den med högst säkerhet. Hittade ingen modell något visas inget märke – utvärdera när någon syns i bilden, och gärna under olika ljusförhållanden. <b>Larm och bevakning pausas</b> medan det pågår (det syns i sidhuvudet) och startar igen automatiskt; larm under tiden sparas som <i>Hoppades över</i> under Händelser (Visa även utan larm). Efteråt går det snabbt att byta till en utvärderad modell.</li>
  <li><b>⚠ vid Processor</b> – grafikkretsen klarar inte modellen (t.ex. YOLO26 på äldre Intel-grafik), så den körs på processorn. SynoArgus kommer ihåg det och försöker inte med grafikkretsen igen för den modellen, så laddningen går snabbt. En ny version av OpenVINO eller en ny modellfil ger ett nytt försök.</li>
  <li><b>Inloggning och säkerhet</b> – vilka DSM-konton som får logga in, och Synology SSO. <i>Logga ut överallt</i> loggar ut alla webbläsare och telefoner. <i>Byt nyckel</i> ger en ny nyckel till alla webhook-adresser: reglerna i Surveillance Station uppdateras om kontot får göra det, adresser i andra system byter du själv. Den som har varit inloggad har kunnat se nyckeln: byt den om någon obehörig har varit inne. Ett konto som stängs av i DSM är inloggat här tills du tar bort det ur listan eller loggar ut överallt.</li>
  <li><b>Ändrad adress</b> – byter du adress till NAS:en, en notifiering eller SSO måste du skriva in lösenordet igen. Då kan ett sparat lösenord aldrig skickas till en annan server av misstag.</li>
  <li><b>App och språk</b> – språk, tidszon, ljud på direkt i helskärm, och om länken till rådata för felsökning ska visas.</li>
  <li><b>Lagring</b> – händelser sparas i X dagar <b>eller</b> tills de tar Y MB, det som kommer först (standard 14 dagar och 2000 MB). De äldsta tas bort först. Hur mycket som används visas under Lagring och Status.</li>
  <li><b>Säkerhetskopia</b> – exportera och importera alla inställningar. Före en import visas vad som läggs till, ändras och tas bort. Med lösenord blir filen känslig – förvara den säkert. Lösenorden ligger i klartext i <code>data/config.json</code> på NAS:en (läsbar bara för root).</li>
  <li><b>Uppdatering</b> – en prick på Status betyder ny version. Container Manager &gt; Projekt &gt; synoargus &gt; Åtgärd &gt; <b>Stoppa</b>, sedan <b>Bygg</b>. Städa under Image &gt; Remove Unused Images.</li>
</ul>
<h4 id="g-pwa">Installera som app (kräver https)</h4>
<p>Under <b>Inställningar &gt; App och språk</b> kan SynoArgus läggas på hemskärmen eller skrivbordet. Webbläsare tillåter det bara över en säker anslutning. Så här ordnar du https i DSM:</p>
<ol>
  <li><b>Certifikat:</b> Kontrollpanelen &gt; Extern åtkomst &gt; DDNS – skapa ett namn (t.ex. <code>dittnamn.synology.me</code>) och låt DSM hämta ett certifikat från Let's Encrypt.</li>
  <li><b>Omvänd proxy:</b> Kontrollpanelen &gt; Inloggningsportal &gt; Avancerat &gt; Omvänd proxy &gt; Skapa. Källa: HTTPS, ditt värdnamn, en port (t.ex. 8687). Mål: HTTP, <code>localhost</code>, port 8686.</li>
  <li><b>Koppla certifikatet:</b> Kontrollpanelen &gt; Säkerhet &gt; Certifikat &gt; Inställningar – välj certifikatet för den nya tjänsten.</li>
  <li>Öppna <code>https://dittnamn.synology.me:8687</code>, logga in och tryck <i>Installera som app</i>. På iPhone/iPad: Dela &gt; Lägg till på hemskärmen.</li>
</ol>
<p class="muted">Öppna <b>ingen port</b> mot internet. Använd adressen hemma eller via VPN (se nedan). Routern måste klara att nå namnet inifrån (NAT loopback eller lokal DNS). Regeln i Surveillance Station kan fortsätta använda den vanliga http-adressen.</p>
<h4 id="g-vpn">Utanför hemmet: använd VPN</h4>
<p>SynoArgus ger tillgång till dina kameror. <b>Gör den inte nåbar från internet</b> (ingen portöppning, ingen omvänd proxy utåt). Vill du komma åt den hemifrån, anslut med VPN till hemnätet – t.ex. VPN Server i DSM, WireGuard i routern eller Tailscale – och öppna den vanliga adressen. Notifieringar fungerar ändå, eftersom de skickas ut från NAS:en.</p>`],
      ['faq', 'Vanliga problem', `
<ul>
  <li><b>Inget händer vid rörelse</b> – syns anropet under Status &gt; Logg? Om inte: är regeln aktiv (även i Home Mode)? Fungerar <i>Skicka test</i> i regeln? Står det <i>ignoreras (läge …)</i> larmar kameran inte i det aktuella läget.</li>
  <li><b>Noll reaktioner i rörelsemätaren</b> – regeln saknas, är avstängd eller inte aktiv i Home Mode.</li>
  <li><b>AI:n hittar inget / för mycket</b> – använd <i>Ta bild och analysera</i>, sänk säkerheten eller minsta storlek, prova en större modell eller se över zonerna.</li>
  <li><b>Fel 105</b> – SynoArgus-användaren saknar behörighet: Action Rules kräver <b>Administrator</b>, rörelsedetektering <b>All-Object Manager</b>.</li>
  <li><b>"För många försök, IP-adressen är spärrad" (DSM-kod 407)</b> – DSM har spärrat SynoArgus efter misslyckade inloggningar, oftast för att lösenordet till SynoArgus-kontot har bytts. Ta bort adressen under DSM <i>Kontrollpanelen &gt; Säkerhet &gt; Skydd &gt; Automatisk blockering &gt; Tillåt/blockera lista</i> och skriv in det nya lösenordet under Inställningar &gt; Anslutning. SynoArgus slutar själv försöka efter ett inloggningsfel (<b>⚠ Fel</b> i sidhuvudet leder till Anslutning) och provar igen när du sparar, med <i>Försök igen</i> eller efter en kvart.</li>
  <li><b>SynoArgus är låst</b> – inställningsfilen <code>data/config.json</code> och reservkopian är skadade. Inget skrivs över och larm står stilla. Lägg tillbaka en fungerande <code>config.json</code> (t.ex. från Hyper Backup) och starta om containern. Utan kopia: flytta undan <code>config.json</code> och <code>config.json.bak</code> och starta om, då börjar installationen från början. En skadad fil som kunde ersättas av reservkopian ligger kvar som <code>config.json.damaged</code>.</li>
  <li><b>SSO: kontot har inte behörighet</b> – SynoArgus använder bara <code>username</code> eller <code>sub</code> från SSO-servern, inte namn eller e-post som användaren själv kan ändra. Namnet som nekades står i loggen; lägg till just det under Inloggning och säkerhet.</li>
  <li><b>NAS:en visar ett annat certifikat</b> – lösenordet skickas inte förrän du har godkänt bytet, och larmen står stilla så länge. Har du bytt certifikat i DSM eller installerat om NAS:en: öppna <b>Inställningar &gt; Anslutning</b>, jämför fingeravtrycket och tryck <i>Godkänn det nya certifikatet</i>. Har du inte ändrat något: ta reda på varför först. Kommer du inte in: gör som under Utelåst, då sparas certifikatet på nytt.</li>
  <li><b>Utelåst</b> – ta bort <code>#</code> framför <code>SYNOARGUS_UNLOCK=1</code> i docker-compose.yml och bygg projektet. Alla DSM-konton kan logga in så länge raden finns. Lägg till ditt konto, sätt tillbaka <code>#</code> och bygg igen.</li>
  <li><b>Kopiera fungerar inte</b> – över HTTP markeras texten i stället, tryck Ctrl+C.</li>
  <li><b>Larm kommer sent</b> – under <i>Jag går förbi nu</i> går kalibreringen före larm i 90 sekunder.</li>
  <li><b>Bevakningen ger för många händelser</b> – kör i testläge, höj tiderna, slå på <i>Bara när zonen är upptagen</i> och lägg uteslutningszoner över träd och vägar.</li>
  <li><b>Bevakningen visar bara "stilla"</b> – titta på diagnosraden: många dubbletter = sänk bilder per sekund; liten andel i zonen = gör zonen mindre eller se <i>Visa vad bevakningen ser</i>. Prova <i>Kontrollera närvaro med AI</i>.</li>
  <li><b>Containern vill inte stoppa</b> – före 0.8 kunde en öppen Översikt hålla kvar den. Lägg till <code>init: true</code> och <code>stop_grace_period: 15s</code> i docker-compose.yml. Hänger den ändå: <code>sudo docker rm -f synoargus</code> via SSH och sedan <i>Build</i> på projektet.</li>
  <li><b>Inget händer när jag trycker</b> – efter en uppdatering kan webbläsaren ha gamla filer kvar. Ladda om sidan (från 0.7 sker det av sig själv).</li>
  <li><b>Översikt visar bara bilder</b> – livevideon kunde inte startas. Slå på rådata under Inställningar &gt; App och språk, se <i>Visa rådata för felsökning</i>, och prova en egen adress under kameran &gt; Koppling &gt; Videoström.</li>
  <li><b>Logg</b> – Container Manager &gt; Container &gt; synoargus &gt; Logg. Från 0.6 står inga lösenord eller nycklar i loggen; rensa gärna äldre loggar.</li>
</ul>`],
    ],
  },
  en: {
    title: 'Guide',
    intro: 'How to set up SynoArgus, step by step. Installing the container itself is described in the README on GitHub.',
    sections: [
      ['start', 'Getting started', `
<p>SynoArgus analyses a snapshot when Surveillance Station detects motion and only alarms if the AI finds what you chose (person, car, cat …).</p>
<ol>
  <li><b>Cameras:</b> under <b>Settings &gt; Cameras</b> the cameras are fetched from Surveillance Station. If one is missing, press <i>Fetch from Surveillance Station</i>.</li>
  <li><b>Rule in Surveillance Station:</b> every camera needs an Action Rule that calls SynoArgus on motion. Press <i>Create rule</i> under the camera (requires the <b>Administrator</b> profile for the SynoArgus user – you can enable it temporarily). Or create it manually, see <a href="#g-regel">Manual rule</a>.</li>
  <li><b>What should be registered as an event:</b> choose types per camera and press <b>Save</b>.</li>
  <li><b>Notifications:</b> add at least one under <b>Settings &gt; Notifications</b>, save and press <i>Send test</i>.</li>
  <li><b>Test:</b> walk in front of the camera. <b>Status &gt; Log</b> shows every call from Surveillance Station and what happened.</li>
</ol>`],
      ['cam', 'Setting up a camera', `
<ul>
  <li><b>Active in mode</b> – in which modes the camera is active (none selected = all). See <a href="#g-modes">Modes</a>.</li>
  <li><b>What should be registered as an event?</b> – which types give an event and a notification. More types under <i>Add another type…</i></li>
  <li><b>More settings</b> – the fields below are under a button that starts closed.</li>
  <li><b>Minimum confidence (%)</b> – how sure the AI must be. Start around 50–60. Empty field = the default under Settings &gt; AI model.</li>
  <li><b>Minimum width/height</b> – ignore small detections far away (pixels in the image).</li>
  <li><b>Quiet after alarm</b> – no new alarms for X seconds after an alarm.</li>
  <li><b>Minimum time between analyses</b> – limits load if Surveillance Station reacts all the time.</li>
  <li><b>Snapshots per motion event</b> – if the first image shows nothing, another one is taken (up to the number). Status &gt; Log shows e.g. <i>Nothing of interest (2 images, AI 230 ms, total 1650 ms)</i>: the AI time is per image, the total also counts fetching the images and the pause between them. An alarm stops at once and is therefore quicker.</li>
  <li><b>Analysis area</b> – choose <i>Draw analysis area</i> and drag a box. The AI then only looks there, but at full resolution. Otherwise the whole image is shrunk to the model size (e.g. 640 px) and a person far away is only a few pixels. Include the whole area where someone may appear. Works best with <i>Image quality High</i> under Settings &gt; Connection, which is the main stream.</li>
  <li><b>Exclusion zones</b> – press <i>Get image</i> and drag boxes, e.g. over the neighbour's driveway. <i>Fully inside</i> ignores objects entirely inside the zone, <i>Touches</i> anything touching it.</li>
</ul>
<h4>Test and live view</h4>
<p><i>Take snapshot and analyse</i> shows exactly what the AI sees and why each detection would or would not alarm – without sending anything. Unsaved settings are used, so you can experiment. <i>Live</i> shows a continuously refreshed image; with <i>Show AI</i> the boxes are drawn.</p>
<h4 id="g-md">Motion detection in Surveillance Station</h4>
<p>SynoArgus reads <b>sensitivity</b> and <b>threshold</b> from Surveillance Station and can change them in steps of 5. Press <i>Start measuring</i> and walk in front of the camera – the meter flashes each time Surveillance Station reacts.</p>
<ul>
  <li><b>Sensitivity</b> (1–99): how much a pixel must change. Higher = small changes count.</li>
  <li><b>Threshold</b> (1–99): how large a share of the area must change. Lower = smaller areas are enough.</li>
  <li>Requires the <b>All-Object Manager</b> (or Administrator) profile and detection source <i>By Surveillance Station</i>.</li>
</ul>
<h4 id="g-regel">Manual rule</h4>
<ol>
  <li>Copy the address under the camera &gt; <b>Link</b>.</li>
  <li>Surveillance Station &gt; <b>Action Rule</b> &gt; <b>Add</b>: rule type <i>Triggered</i>, action type <i>Interruptible</i>.</li>
  <li>Event: source <i>Camera</i>, your camera, <i>Motion detected</i>.</li>
  <li>Action: device <b>Webhook</b>, the copied address, method <b>GET</b>, 1 time. Press <i>Send test</i> – a line appears under Status &gt; Log.</li>
  <li>In Surveillance Station &gt; Home Mode &gt; Settings &gt; Action Rule the SynoArgus rule should be <b>checked</b> (active in Home Mode too). When to alarm is decided by modes in SynoArgus.</li>
</ol>`],
      ['noti', 'Notifications', `
<p>Add as many as you like under <b>Settings &gt; Notifications</b>. Each one can be limited to certain cameras, types and modes. Save and press <i>Send test</i>. A yellow warning appears if the filter can never match.</p>
<ul>
  <li><b>Pushbullet</b> – Access Token from pushbullet.com &gt; Settings. The device id is not the model name: pushbullet.com &gt; Devices, click the device and take what follows <code>#devices/</code>.</li>
  <li><b>Telegram</b> – create a bot with <b>@BotFather</b>, send it a message and get <code>chat.id</code> from <code>https://api.telegram.org/bot&lt;token&gt;/getUpdates</code>.</li>
  <li><b>ntfy</b> – install the app and subscribe to a hard-to-guess topic. Priority 5 breaks through Do Not Disturb.</li>
  <li><b>Email</b> – any SMTP server. Gmail: <code>smtp.gmail.com</code>, port 587, STARTTLS and an app password.</li>
  <li><b>Webhook</b> – any URL. GET, or POST/PUT with JSON (optionally with the image).</li>
  <li><b>MQTT</b> – published to <code>synoargus/&lt;camera&gt;/notification</code> as JSON.</li>
</ul>
<h4>Placeholders</h4>
<p>In URLs and texts you can use <code>%camera%</code>, <code>%what%</code>, <code>%what_en%</code>, <code>%count%</code>, <code>%message%</code>, <code>%confidence%</code>, <code>%time%</code>, <code>%date%</code> and <code>%image%</code> (Swedish names work too). Click a placeholder under the field to insert it.</p>
<h4>Example: Homey</h4>
<p>Webhook, method GET, URL <code>https://webhook.homey.app/&lt;homey-id&gt;/synoargus?tag=%camera%;%what%</code>. Uncheck <i>Send image</i>. In Homey: <i>When</i> Logic &gt; <i>A webhook is called</i>, event <code>synoargus</code>. The tag becomes e.g. <i>OutDoor2-Backyard;Person</i>.</p>
<h4 id="g-request">Send only when called</h4>
<p>With <b>Send: Only when called (webhook)</b> the notification is not sent when something happens. Another system (home automation, a script …) decides, e.g. "only send if nobody is home":</p>
<ol>
  <li>An ordinary notification, e.g. a webhook with <code>%event_no%</code>, tells your system about the event.</li>
  <li>Your system calls the address shown under the notification: <code>/api/notify?token=…&amp;notifier=&lt;name&gt;&amp;event=&lt;no&gt;</code>. It is then sent with the event's image and text. <code>&amp;text=…</code> replaces the text. Without <code>event</code> the latest waiting event is sent. This only applies to notifications set to be sent when called, and only to their cameras and types.</li>
  <li><b>Send anyway after X min</b> sends it anyway if nobody has called (marked <i>sent without confirmation</i>). 0 = never.</li>
</ol>
<p>Under Events, ⏳ marks notifications waiting for a call. A notification without filters (all cameras, types and modes) gets a yellow warning.</p>
<p>If a notification cannot be sent, SynoArgus tries again after 15 seconds, 1 minute and 5 minutes. The text then says when it happened, and Events shows <i>trying again 14:32</i>. Errors that will not pass by themselves, such as a wrong key, are not tried again.</p>`],
      ['overview', 'Overview (experimental)', `
<p>The <b>Overview</b> tab shows all cameras at once, much like Multi View in Surveillance Station.</p>
<ul>
  <li>Overview is the start page when you open SynoArgus.</li>
  <li><b>Layout</b> 1, 1 × 2, 1 × 3, 2 × 2 or 2 × 3. The choice is stored in the browser. More cameras than tiles give several pages (‹ ›).</li>
  <li><b>Tap a camera</b> for full screen. Whether sound is on at once is set under <i>Settings &gt; App and language</i>; <i>Sound</i> toggles it. <b>Zoom</b> by pinching with two fingers, with + and − or by double-tapping; drag to move the picture and ⟲ resets.</li>
  <li><b>Tap the date and time</b> below the buttons to choose a point in time to play from.</li>
  <li>Recordings are played one minute at a time. SynoArgus fetches each part from Surveillance Station into a temporary file on the NAS, so it starts at once and is fetched only once. Each tile plays on its own. A video that stands still is reloaded (three attempts).</li>
  <li>If there is no recording, SynoArgus's own image from the event is shown, with the text <i>Image from the event – no recording</i>.</li>
  <li><b>The timeline</b> at the bottom shows recordings from Surveillance Station (blue) and SynoArgus alarms (orange). The arrow and line in the middle are the time shown. Drag it to play from that time. The buttons: <b>arrow and bell</b> previous event (in live: the latest), <i>−1 min</i>, <i>−10 s</i>, <b>⏸/▶</b>, <i>+10 s</i>, <i>+1 min</i> and <b>bell and arrow</b> next event. If not all buttons fit on one row, the event buttons get a row of their own. An event is played from 3 s before. Pause in live freezes the picture; ▶ returns to live. Below the buttons are the date and time of what is shown, with <b>LIVE</b> next to them. The help text is under <i>Help</i>.</li>
</ul>
<h4>Good to know</h4>
<ul>
  <li>Live video goes through <b>go2rtc</b>, which is included in the container and only listens inside it. The browser only talks to SynoArgus, and only logged-in users see video.</li>
  <li>The stream address is fetched from Surveillance Station. If a camera is not shown you can enter your own address under <b>Cameras &gt; Video stream for Overview</b> (e.g. the camera's own RTSP address).</li>
  <li>Sound requires AAC or G.711 (PCMA/PCMU) from the camera. Browsers often start video muted until you tap.</li>
  <li>If live video cannot be played, an image every other second is shown instead.</li>
  <li>The timeline shows everything Surveillance Station has recorded, also when SynoArgus has not alarmed. If the NAS leaves out start and stop times, the time is read from the file name.</li>
  <li>Recordings require that the SynoArgus account may view recordings in Surveillance Station (error 105 = missing permission).</li>
  <li>Each live camera is a stream from the NAS. Four cameras at once put some load on a DS918+ – close the tab when you are not watching.</li>
  <li>If playback stands still it is reloaded automatically. If it still fails after three attempts, <i>Playback got stuck</i> is shown – press ▶ to try again.</li>
  <li><i>Show raw data for troubleshooting</i> (turned on under <i>Settings &gt; App and language</i>) shows what Surveillance Station answers, without passwords and stream keys, and the latest playbacks. <i>Test fetching from Surveillance Station</i> tries several ways of fetching a part of a recording and shows how many seconds of video each one gave.</li>
</ul>`],
      ['modes', 'Modes and Home Mode', `
<p>SynoArgus has a current <b>mode</b> – initially <i>Home</i>, <i>Night</i> and <i>Away</i>. Rename them and add your own under <b>Settings &gt; Modes</b>.</p>
<ul>
  <li><b>Per camera</b> (<i>Active in mode</i>) – in which modes the camera is active. None selected = all.</li>
  <li><b>Per notification</b> (<i>Only in mode</i>) – in which modes it is sent. None selected = all.</li>
  <li>The mode is shown in the header. Click it to change it under Status.</li>
</ul>
<h4>Who changes the mode?</h4>
<p>Whatever changes the mode last wins:</p>
<ul>
  <li><b>Manually</b> – in the header or under Status.</li>
  <li><b>Webhook</b> – <code>/api/mode?token=…&amp;mode=night</code>, e.g. from Homey. The URL is built under Modes.</li>
  <li><b>Follow Home Mode</b> – e.g. Home Mode on → Home, off → Away (checked every 20 seconds).</li>
  <li><b>Schedule</b> – at a certain time on certain days.</li>
</ul>
<h4>Schedule with return</h4>
<p>In the schedule you can choose a mode, <b>↩ Follow Home Mode</b> or <b>↩ Previous mode</b>.</p>
<ul>
  <li>From a schedule change until the schedule returns, <b>Home Mode changes wait</b>.</li>
  <li><b>↩ Follow Home Mode</b> goes to the mode Home Mode indicates right then (if Home Mode is unknown: the mode before the schedule).</li>
  <li><b>↩ Previous mode</b> goes back to the mode before the schedule.</li>
  <li>If you change the mode <b>by hand or via webhook</b> it applies immediately and the waiting ends.</li>
</ul>
<p><b>Example:</b> Follow Home Mode (on → Home, off → Away) and the schedule <i>Night</i> 01:00 and <i>↩ Follow Home Mode</i> 06:00, every day. If you leave at 03:00 it stays Night until 06:00, then Away. If you come home at 05:00 it becomes Home at 06:00.</p>
<p><b>Filter example:</b> outdoor cameras alarm in all modes, the hall only in Night and Away. Telegram is sent only in Night and Away, the Homey webhook gets everything (e.g. to turn on lights).</p>`],
      ['calib', 'Calibration (experimental)', `
<p>The calibration measures over 12–72 hours how the camera behaves and proposes sensitivity and threshold for Surveillance Station. It is at the bottom of each camera.</p>
<ul>
  <li>Every 30 seconds two images are taken one second apart. SynoArgus measures how much changes in the detection area and the AI decides whether a target is visible and moving.</li>
  <li>Every reaction from Surveillance Station is logged with the AI result.</li>
  <li><b>I am walking past now</b> takes <b>3 images per second for 90 seconds</b> – walk through the picture meanwhile. Motion is measured between images 1 second apart and the AI analyses as many images as it can keep up with.</li>
  <li>During those 90 seconds <b>the calibration goes before alarms</b>: alarms from all cameras are queued and can arrive up to 90 seconds late. The header shows <i>Calibrating – alarms delayed</i>.</li>
  <li><b>One camera at a time.</b> Calibrate the cameras one after another – finished reports are kept.</li>
  <li>No images are stored, only statistics.</li>
</ul>
<h4>How to</h4>
<ol>
  <li>Start it (24 h is about right) during a normal day.</li>
  <li>Walk past the camera 2–3 times with <i>I am walking past now</i>, ideally both day and evening. An empty house only gives noise.</li>
  <li>When the report is ready: read the proposal and press <i>Apply the proposal</i>. <i>Undo</i> restores the old values.</li>
  <li>Check with the motion meter and feel free to run another calibration.</li>
</ol>
<p class="muted">The proposal changes at most ±10 in steps of 5, never misses more targets than today and is never applied automatically. It is an estimate – Synology does not document its algorithm.</p>`],
      ['watch', 'Watch (experimental)', `
<p>The watch keeps an eye on a <b>zone</b> in the picture – e.g. a swing, a patio or a gate – and tells you when something deviates. It is based on <b>motion</b>, not AI, so it also works in the dark and when whoever is watched is small in the picture. It is under <b>Settings &gt; Watch</b>.</p>
<ol>
  <li>Choose a camera, press <i>Get image</i> and drag a box around what should be watched. Leave a little margin.</li>
  <li>Choose which events should give a notification and press <b>Save</b>.</li>
  <li>Turn on <i>Test mode</i> the first time: the events are logged on the page and nothing is sent.</li>
  <li>Start it by hand or with the webhook at the bottom (e.g. from Homey when someone goes out). Add <code>&amp;occupied=1</code> if the zone is already occupied at start.</li>
</ol>
<h4>Events</h4>
<ul>
  <li><b>Arrival at the zone</b> – someone moves up to the zone and stops there.</li>
  <li><b>Activity stops</b> – the zone has been quiet for X seconds although nobody has left it (someone sits still).</li>
  <li><b>Activity resumes</b> – motion in the zone again.</li>
  <li><b>Leaves the zone, towards the camera</b> – someone walks away from the zone and comes closer.</li>
  <li><b>Leaves the zone, in another direction</b> – someone walks away from the zone in some other direction.</li>
  <li><b>Someone enters the picture</b> – motion that did not start at the zone. <i>Only when the zone is occupied</i> keeps whoever walks to the zone from alarming. <i>Ignore vehicles</i> asks the AI what is moving.</li>
  <li><b>Lingers</b> – whoever entered the picture stops at the zone, stops somewhere else or stays for a long time.</li>
  <li><b>The watch has been running for a long time</b> – a reminder.</li>
  <li><b>Nobody in the zone any more</b> – only with <i>Check presence with AI</i>: the AI has not seen anyone in the zone for X seconds.</li>
</ul>
<h4>Check presence with AI</h4>
<p>Motion is not visible when someone sits completely still. With <b>Check presence with AI</b> the AI looks in the zone every other second: as long as it sees a person the zone counts as occupied, even without motion, and someone walking away is detected more reliably. It costs more CPU, so choose a small model.</p>
<h4>Show what the watch sees</h4>
<p>The status shows images per second, how much of the zone is moving and how many images were <b>duplicates</b> (the same image as last time). Many duplicates mean that Surveillance Station cannot produce new images fast enough – lower the images per second. <i>Show what the watch sees</i> draws the motion and the zone in the image. If the zone is larger than half the image a warning is shown: a large zone makes more motion count as a light change.</p>
<p>Each event has its own time limit, text, quiet time and choice of notifications (none selected = all that apply to the camera). For example, create a separate ntfy notification with priority 5 and select it for the events that should wake you up. <i>Stop the watch when this happens</i> ends the watch automatically, e.g. on <i>Leaves the zone, towards the camera</i>.</p>
<p>Notifications can use <code>%event%</code> (the text) and <code>%event_id%</code> (e.g. <code>leave_toward</code>). <code>%what%</code> also contains the text.</p>
<h4>Example: a child on the swing</h4>
<p>A zone around the swing set. Homey starts the watch when the child goes out. <i>Activity stops</i> after 60 s, <i>Someone enters the picture</i> after 3 s (only when the zone is occupied, ignore vehicles), <i>Lingers</i> after 12 s and <i>Leaves the zone, in another direction</i> to the urgent notification. <i>Leaves the zone, towards the camera</i> stops the watch.</p>
<h4>Good to know</h4>
<ul>
  <li>Someone standing or sitting completely still is not visible as motion. It is the arrival and the time that are detected.</li>
  <li>Shadows in low sun, rain, snow and headlights can give false <i>Someone enters the picture</i>. Put exclusion zones (under Cameras) over trees and roads.</li>
  <li>One watch at a time, and not together with a calibration. Normal alarms work as usual. After a restart of the container the watch continues by itself, unless its time has run out. If no pictures arrive for a minute you are told, and again when they are back.</li>
  <li>The page shows images per second and time per image, so you can see the load. It is an aid, not a guarantee.</li>
</ul>`],
      ['other', 'Other', `
<ul>
  <li><b>Addresses for control</b> (under Login and security) – turn the analysis on or off per camera, e.g. from Homey: <code>/api/control?token=…&amp;camera=all&amp;action=off</code>. Surveillance Station is not affected.</li>
  <li><b>AI model</b> – start with an s model. Under 1 s per image (see <i>Take snapshot and analyse</i>) is good. Own models (e.g. YOLO26) are added with the converter, see the guide on GitHub. After changing the model, saving can take up to a minute the first time (the model is prepared for the GPU) – it says so below the model choice.</li>
  <li><b>Evaluate models</b> – choose a camera and press <b>Evaluate</b>. The setting under Compute is used as it stands, even unsaved. <b>Cancel</b> stops after the model that is running. Each camera keeps its latest evaluation – switch camera in the list to see it; <b>Delete</b> removes it. SynoArgus takes <b>one</b> image and lets every installed model analyse it with the camera's settings. Each model is shown with the image and AI boxes, time per image, load time, CPU or GPU, what it found and whether it would have alarmed. <i>Compare CPU and GPU</i> runs each model on both. <i>Use this model</i> selects it – then press Save. The cards are sorted by model name. <b>★ recommended</b> marks the best balance: among the models that found what the camera looks for, and that are no more than twice as slow as the fastest (at least 500 ms allowed), the most confident one. If no model found anything there is no mark – evaluate when someone is in the picture, and in different lighting conditions. <b>Alarms and watches are paused</b> while it runs (shown in the header) and start again automatically; alarms meanwhile are saved as <i>Skipped</i> under Events (Show also without alarm). Afterwards, switching to an evaluated model is quick.</li>
  <li><b>⚠ next to CPU</b> – the GPU cannot run the model (e.g. YOLO26 on older Intel graphics), so it runs on the CPU. SynoArgus remembers this and does not try the GPU again for that model, so loading is quick. A new OpenVINO version or a new model file gives a new attempt.</li>
  <li><b>Login and security</b> – which DSM accounts may log in, and Synology SSO. <i>Log out everywhere</i> logs out all browsers and phones. <i>Change key</i> gives a new key for all webhook addresses: the rules in Surveillance Station are updated if the account may do that, addresses in other systems you change yourself. Anyone who has been logged in may have seen the key: change it if someone unauthorised has been in. An account that is disabled in DSM stays logged in here until you remove it from the list or log out everywhere.</li>
  <li><b>Changed address</b> – if you change the address of the NAS, a notification or SSO you must enter the password again. That way a saved password can never be sent to another server by mistake.</li>
  <li><b>App and language</b> – language, time zone, sound on at once in full screen, and whether the link to raw data for troubleshooting is shown.</li>
  <li><b>Storage</b> – events are kept for X days <b>or</b> until they take up Y MB, whichever comes first (default 14 days and 2000 MB). The oldest go first. The space used is shown under Storage and Status.</li>
  <li><b>Backup</b> – export and import all settings. Before an import you see what is added, changed and removed. With passwords the file is sensitive – keep it safe. The passwords are stored in plain text in <code>data/config.json</code> on the NAS (readable by root only).</li>
  <li><b>Update</b> – a dot on Status means a new version. Container Manager &gt; Project &gt; synoargus &gt; Action &gt; <b>Stop</b>, then <b>Build</b>. Clean up under Image &gt; Remove Unused Images.</li>
</ul>
<h4 id="g-pwa">Install as an app (requires https)</h4>
<p>Under <b>Settings &gt; App and language</b> SynoArgus can be put on the home screen or desktop. Browsers only allow that over a secure connection. This is how to set up https in DSM:</p>
<ol>
  <li><b>Certificate:</b> Control Panel &gt; External Access &gt; DDNS – create a name (e.g. <code>yourname.synology.me</code>) and let DSM get a certificate from Let's Encrypt.</li>
  <li><b>Reverse proxy:</b> Control Panel &gt; Login Portal &gt; Advanced &gt; Reverse Proxy &gt; Create. Source: HTTPS, your hostname, a port (e.g. 8687). Destination: HTTP, <code>localhost</code>, port 8686.</li>
  <li><b>Assign the certificate:</b> Control Panel &gt; Security &gt; Certificate &gt; Settings – choose the certificate for the new service.</li>
  <li>Open <code>https://yourname.synology.me:8687</code>, log in and press <i>Install as an app</i>. On iPhone/iPad: Share &gt; Add to Home Screen.</li>
</ol>
<p class="muted">Do <b>not open any port</b> to the internet. Use the address at home or over VPN (see below). The router must be able to reach the name from inside (NAT loopback or local DNS). The rule in Surveillance Station can keep using the plain http address.</p>
<h4 id="g-vpn">Away from home: use a VPN</h4>
<p>SynoArgus gives access to your cameras. <b>Do not make it reachable from the internet</b> (no port forwarding, no public reverse proxy). To reach it while away, connect to your home network with a VPN – e.g. VPN Server in DSM, WireGuard in the router or Tailscale – and open the usual address. Notifications work anyway, since they are sent out from the NAS.</p>`],
      ['faq', 'Troubleshooting', `
<ul>
  <li><b>Nothing happens on motion</b> – is the call shown under Status &gt; Log? If not: is the rule enabled (also in Home Mode)? Does <i>Send test</i> in the rule work? If it says <i>ignored (mode …)</i> the camera does not alarm in the current mode.</li>
  <li><b>Zero reactions in the motion meter</b> – the rule is missing, disabled or not active in Home Mode.</li>
  <li><b>The AI finds nothing / too much</b> – use <i>Take snapshot and analyse</i>, lower the confidence or minimum size, try a larger model or check the zones.</li>
  <li><b>Error 105</b> – the SynoArgus user lacks permission: Action Rules need <b>Administrator</b>, motion detection <b>All-Object Manager</b>.</li>
  <li><b>"Too many attempts, the IP address is blocked" (DSM code 407)</b> – DSM has blocked SynoArgus after failed logins, usually because the password of the SynoArgus account was changed. Remove the address under DSM <i>Control Panel &gt; Security &gt; Protection &gt; Auto Block &gt; Allow/Block List</i> and enter the new password under Settings &gt; Connection. SynoArgus stops trying by itself after a login error (<b>⚠ Error</b> in the header leads to Connection) and tries again when you save, with <i>Try again</i> or after 15 minutes.</li>
  <li><b>SynoArgus is locked</b> – the settings file <code>data/config.json</code> and its backup are damaged. Nothing is overwritten and there are no alarms. Put back a working <code>config.json</code> (e.g. from Hyper Backup) and restart the container. Without a copy: move <code>config.json</code> and <code>config.json.bak</code> away and restart, then the setup starts from the beginning. A damaged file that could be replaced by the backup is kept as <code>config.json.damaged</code>.</li>
  <li><b>SSO: the account does not have access</b> – SynoArgus only uses <code>username</code> or <code>sub</code> from the SSO server, not a name or email that users can change themselves. The refused name is in the log; add exactly that under Login and security.</li>
  <li><b>The NAS shows another certificate</b> – the password is not sent until you have approved the change, and there are no alarms meanwhile. If you have changed the certificate in DSM or reinstalled the NAS: open <b>Settings &gt; Connection</b>, compare the fingerprint and press <i>Approve the new certificate</i>. If you have not changed anything, find out why first. If you cannot log in, do as under Locked out: the certificate is then saved again.</li>
  <li><b>Locked out</b> – remove the <code>#</code> in front of <code>SYNOARGUS_UNLOCK=1</code> in docker-compose.yml and build the project. All DSM accounts can log in as long as the line is there. Add your account, put the <code>#</code> back and build again.</li>
  <li><b>Copy does not work</b> – over HTTP the text is selected instead, press Ctrl+C.</li>
  <li><b>Alarms arrive late</b> – during <i>I am walking past now</i> the calibration goes before alarms for 90 seconds.</li>
  <li><b>The watch gives too many events</b> – run it in test mode, raise the times, turn on <i>Only when the zone is occupied</i> and put exclusion zones over trees and roads.</li>
  <li><b>The watch only shows "quiet"</b> – look at the diagnostics line: many duplicates = lower the images per second; a small share in the zone = make the zone smaller or use <i>Show what the watch sees</i>. Try <i>Check presence with AI</i>.</li>
  <li><b>The container will not stop</b> – before 0.8 an open Overview could hold it. Add <code>init: true</code> and <code>stop_grace_period: 15s</code> to docker-compose.yml. If it hangs anyway: <code>sudo docker rm -f synoargus</code> over SSH, then <i>Build</i> the project.</li>
  <li><b>Nothing happens when I press</b> – after an update the browser may keep old files. Reload the page (from 0.7 this happens by itself).</li>
  <li><b>Overview only shows images</b> – live video could not be started. Turn on raw data under Settings &gt; App and language, see <i>Show raw data for troubleshooting</i> and try your own address under the camera &gt; Link &gt; Video stream.</li>
  <li><b>Logs</b> – Container Manager &gt; Container &gt; synoargus &gt; Log. From 0.6 the log contains no passwords or keys; feel free to clear older logs.</li>
</ul>`],
    ],
  },
};
