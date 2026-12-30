# Changelog

## 1.3.1 (build 27) – 2026-12-30
**Appearance**
- **Overview's timeline is easier to read**: the time shown is a dark line with an arrow and no longer almost the same colour as the alarms, the colours are stronger, and a row below explains them.
- The pause button is a proper icon that shows what a tap does.
- **SynoArgus asks in its own box** before something is removed, changed or left unsaved. The buttons say what happens, e.g. *Remove the camera*, instead of *OK*. Back answers no. (The browser still asks itself if the whole page is closed or reloaded with unsaved changes.)
- Rows that fold out (*Help*, *More settings*, *Placeholders*, *Show raw data*, *What is new*) and the links in the guide have larger areas to tap.
- Calibration writes out the hour with the most reactions, which could only be seen with a mouse before.
- The *Test* page says that the camera's settings are used, not "the settings above".

## 1.3.0 (build 26) – 2026-12-30
**Login and security**
- **A new installation asks for a one-time code** that is only shown in the container's log. Existing installations are not affected.
- **The certificate of the NAS is remembered.** If the NAS suddenly shows another one, no password is sent. A notification is sent and the change is approved, with the password, under *Settings > Connection*. A certificate renewed by an ordinary issuer (Let's Encrypt) is accepted by itself. The same applies to the SSO server.
- **Log out ends the login on the server too**, and live video stops at once. An account that is removed from the list is logged out for good, even if it is added again.
- *Log out everywhere* can change the key for webhooks at the same time.
- `SYNOARGUS_UNLOCK` no longer changes the settings: everyone can log in only while the line is there.
- Login attempts are limited separately for the home network, for the outside and for browsers that have been logged in before, so that someone else's attempts do not lock you out.
- A warning when the list of allowed accounts is empty, and when the NAS address is http.
- Import shows changes to SSO, login methods and certificate checks, and where notifications go.
- The password in a camera's video address is hidden on the page.
- `/api/notify` only sends notifications set to *Only when called*, and only for the cameras and types they are set to. The answer no longer contains technical errors.
- Limits for size, time and number of requests. Settings, history and images are readable by root only. Images are not kept in the browser's cache.
- The converter only loads a new file with the checked parts of the model.
- SynoArgus logs out from Surveillance Station when it stops or the settings change.

**Fixes**
- A page that gets no answer says so, instead of showing *Loading…* for ever.
- *Events* says when events cannot be fetched, with a button to try again.
- The back button in full screen on phones without a full screen of their own (iPhone) closes the picture and stays on the page.
- The type names drawn in the pictures follow the language.
- *Watch*: "someone lingers" is tried again if the AI first saw a vehicle. Fetched pictures no longer stay in memory.
- An unexpected answer from the NAS gives an explanation instead of a technical text.

## 1.3.0 (build 25) – 2026-12-30
**Notifications**
- **Three new attempts** when a notification cannot be sent: after 15 seconds, 1 minute and 5 minutes, also after a restart. The text says when it happened, and Events shows *trying again 14:32*. A wrong key or address is not tried again.
- *Send anyway after* works all the way up to 24 hours. With 24 hours the notification used to be dropped instead.
- A slow e-mail or MQTT server no longer holds up other notifications or the AI: they have their own threads, and every notification has a limit of 45 seconds.

**Settings**
- Something you change while a page is being saved is no longer lost: it stays marked as unsaved.
- *Loading model…* is shown while the model loads, by the model choice and next to *Save*, and disappears when it is done.
- The back button closes an enlarged image and stays on the page.
- **The warning about Home Mode was wrong and is gone.** Instead SynoArgus says when an Action Rule is **turned off**, with a button that turns it on. A rule with an old address is always shown.

**Security**
- **Changing the NAS address or who may log in requires the password** of the Surveillance Station account, also for imports.
- The protection against addresses to SynoArgus' own services is tighter, and go2rtc no longer has a network port. The NAS and SSO addresses are checked too. An address may not contain a user name (`name@`), and one that is too long is refused instead of being cut off.
- **No usage statistics to Google**: OpenVINO and Ultralytics (in the converter) sent such by default. Turned off.
- *Include passwords and keys* is not ticked from the start when you export. `/api/export` without `secrets=1` leaves them out.
- The SSO server must use https, also while SSO is turned off.
- The browser may only use full screen, sound, picture in picture and copying on SynoArgus' page (`Permissions-Policy`).
- A setting that cannot be saved is refused and no longer stays half changed until the next restart.

**Tools and guide**
- `tools/synoargus-container.sh` for DSM's Task Scheduler: removes a container that has kept a temporary name after a build and cannot be stopped, and starts SynoArgus again. See *Troubleshooting* in the guide.
- The guide describes `IMGSZ`: a model that analyses at 1280 x 1280.

## 1.2.0 (build 24) – 2026-12-25
**New settings page**
- One list in two groups, *Monitoring* and *System*, each row with its state and faults in red. On a phone every part opens as its own page; on a computer the list stays on the left. The browser's back button works between the pages.
- The camera page is a switch and a list – *What gives an event?*, *Zones and area*, *Test*, *Motion*, *Calibration*, *Link* – instead of one long page. A missing Action Rule is shown at once.
- **⚠ Error** in the header goes straight to *Connection*, where the login error and *Try again* are at the top.
- **Import shows what changes** before anything is saved.
- Better contrast, larger buttons, everything reachable with the keyboard, and full screen in Overview closes when the browser leaves full screen.

**Security**
- A saved password is never sent to a new address: change the address of the NAS, a notification or SSO and the password must be entered again. The same applies to imports.
- **Log out everywhere** and **Change key** (all webhook addresses) under *Login and security*. Turning off a login method ends its sessions.
- SSO: the ID token is checked (nonce, issuer, audience, expiry), and the account name is only taken from `username` or `sub`. **If your SSO login is refused after the update, the name is in the log – add it to the allowed accounts.** The certificate is checked for new SSO logins.
- Changes are only accepted from SynoArgus' own page. Stricter content policy, size limits, and webhooks cannot call SynoArgus' own internal services.
- Login limits cannot be passed with many attempts at once, and guessing no longer gets SynoArgus blocked by DSM.
- MQTT can be encrypted (TLS). Fewer secrets in error texts and raw data.
- The image build checks go2rtc and the built-in models against known checksums.
- The converter examines `.pt` files before loading them and refuses files with foreign code (`TRUST_MODELS=1` overrides).

**Reliability**
- If both settings files are damaged SynoArgus locks itself instead of starting a new setup.
- Notifications waiting to be sent and a running watch survive a restart. The watch reports when it gets no picture, and a slow notification no longer stops it.
- A person next to a vehicle is no longer ignored by *Ignore vehicles*. Calibration without values from Surveillance Station is refused, and a deleted camera ends its calibration.
- Removing a camera tells which notifications and rule are left. Errors when removing or logging out are shown.

## 1.1.5 (build 23) – 2026-12-11
- **Analysis area per camera:** under Cameras, *Draw analysis area* marks a box where the AI looks – at full resolution. Before, the whole image was always shrunk to the model size (640 px for YOLOX), so a person far away became only a few pixels. Exclusion zones and minimum size work as before. The area is shown dashed blue in *Take snapshot and analyse*, the live view and *Evaluate models*, which also use it.
- **Image quality High is the default** for new installs: snapshots from the camera's main stream give the AI the most pixels. The setting has a hint about it. Existing settings are not changed.
- **Clearer log:** e.g. *Nothing of interest (2 images, AI 230 ms, total 1650 ms)* instead of *(1650 ms)*, so it is clear that the total includes fetching the snapshots and the pause between them. Alarms show the same.

## 1.1.4 (build 22) – 2026-12-09
- **Save at the top:** the Save button sits at the top, below the tabs, and appears only when something has been changed (cameras, notifications, watch, modes, other). It stays in place while scrolling. The model loading note is now shown below the model choice.
- **No more blocked address after a password change:** before, SynoArgus tried to log in again for every call to Surveillance Station (a running watch makes several per second), so a changed password got the address blocked by DSM's auto block within seconds (DSM code 407).
  - One login attempt at a time; calls waiting meanwhile get the same answer.
  - After a wrong password, disabled account, two-step verification or blocked address SynoArgus stops trying and tries again when the settings are saved, with *Try again now* under Status, or after 15 minutes. Network errors give waits from 10 s up to 5 minutes.
  - **⚠ Synology login** in the header and a panel under Status show why and when the next attempt is made.
  - **Notification** to all active notifications when the login stops working and when it works again (Settings > Other > Surveillance Station, on by default).
  - Logging in to SynoArgus with an account that may only use Surveillance Station now also works when DSM answers code 401.
  - Warning under Settings > Other > Login, and in the setup, when only the service account may log in (a password change would lock you out).
- **Test versions on GitHub:** a tag with a hyphen (e.g. `v1.1.4-b22`) builds the image as `test` and creates a pre-release; `latest` and the update check are not affected.

## 1.1.3 (build 21) – 2026-11-17
- **Overview, playback of parts in the middle of a recording:** Surveillance Station sometimes sends only the first second of the part and fills the rest of the file with zeros. The browser then played one second, and SynoArgus fetched the next part (about 19 MB) for every second.
  - SynoArgus now reads how long each part really is. If a part is much shorter than asked for, it tries once whether Surveillance Station reads *playTimeMs* as the end point instead of the length, and uses that way from then on if it gives whole parts.
  - If no way works, the tile shows *Surveillance Station only sent 1 s of the recording* instead of fetching second by second. ▶ tries again.
  - The zeros are cut from the temporary files.
- **Raw data:** *Test fetching from Surveillance Station* tries several ways of fetching a part of the longest recording of the last day (start, 10 s, 120 s, the middle, the middle with the end point, without length, the whole file) and shows how many seconds of video each one gave. The playback log shows each part's real length.

## 1.1.3 (build 20) – 2026-11-15
- **Overview, playback:**
  - The shared clock from 1.1 is removed again; each tile plays on its own as in 1.0, with the stuck-video guard from 0.8.
  - Fixed: the browser fetched the same part again and again (about 19 MB each time) because Surveillance Station's files have their index at the end and SynoArgus could only send them from the start. Each part is now fetched once into a temporary file on the NAS and served with range support. Parts are one minute (was five), so playback starts quickly. Temporary files are removed after 10 minutes, at most 500 MB.
- **Evaluate models:** the button is called *Evaluate*; *Cancel* stops after the model that is running; each camera keeps its latest evaluation, shown when the camera is chosen in the list; *Delete* removes it. The setting under *Compute* is used as it stands, even if not saved.
- Raw data for troubleshooting shows the recordings of the last 24 hours (was 3 hours).

## 1.1.2 (build 19) – 2026-11-15
- Fixed: two events saved in the same millisecond got the same image file name, so the second image overwrote the first and both events showed the same picture. Image files are now created exclusively and get a sequence number if the name is taken. (Found by the tests on GitHub's faster runners.)

## 1.1.1 (build 18) – 2026-11-15
- Fixed: playback in Overview often ended with *Playback got stuck* after 1.1. The stuck-video guard from 0.8 did not know about the shared clock from 1.1, so a tile that was waiting to start or deliberately held back was taken for stuck and reloaded. The guard now only counts time when the clock wants the tile to play; a part that is still loading gets 20 s.
- A tile that falls behind catches up at most 1.25× (was 2×), which Surveillance Station's stream keeps up with.

## 1.1 (build 17) – 2026-11-14
- **Evaluate models:**
  - Alarms and watches are paused while it runs, so all power goes to the evaluation. The header shows it; both start again automatically, also after an error. Alarms meanwhile are saved as *Skipped* under Events.
  - Results are sorted by model name. **★ recommended** marks the best balance of confidence and speed (or says there is nothing to compare when no model found anything).
  - ⚠ is explained: the GPU cannot run that model, so it runs on the CPU.
  - New text: evaluate in different lighting conditions. "Recommended" removed from the model list.
- **Models the GPU cannot run are remembered** (e.g. YOLO26 on Intel HD 500): the next load goes straight to the CPU instead of spending ~35 s on a failing GPU compile. A new OpenVINO version or model file gives a new try.
- **Overview:** recordings are played on one shared clock – all tiles start together when they have loaded and are kept in step.
- **Time zone** is chosen from a list (grouped by region, this browser's zone first).
- Fixed: go2rtc answered *HTTP 400 yaml: line 1: did not find expected key* for every stream at start (the stream still worked). The config file is written in a form go2rtc can update, and a stream that exists is no longer reported as an error.
- Fixed: error tracebacks in the log when a live stream was closed by the browser.

## 1.0.1 (build 16) – 2026-11-13
- New screenshots in the README, the guide and the in-app guide, with realistic (AI-generated) camera images and the current interface. The images are now JPEG, which keeps the download small.

## 1.0 (build 15) – 2026-11-13
- **Evaluate models** (Settings > Other > AI): one image from a chosen camera is analysed by every installed model with that camera's settings. Each model is shown with the image and AI boxes, time per image, load time, CPU or GPU, what it found and whether it would have alarmed, fastest first. Optional comparison of CPU and GPU. *Use this model* selects it. Alarms carry on as usual meanwhile.
- After changing the AI model, *Loading model… (the first time can take up to a minute)* is shown next to Save.
- Calibration is marked *experimental*.
- **Overview:** the layout "1 camera" is now just "1"; the help text is folded under *Help*; **LIVE** is on the same row as the date and time; if the buttons do not fit on one row, <! and !> get a row of their own.

## 0.8 (build 14) – 2026-11-12
- **Overview:**
  - Opens as the start page.
  - New layout **1 camera** (‹ › switches camera).
  - Tap the date and time to **jump to a chosen point in time**.
  - **Zoom in full screen:** pinch with two fingers, + / − buttons, double-tap, drag to move, ⟲ to reset.
  - Where there is no recording, SynoArgus's own **image from the event** is shown.
  - Fixed: playback could get stuck, and pause/play did nothing. Playback that stands still is reloaded, the next part starts where the previous one actually ended (or at the next recording), and ▶ reloads a stuck video. The raw data shows the latest playbacks.
- **Settings > Other > Overview:** sound on at once in full screen, and whether the raw-data link is shown (off by default).
- **Cameras:** the fields from *Minimum confidence* to *Video stream* are under **More settings** (closed by default).
- All 80 object types have Swedish names; *Add another type…* is grouped (vehicles, animals, bags, other) and sorted.
- Fixed: the container could refuse to stop while Overview was open. SynoArgus now closes live streams and go2rtc and stops within 5 seconds. `docker-compose.yml` gains `init: true` and `stop_grace_period: 15s` – add them to your own compose file.

## 0.7.1 (build 13) – 2026-11-11
- **Overview:**
  - Fixed: recordings from the NAS were not shown and could not be played when Surveillance Station sent the recording list without start and stop times. The start is now read from the file name and the end is the next recording's start; the timeline shows everything the NAS has recorded, not only SynoArgus events.
  - The tab is now first in the menu.
  - New buttons: **<!** previous event (replaces *Last event*) and **!>** next event (after the last one: live). Order: <! −1 min −10 s ⏸/▶ +10 s +1 min LIVE !>.
  - Pause/play is always shown; pause in live freezes the picture.
  - Date and time on their own line below the buttons.
- Raw data for troubleshooting: Surveillance Station's stream keys (`StmKey`) are masked, the parsed recordings and a two-second test playback are included.
- go2rtc errors are shown per camera and cleared when the stream works again.

## 0.7 (build 12) – 2026-11-11
- **Overview** (experimental), new tab: all cameras live in a grid (1×2, 1×3, 2×2, 2×3, pages if there are more cameras), tap for full screen with sound, *Last event*, −1 min, −10 s, +10 s, +1 min, pause and LIVE, and a scrollable timeline with Surveillance Station recordings and SynoArgus events. Live video via the bundled [go2rtc](https://github.com/AlexxIT/go2rtc) (MIT), which listens on 127.0.0.1 only; SynoArgus passes the video to logged-in users over a WebSocket. Falls back to snapshots if live video cannot be played. Optional own stream address per camera. Raw data for troubleshooting.
- **Watch:**
  - Fixed: the watch could show "quiet" while someone moved. Identical snapshots from Surveillance Station are skipped, zone activity is judged per second instead of per image, and a large person close to the camera is no longer taken for a light change.
  - **Check presence with AI** (per watch): the AI looks at the zone every other second; a person sitting still keeps the zone occupied, and a new event *Nobody in the zone any more*.
  - Diagnostics: duplicates, share of the zone moving, skipped images, and *Show what the watch sees* (an image with motion and zone). Warning when the zone covers more than half the image. 1–4 images per second.
- **Notifications sent on request:** per notification *Send: Immediately / Only when called (webhook)*. Another system asks for it with `/api/notify?token=…&notifier=…&event=…[&text=…]`, optionally sent anyway after X minutes. New placeholder `%event_no%` / `%händelse_nr%`. Waiting notifications are marked ⏳ under Events. Warning for a notification without filters.
- **Export without secrets** also masks webhook URLs, ntfy topics and camera stream addresses.
- **Storage:** keep X days **or** at most Y MB, whichever comes first (default 14 days, 2000 MB). Space used shown under Other and Status.
- **Language before login:** the browser's language (Swedish or English) is used until you choose; the choice is stored in the browser.
- Fixed: after an update the browser could keep an old `app.js`, so buttons (e.g. under Watch) did nothing. Script and style URLs now carry the version and static files are sent with `no-cache`.
- README and guide: do not expose SynoArgus to the internet – use a VPN when away.

## 0.6.1 (build 11) – 2026-11-11
- Fixed: the tests failed on GitHub because a test helper used a package (Starlette) that is not installed there. The tests now need only NumPy and Pillow.
- GitHub Actions: `actions/checkout@v5` and `actions/setup-python@v6` (Node 24), runners pinned to Ubuntu 24.04.
- No changes to the app itself compared with 0.6.

## 0.6 (build 10) – 2026-11-11
- **Watch** (experimental), new tab under Settings: keeps an eye on a zone in one camera and reports *arrival*, *activity stops*, *activity resumes*, *leaves the zone* (towards the camera / another direction), *someone enters the picture*, *lingers* and *running for a long time*. Based on SynoArgus' own motion analysis (works in the dark and at a distance); the AI is only asked whether a newcomer is a vehicle. Per event: time limit, text, quiet time, notifications, *stop the watch*. Test mode, automatic stop, webhook `/api/watch?action=start|stop|status[&occupied=1]`, placeholders `%event%` / `%event_id%`, events saved with an image. Tuned against real recordings (day, dusk, night).
- **Install as an app (PWA)** under Settings > Other (requires https; guide for DSM reverse proxy + Let's Encrypt). Short message instead of a blank page when the NAS cannot be reached.
- Camera: *What should be registered as an event?*, *Active in mode*, *Minimum confidence* as a number field.
- Screenshots (drawn demo camera) in the README, the configuration guide and the in-app guide.
- Security (from a code review):
  - No passwords, session ids, keys or webhook addresses in the container log (the HTTP client and access log no longer log URLs; logins are sent in the request body).
  - `X-Forwarded-For` / `X-Forwarded-Proto` are only trusted from a proxy on the local network, so login throttling and the setup check cannot be bypassed from outside. Throttling also per account.
  - A failed first setup stores nothing. The SSO login checks the nonce.
  - All settings, cameras, notifications, watches and imports are validated; invalid values are refused with the field name.
  - Raw data from Surveillance Station masks passwords, keys and other rules' addresses.
  - `config.json.bak` is kept and used if `config.json` cannot be read.
- Schedule: entries missed while the NAS was busy or the container restarted are caught up (up to 24 h); the last known Home Mode state survives a restart, so a manually set mode is not overwritten.
- Tests are part of the repository (`tests/`) and run by GitHub Actions on every push and before every image build. OpenVINO is pinned to 2025.x.

## 0.5.1 (build 9) – 2026-11-09
- **New menu:** Events · Settings · Status · Guide. Settings has four tabs: Cameras · Notifications · Modes · Other. The last used tab is remembered. *Notifiers* is now called *Notifications*.
- **Guide** in the app (English and Swedish) and `docs/guide.md` on GitHub; the README now covers installation and points to the guide.
- **Unsaved changes warning** when leaving a tab, a camera or the page.
- **Schedule** can set *↩ Follow Home Mode* or *↩ Previous mode*. Between a schedule change and the return, Home Mode changes wait; a change by hand or via webhook applies immediately and ends the waiting.
- **I am walking past now**: 3 images per second for 90 seconds, motion measured between images 1 s apart, the AI analyses as many as it can. During the walk the calibration goes before alarms (alarm snapshots are taken immediately and analysed afterwards, up to 90 s late) – confirmation before start and a countdown in the header.
- **One calibration at a time** (checked in the UI and on the server).

## 0.5 (build 8) – 2026-11-09
- **Calibration** per camera (12–72 h): image pairs every 30 s with SynoArgus' own motion measurement in the detection area plus AI, every Surveillance Station reaction logged with the AI result, *I am walking past now*, load protection.
- Report: reactions, share of noise, missed targets, reactions per hour, day/night; proposal within ±10 in steps of 5 that never lowers the share of reacting targets; minimum data requirements; *Apply* and *Undo*.
- No images are stored; raw data is deleted when the report is ready.

## 0.4.3 (build 7) – 2026-11-09
- **Modes** (Home / Night / Away, renameable, add your own): per camera *Alarms in mode*, per notifier *Only in mode*. Mode pill in the header, mode buttons under Status.
- Mode changes by hand, schedule, webhook (`/api/mode`) or by following Surveillance Station Home Mode – last change wins.
- Action Rules created by SynoArgus are active in Home Mode; *Fix the rule* turns it on for existing rules.
- Yellow warning when a notifier filters on a type (or mode) that its cameras never alarm for.
- Every call from Surveillance Station is logged under Status (also ignored ones, with the reason).
- Wording: "reactions" instead of "triggers" in the motion meter and texts.

## 0.4.2 (build 6) – 2026-11-09
- Fixed (important): *Create rule* overwrote an existing Action Rule (Surveillance Station uses `ruleId`, which was copied from the template). New rules are now built from scratch: motion detected on the camera → webhook to SynoArgus, all week. Safety check: exactly one new rule, no existing rule changed.
- *Fix the rule* for SynoArgus rules not triggered by motion on the right camera.
- Created rules are remembered and shown even when the rules cannot be read.
- Clear messages for missing permissions: Administrator for Action Rules, All-Object Manager for motion detection.
- Raw data box wraps and has a copy button.
- Fixed: own models were labelled "built-in". Model list shows a hint per model (fast / balanced / accurate).
- Update instructions: stop the project first, then Build, then *Remove Unused Images*.
- docker-compose.yml: enabling the converter = delete the first character on each line (indentation stays correct).

## 0.4.1 (build 5) – 2026-11-09
- Fixed: motion detection tuning showed NaN – Surveillance Station returns values as objects (`{"value": 95, "minValue": 1, …}`).
- Saving sensitivity/threshold now sends all other motion settings (detection region etc.) back unchanged, respects min/max and verifies the result.
- Action Rules: shows whether a rule exists for the camera, **Create rule** (from an existing webhook rule as template) and **Update the address** for rules pointing to an old token. Experimental.
- README: credits to SynoAI and a note on AI-assisted development.

## 0.4 (build 4) – 2026-11-09
- Built-in model is now **YOLOX** (Apache-2.0, tiny/s/m). Own Ultralytics models (YOLO26 etc.) via the optional converter container; models in `data/models` are picked up automatically.
- Ready-made images on GitHub Container Registry, built by GitHub Actions – no build on the NAS needed.
- Update check against GitHub (daily + button under Status, dot in the menu).
- English and Swedish UI; alerts and `%what%` follow the language. English placeholder names (`%camera%`, `%what%` …).
- Time zone setting.
- New notifiers: **email**, **Telegram**, **ntfy**.
- Control webhook: `/api/control?camera=all|<name>&action=on|off|toggle|status`.
- Live view with full screen and optional AI overlay.
- Motion detection tuning: read/write Surveillance Station sensitivity and threshold (±5) and a live motion meter.
- Settings export/import (optionally with passwords).
- "Delete all events" under Settings > Storage.
- Mobile: menu on its own row, full width.
- README in English, MIT license.

## 0.3 (build 3) – 2026-11-08
- Placeholders in webhook URL and Pushbullet title/text, with clickable help.
- Copy button works over HTTP; hidden fields fixed; more robust DSM login; unlock via `SYNOARGUS_UNLOCK=1`.

## 0.2 (build 2) – 2026-11-08
- Local model files in `modeller/`, retries and fallback download, cleaner build log.

## 0.1 (build 1) – 2026-11-07
- First version: Surveillance Station trigger, YOLO26 via OpenVINO, per-camera filters and zones, Pushbullet/webhook/MQTT, web UI, DSM/SSO login.
