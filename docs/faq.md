# FAQ

Kurze Antworten und Umgehungen für das, was am häufigsten aufkommt. Wo es
eine ausführlichere Fassung gibt, ist sie verlinkt.

Steht dein Problem nicht hier, führt der [UAT-Leitfaden](uat.md) die bekannten
offenen Fehler auf, die vor einem Issue einen Blick wert sind, und
[support-bundle.md](support-bundle.md) erklärt, was du anhängen solltest.

---

## Rooten und Entsperren

### Der XDA-Thread sagt, ich soll auf amonet v2.0.0 aktualisieren. Soll ich?
**Nicht auf einem Echo, auf dem Revoice unter FireOS 5 läuft.** v2.0.0
(10. September 2026) ersetzt die Bootloader des Echo, und danach bootet
FireOS 5 nicht mehr — ein laufendes Gerät hört also auf zu laufen, und einen
sicheren Rückweg gibt es nicht.

- **Du entsperrst einen neuen Echo:** beide Versionen gehen, sie entscheiden
  nur, welcher Weg des Assistenten offen steht — v1.1.0 lässt das Gerät auf
  FireOS 5 und damit beide Wege, v2.0.0 bringt es auf FireOS 6, wo nur emOS
  geht. Auf **v1.1.0** hat das Projekt die meisten Gerätestunden.
- **v2.0.0 ist schon drauf:** versuche nicht, durch Flashen von FireOS 5 oder
  eines älteren amonet zurückzukommen. v2.0.0 hat Preloader, LK und TrustZone
  überschrieben, und die alten von Hand zurückzuschreiben ist genau der Weg,
  auf dem ein Echo hart gebrickt wird. Dein Echo bleibt auf FireOS 6 — und
  das ist **keine Sackgasse mehr:** emOS läuft seit 0.5 auch auf dessen
  32-Bit-Kernel, und der Assistent baut ein dazu passendes Image. Der
  FireOS-Weg verweigert sich dort weiterhin, der emOS-Weg nimmt das Gerät an.
  Bisher ist das auf **einem** Gerät gebootet worden, und noch kein v2-Echo
  ist vollständig durch den Assistenten gelaufen.

Warum das so ist, steht ganz oben in [rooting](rooting.md).

### Das Entsperren läuft auf meinem Mac nicht.
**Es braucht Linux.** Das Entsperren ist
[R0rt1z2s Arbeit auf XDA](https://xdaforums.com/t/unlock-root-twrp-unbrick-amazon-echo-dot-2nd-gen-2016-biscuit.4761416/),
nicht unsere, und es funktioniert nicht unter macOS. Ein Live-USB-Stick
genügt — das Entsperren ist der einzige Schritt, der Linux braucht. Alles
danach, auch der Einrichtungsassistent, läuft in einem Chromium-Browser auf
jedem Betriebssystem.

### `brick.sh` verweigert mit „restricted on locked hw", oder `fastbrick.sh` bleibt bei „Sending payload..." stehen.
**Dein Dot ist nicht auf dem neuesten FireOS.** Der Exploit funktioniert nur
mit aktueller Firmware. Bei amonet 2.0.0 kann `fastbrick.sh` die Verweigerung
verdecken: Ein Besitzer hat festgestellt, dass seine Wiederholschleife den
Fehler schluckt — es wartet dann bei „Sending payload..." statt
abzubrechen. Ein Dot, dessen Fastboot LK `41fb3ce-20221007_151724` meldet,
ist ebenfalls in diesem Zustand. Drei Besitzer sind darüber hinweggekommen,
indem sie Amazon zuerst auf Fire OS 6574.1 aktualisieren ließen
(Softwareversion `13222530692` oder neuer in der Alexa-App,
[#567](https://github.com/wilbowes/EchoMuse/issues/567)).

1. Den Dot mit einem Amazon-Konto koppeln (irgendeinem — ein Wegwerfkonto
   genügt), damit er ins WLAN kommt.
2. Stummschalten und 20–30 Minuten eingesteckt stehen lassen. Das
   Stummschalten verhindert, dass Wakewords das Update unterbrechen.
   Womöglich braucht es zwei solcher Runden ohne Aufsicht.
3. Dann „Alexa, check for software updates" sagen, um ihn auf den aktuellen
   Stand zu bringen.
4. `brick.sh` (oder `fastbrick.sh`) erneut versuchen.

### Der Assistent bleibt bei „Boot-Image sichern" stehen und nennt `boot_a_x`.
**Der Echo trägt die Partitionstabelle von amonet v1 unter einem v2-Entsperren.**
v2 zu installieren soll die ursprüngliche Tabelle wiederherstellen, und auf
diesem Echo hat es das nicht. Der Assistent hat nichts gelesen und nichts
geschrieben. FireOS neu aufzuspielen ändert die Tabelle nicht und hilft
deshalb nicht.

Ein Besitzer kam daran vorbei, indem er amonet v2 noch einmal installierte,
als Zip aus TWRP ([#712](https://github.com/wilbowes/EchoMuse/issues/712)). **Wir haben das selbst nicht
durchgeführt und können dir nicht sagen, dass es sicher ist:** Es schreibt
Partitionstabelle und Bootloader neu, und ein Echo, auf dem das auf halbem Weg
scheitert, startet womöglich nicht mehr. Frag zuerst im XDA-Thread und zitiere
die Fehlerzeile des Assistenten.

### Das Sideload von FireOS 5.5.5.4 scheitert mit einem roten Aufblitzen des Rings.
Spiel es noch einmal per Sideload auf. Beim zweiten Versuch klappt es meistens.

1. Verbinde den Dot mit einem Amazon-Konto (irgendeinem — leg dir ein
   Wegwerfkonto an), damit er ins WLAN kommt.
2. Schalte ihn stumm und lass ihn 20–30 Minuten eingesteckt. Das Stummschalten
   verhindert, dass Wakewords das Update unterbrechen. Womöglich brauchst du
   zwei solcher unbeaufsichtigten Runden.
3. Sag dann „Alexa, check for software updates", um ihn auf den aktuellen
   Stand zu bringen.
4. `brick.sh` erneut versuchen.

Zwei Dinge, über die Beitragende dabei gestolpert sind: Wenn die Alexa-App
einen sehr alten Dot nicht koppeln will, wähle in der App **Echo Tap**, um den
alten Hotspot-Kopplungsablauf zu bekommen; und schalte jeden Dateimanager
**aus**, der USB-Geräte automatisch einhängt — er schnappt sich den Handshake
und lässt spätere adb-Schritte mit wenig hilfreichen Fehlern scheitern.

### Das Sideloading von FireOS 5.5.5.4 scheitert mit einem roten Aufblitzen des Rings.
Nochmal sideloaden. Beim zweiten Versuch klappt es in der Regel.

### Tiefergehende Fragen zum Entsperren selbst.
Die gehören in den [XDA-Thread](https://xdaforums.com/t/unlock-root-twrp-unbrick-amazon-echo-dot-2nd-gen-2016-biscuit.4761416/).
Wir verlinken ihn bewusst, statt ihn zu kopieren — eine Kopie veraltet, ohne
dass es jemand merkt.

### Habe ich ihn gebrickt?
**Wahrscheinlich nicht dauerhaft.** Ein im Preloader hängender Dot ist meist
zu retten — siehe die Recovery-Hinweise im XDA-Thread. Flashe nichts weiter
darauf, bevor du nachgefragt hast.

### The Dot boot-loops on one computer but not on another.
**The USB port can't power it.** The Dot draws the most as it enters TWRP,
when the ring turns bright white, and a weak port lets it brown out and
restart. Its own adapter supplies 9 W (5.2 V at 1.8 A); a computer's
USB 2.0 port need supply only 2.5 W (0.5 A).

To confirm a lack of power, boot into TWRP on a wall charger rated 1.8 A
or more. A charger carries no data, so it cannot finish the unlock, but a Dot that
stops looping on it has a power problem. Then finish from another computer.
One owner's Dot looped on a desktop's ports, reached TWRP at once on a
charger, and finished from a different computer.

---

## Der Einrichtungsassistent

### Der Assistent sieht mein Gerät nicht oder sagt, ein anderes Programm benutze es.
**Führe zuerst `adb kill-server` aus.** Ein laufender adb-Server auf deinem
Rechner hält das Gerät fest, und der Browser kommt nicht heran. Das ist mit
Abstand der häufigste Fehler beim Einrichten.

### Die Geräteauswahl zeigt nichts an.
Nimm **Chrome oder Edge**. Der Assistent spricht per WebUSB mit dem Gerät, und
andere Browser verhalten sich unterschiedlich. Brave ist insbesondere
unbestätigt.

### Der Assistent sagt, er brauche einen sicheren Kontext.
Wenn du Home Assistant über einfaches `http://` erreichst, blockiert der
Browser WebUSB, und der erste Schritt des Assistenten nennt dir den genauen
Origin, den du freigeben musst. Entweder du lieferst Home Assistant über HTTPS
aus, oder du trägst diesen Origin unter
`chrome://flags/#unsafely-treat-insecure-origin-as-secure` ein und startest
den Browser neu. Der Eintrag muss Schema, Host **und Port** exakt treffen —
einer für irgendeine andere Adresse deckt ihn nicht ab.

### Die USB-Verbindung bricht alle paar Sekunden ab und meldet sich neu an.
`persist.sys.usb.config` steht auf `mtp,adb`, und das zusammengesetzte
USB-Gadget ist es, was den Bus abwirft — etwa alle sechs Sekunden, jedes Mal
mit `device firmware changed` im `dmesg`. Es auf `adb` allein zu zwingen
behebt das. Nichts an Revoice braucht MTP.

**`setprop` von einem gestarteten Gerät aus funktioniert nicht.** Androids
Property-Dienst verweigert genau diese Eigenschaft, egal was `ro.secure` und
`ro.debuggable` sagen (`init: sys_prop: permission denied uid:2000
name:sys.usb.config`) — sie muss also geändert werden, bevor diese Schicht
greift. Entpacke aus TWRP heraus das Boot-Image, ändere `default.prop` zu
`persist.sys.usb.config=adb`, ergänze `persist.sys.usb.state=adb`, packe es
wieder ein und schreibe es zurück — die vollständigen Befehle stehen in
[#79](https://github.com/wilbowes/EchoMuse/issues/79).

Ursache gefunden von @kylegordon, unabhängig bestätigt von @midiland, bei dem
`setprop` allerdings funktioniert hat — einen ersten Versuch wert, er kostet
nichts.

*(Dieser Eintrag riet früher dazu, `mtp,adb` zu setzen, was die Ursache ist
und nicht die Lösung. Korrigiert am 2026-09-05.)*

### Ein Schritt des Assistenten ist gescheitert und ich weiß nicht warum.
Jeder gescheiterte Schritt bietet eine Diagnose an. Hol sie dir vor dem
nächsten Versuch — der Zustand, in dem das Gerät ist, *ist* die Diagnose, und
ein erneuter Versuch zerstört ihn.

### The wizard says `/data` is not mounted in TWRP.
**The userdata partition may have no filesystem yet.** The unlock can leave
it blank, and a device that goes straight from the unlock into TWRP never
boots Android, which is what would normally format it. One TWRP build has
also been seen with no filesystem type on its `/data` line.

The fix is TWRP's **Wipe → Format Data**. It **erases everything on `/data`**,
which on a freshly unlocked Dot is nothing. On a Dot you have been using, stop
and ask on [#598](https://github.com/wilbowes/EchoMuse/issues/598) first.

### The Build emOS step fails.
Check anything between your browser and Home Assistant. This step sends your
boot image (about 9 MB) to the controller, and a reverse proxy with a small
upload limit refuses it. NGINX's default is 1 MB; raise `client_max_body_size`
([#556](https://github.com/wilbowes/EchoMuse/issues/556)).

### The Echo boot-loops straight after provisioning.
In both reports so far, the unlock hadn't finished. On amonet 2.0.0, check
FireOS 6 was flashed to **both** slots, and redo that step from R0rt1z2's
thread if not ([#619](https://github.com/wilbowes/EchoMuse/issues/619),
[#603](https://github.com/wilbowes/EchoMuse/issues/603)). Your escrowed boot
image puts the boot partition back from TWRP if you need to start over.

### Connect Console fails on Linux.
"Failed to open serial port" in the wizard means the browser was refused the
Echo's serial port by your computer; the Echo has booted emOS and is waiting
for WiFi. Three Linux users with Chromium have hit it
([#605](https://github.com/wilbowes/EchoMuse/issues/605),
[#767](https://github.com/wilbowes/EchoMuse/issues/767),
[#810](https://github.com/wilbowes/EchoMuse/issues/810)), and one on Fedora
got past it by joining the group that owns the port:

```
sudo usermod -aG dialout $USER     # then log out and back in
```

ModemManager also probes new USB serial devices on many distributions, so
run `sudo systemctl stop ModemManager` and `adb kill-server` before clicking
Connect Console. If it still fails, open the console yourself (below) and
finish the WiFi step there.

### After the reboot into emOS the ring sits blue, or part of it turns red.
**The Echo has booted emOS and is waiting for WiFi.** A blue ring with a
brighter segment throbbing means it has no network saved yet, which is where
every new install stops until the wizard's WiFi step. Red means a saved
network did not connect within two minutes. Neither is a failed flash.

If the wizard can't open the console to finish, open it yourself (below) and
run `em-wifi`: it scans, you pick a network by number (or `h` to type a
hidden network's name) and type the password
([#810](https://github.com/wilbowes/EchoMuse/issues/810),
[#825](https://github.com/wilbowes/EchoMuse/issues/825)).

---

## emOS

### emOS oder FireOS: was soll ich im Assistenten wählen?
Der Assistent bietet **emOS** zuerst an. Es ersetzt Android auf dem Echo
vollständig und behält nur Amazons Kernel — und es ist der Grund, warum sich
die 3,5-mm-Klinke dort korrekt verhält. **FireOS** ist einen beschrifteten
Klick daneben und das, worauf die meisten Geräte im Feld laufen. Beide Abläufe
sichern dein ursprüngliches Boot-Image, bevor sie irgendetwas schreiben (der
FireOS-Ablauf seit Controller 2.24.0), und es aus TWRP zurückzuspielen dauert
etwa zehn Sekunden. emOS läuft nach beiden amonet-Versionen; der FireOS-Ablauf
braucht **v1.1.0**. Siehe die erste Frage auf dieser Seite.

### Wie öffne ich die emOS-Konsole selbst?
Den Echo per USB anstecken und seinen seriellen Port in einem Terminal
öffnen, mit 115200 Baud:

- **Linux:** `screen /dev/ttyACM0 115200`. Die Nummer wechselt;
  `ls /dev/ttyACM*` listet die Kandidaten.
- **macOS:** `screen /dev/tty.usbmodem* 115200`
- **Windows:** ein serielles Terminal wie PuTTY, auf dem COM-Port, den der
  Geräte-Manager für den Echo zeigt.

`screen` unter Linux ist von Nutzern bestätigt; die Zeilen für macOS und
Windows sind die üblichen Namen für ein serielles USB-Gerät und wurden an
emOS noch nicht bestätigt. Hast du ein Konsolenpasswort gesetzt, fragt es
zuerst danach.

Das Banner, das es ausgibt, nennt die Adresse des Echos, den Controller, mit
dem er verbunden ist (oder `not connected`), und wo die Logs liegen.
`/tmp/server.log` ist das von Revoice.

### Der Echo ist im WLAN, verbindet sich aber nie mit dem Controller.
Der Echo findet den Controller per mDNS, und das überquert weder Subnetze
noch VLANs. Beide ins selbe Netz stellen, oder dem Echo eine
[feste Controller-Adresse](configuration.md#static-controller-endpoint) geben. Zum
Nachsehen die Konsole öffnen und `tail -n 40 /tmp/server.log` laufen lassen:
wiederholte Zeilen `mDNS: no server found` heißen, dass die Suche das Problem
ist.

Auch mit einer festen Adresse muss die Firewall den Echo noch TCP 8767 und
8770 auf dem Controller öffnen lassen (die Standardports). Ein mDNS-Relay
zwischen den VLANs reichte bei einem Besitzer nicht ([#827](https://github.com/wilbowes/EchoMuse/issues/827)).

### Kein Ton unter emOS mit FireOS 6.
Controller auf **2.24.1** und Gerät auf **v2.16.0** aktualisieren. Ältere
Firmware ließ einen Teil des Lautsprecherwegs auf FireOS 6' Kernel
abgeschaltet ([#587](https://github.com/wilbowes/EchoMuse/issues/587)).

### Wie aktualisiere ich emOS?
Öffne den Echo im Dashboard und geh auf **Updates**. Ein Echo auf emOS hat
dort eine **emOS**-Fläche mit der laufenden Version und der neuesten
Veröffentlichung; drück **Aktualisieren**. Das braucht Controller 2.26.0 oder
neuer und installiert emOS 0.10 oder neuer. Auf einem älteren Controller
führst du stattdessen die Bau- und Flash-Schritte des Assistenten erneut aus.

### Wie aktualisiere ich emOS?
Öffne den Echo im Dashboard und geh auf **Updates**. Ein Echo auf emOS hat
dort einen Bereich **emOS** mit der laufenden Version und der neuesten
Veröffentlichung; drück **Update**. Das braucht einen Controller neuer als
2.25.0 und installiert emOS 0.10 oder später. Auf einem älteren Controller
führst du stattdessen die Bau- und Flash-Schritte des Assistenten erneut aus.

Der Echo startet neu und ist nach etwa einer Minute zurück — WLAN,
Einstellungen und Konsolenpasswort bleiben unangetastet. Erreicht das neue
Image den Controller nicht, startet sich der Echo alle drei Minuten selbst neu
und legt nach drei Versuchen das vorherige Image zurück und zeigt einen
bernsteinfarbenen Ring. Das dauert etwa elf Minuten, und das Protokoll des
Echos sagt danach, dass er zurückgerollt ist.

**Lass den Echo während des Updates am Strom.** Ein Stromausfall in der einen
Sekunde, in der die Boot-Partition geschrieben wird, hinterlässt ein Image,
das nicht startet — und davon zu genesen braucht TWRP, ein USB-Kabel und den
Einrichtungsassistenten. Nach diesem Schreibvorgang kann nichts mehr diesen
Zustand herbeiführen.

### Wie führe ich den Assistenten auf einem emOS-Gerät noch einmal aus?
emOS hat kein adb, der Assistent sieht das Gerät also nicht direkt. Öffne die
USB-Konsole, führe `/init recovery` aus, und der Echo startet in TWRP neu — wo
der erste Schritt des Assistenten ihn annimmt. Das braucht emOS 0.4 oder
neuer.

Sagt der Assistent danach, das Gerät sei bereits registriert, wähle
**„Migrieren"** und nicht Löschen. Löschen wirft die Konfiguration dieses
Geräts weg und ändert **alle** Home-Assistant-Entitäts-IDs, weil HA Entitäten
an der Geräteidentität festmacht und ein neu hinzugefügtes Gerät ein neues
ist. Migrieren behält beides.

### Kann ich meinen bestehenden Echo auf emOS umstellen, ohne alles neu einzurichten?
**Ja.** `/data` überlebt das Schreiben der Boot-Partition, also kommen die
Revoice-Installation, die Link-Zugangsdaten, der gemerkte Controller, der
Mute-Zustand und die WLAN-Konfiguration mit — und die Seriennummer ändert sich
nicht, also auch nicht die Geräte-ID. Im Assistenten den emOS-Ablauf wählen
und beim ersten Schritt **„Migrieren"** statt Löschen. Die vollständige
Anleitung, samt dem, was nicht mitkommt, steht in
[emos-migration.md](emos-migration.md).

---

## Controller und Dashboard

### Add-on oder Docker-Container — was soll ich nehmen?
Was dir besser passt. **Beide sind gleichwertig**, und keines wird zugunsten
des anderen vernachlässigt. Das Add-on ist einfacher, wenn du ohnehin Home
Assistant OS betreibst; der Container ist die Antwort, wenn der Controller
woanders leben soll.

### Ich habe im Add-on nur Lesezugriff und komme nicht mehr an Admin.
Behoben — **aktualisiere den Controller**. Die Regel zählt jetzt
Home-Assistant-Administratoren, die sich über Ingress anmelden können, also
bekommt der erste HA-Benutzer Adminrechte. Beim ersten Laden der Seite nach
dem Update liest das Dashboard deine Rolle neu vom Server und korrigiert sich
selbst; mehr solltest du nicht tun müssen.

Wenn du auf einem älteren Stand feststeckst, in der Browser-Konsole:

```js
['em_token','em_role','em_auth_via'].forEach(k => localStorage.removeItem(k));
location.reload();
```

Hintergrund: [#235](https://github.com/wilbowes/EchoMuse/issues/235).

### Wie aktualisiere ich den Controller?
```
docker compose -f docker-compose.deploy.yml pull && docker compose -f docker-compose.deploy.yml up -d
```
oder aktualisiere das Add-on aus Home Assistant heraus. **Der Update-Hinweis
im Dashboard ist ein Hinweis und bleibt es** — der Controller ist dein
Container, und ein Prozess kann sich nicht mitten in einer Anfrage selbst
neu starten und dir danach erzählen, wie es lief.

### Home Assistant bietet ein Update an, aber die Installation scheitert.
Warte ein paar Minuten und versuche es erneut. Home Assistant sieht eine neue
Version kurz bevor ihr Image fertig veröffentlicht ist, und bis dahin
scheitert die Installation mit `manifest unknown`. An deiner Installation ist
nichts falsch.

### Das Add-on startet nicht: „NumPy was built with baseline optimizations: (X86_V2)".
Behoben in **2.23.1**; aktualisiere das Add-on. Betroffen waren Proxmox-VMs
mit dem CPU-Typ `kvm64`, dem Befehle fehlen, die NumPy 2.4 brauchte.
[#496](https://github.com/wilbowes/EchoMuse/issues/496).

### Der Update-Hinweis zeigt keine Versionshinweise.
Die Hinweise kommen aus der Tag-Annotation. Sind sie leer, ist das unser
Fehler — bitte melde es mit der Version, auf der du bist.

### Das Dashboard zeigt mein Gerät als Online, aber nichts geht.
Sieh unter **Gerät → Status → Voice assistant** nach. `Waiting for HA` heißt,
dass Home Assistant sich nie mit diesem Satelliten verbunden hat — meist ein
veralteter HA-Konfigurationseintrag, nachdem ein Gerät neu hinzugefügt wurde.
Lösche den ESPHome-Eintrag in HA und lass ihn neu finden.

### Wo liegen meine Daten?
In SQLite neben dem Controller — beim Add-on unter `/data`, beim Container im
eingehängten Volume. Sichere dieses Verzeichnis; darin stecken Geräte,
Benutzer, Konfiguration, Aktivitätsverlauf und die TLS-Zertifizierungsstelle.

### Kann ich den Controller auf eine andere IP umziehen?
Ja. Geräte finden ihn per mDNS, und das TLS-Zertifikat identifiziert ihn
bewusst über den Namen und nicht über die Adresse — er kann sich also frei
bewegen. **Feste Endpunkte für geroutete oder getunnelte Netze sind in
Arbeit** — [#106](https://github.com/wilbowes/EchoMuse/issues/106) /
[#166](https://github.com/wilbowes/EchoMuse/issues/166).

---

## Home Assistant

### Der Dialog „Sprachsatellit einrichten" läuft in einen Timeout und braucht „Wiederholen".
**Bekannt und rein kosmetisch** — auf Wiederholen drücken, dann geht es durch.
Der Klang spielt, der Satellit wird eingerichtet, und HAs Dialog gibt auf,
bevor er die Antwort hört.
[#219](https://github.com/wilbowes/EchoMuse/issues/219).

### Home Assistant weist mein Gerät ab: „Unexpected device found at …".
Ein ESPHome-Konfigurationseintrag in HA ist auf Host **und Port** geschlüsselt
und zeigt auf einen Port, der inzwischen zu einem anderen Gerät gehört —
meist nachdem Geräte gelöscht und neu hinzugefügt oder Release-Kanäle
gewechselt wurden. **Lösche den veralteten ESPHome-Eintrag in HA und lass ihn
neu finden.** Beachte: Das Gerät bekommt dabei neue `entity_id`s, Automationen
mit den alten müssen also angepasst werden.

### Jede Durchsage wirft einen Fehler ins HA-Log.
Behoben — aktualisiere den Controller. Wir haben einen Media-Player-Zustand
gesendet, für den HA keine Zuordnung hat.

### Kann ich zwei verschiedene Wakewords für zwei Assistenten nutzen?
**Noch nicht, aber die Hälfte von Home Assistant funktioniert bereits.** HA
wählt eine Pipeline anhand des Wakeword-Ausdrucks, den der Satellit meldet,
und wir melden ihn inzwischen. Was fehlt, ist mehr als ein Wakeword-Modell
gleichzeitig laufen zu lassen. Verfolgt als
[#112](https://github.com/wilbowes/EchoMuse/issues/112).

### Music Assistant verhält sich seltsam.
Siehe [#210](https://github.com/wilbowes/EchoMuse/issues/210) — und bitte
ergänze deinen Aufbau, dieses Issue braucht mehr Meldungen, als es hat.

### Das Gerät wird nicht als Ziel für „ein Gespräch beginnen" angeboten.
**Aktualisiere den Controller.** `assist_satellite.start_conversation` und
`assist_satellite.ask_question` werden beide unterstützt, Aufmerksamkeitston
eingeschlossen. Ein Gerät erscheint erst als Ziel, wenn es ein funktionierendes
Mikrofon meldet — fehlt es weiterhin, prüfe, ob das Gerät verbunden ist.

---

## Sprache, Wakewords und Audio

### Er wacht nicht zuverlässig auf.
Der Reihe nach:

1. **Config → Wake word → Sensitivity**, Richtung „Eager" schieben.
2. **Config → Microphones → mic gain**, wenn der Raum groß ist oder du weit
   vom Gerät entfernt stehst.
3. Ein anderes Modell probieren. Die mitgelieferten
   openWakeWord-Modelle passen sehr unterschiedlich gut zu einer bestimmten
   Stimme.

Springt er gar nicht erst an, während die Aktionstaste funktioniert, kann das
mittlere Mikrofon ausgefallen sein: Das Wakeword horcht allein auf diesem.
**Config → Microphones → Advanced → Wake word microphone** verlegt es auf
eines der sechs am Rand ([#705](https://github.com/wilbowes/EchoMuse/issues/705)). Das ist Firmware v2.18.0
(Early Access ab v2.18.0-ea.2).

Wenn er in einem ruhigen Raum auf normale Sprechentfernung immer noch nicht
anspringt, ist das eine Meldung wert — mit Modellnamen und Entfernung.

### Er wacht auf, obwohl niemand etwas gesagt hat.
Sensitivity Richtung „Precise" schieben. Wenn er speziell bei laufendem
Fernseher auslöst, ist [#294](https://github.com/wilbowes/EchoMuse/issues/294)
die offene Arbeit dazu — schreib dazu, was lief.

### Kann er einen Ton spielen, wenn er das Wakeword hört?
Ja, ab Controller 2.25.0 und Firmware v2.17.0. In der Fläche **Config → Wake
word** des Echos steht er in der rechten Spalte, unter dem Regler für das
Arbitrierungsfenster, mit den Stufen Leise, Mittel und Laut. Standardmäßig
aus. Ist die Fläche ausgegraut, folgt der Echo der Flotteneinstellung — stell
ihn auf Gerät um oder ändere es in den Flotteneinstellungen. Der Ton ist
eingebaut und lässt sich nicht durch einen eigenen ersetzen.

### Kann ich mein eigenes Wakeword nutzen?
Ja — [oww_forge](../oww_forge/README.md) trainiert eines, und du installierst
es im Dashboard unter **Config → Wake word → + Custom model**. Nimm lieber das
veröffentlichte Docker-Image, als es selbst zu bauen; die Upstream-Pins, die
es funktionieren lassen, bleiben nur in einem veröffentlichten Artefakt
erhalten.

### Wie höre ich, was das Gerät tatsächlich an die Spracherkennung geschickt hat?
**Config → Microphones → Advanced → save utterances.** Der Ton erscheint
danach pro Gespräch im Reiter **Activity** des Geräts. Das ist exakt der Ton,
den Whisper bekommen hat — also genau das Richtige zum Anhören, wenn die
Transkription falsch ist.

### Der Ton verzerrt, wenn es laut wird.
Sieh unter **Config → Playback** nach: Limiter und Bass-Schutz sollten an
sein. Wenn es weiter verzerrt, melde den Lautstärkeprozentsatz — die Zahl ist
die Diagnose.

### Die 3,5-mm-Klinke ist sehr leise, oder es spielt nur ein Kanal.
Behoben in Firmware v2.18.0 (Early Access ab v2.18.0-ea.2). Ein
Codec-Schalter, den das Original mit eingestecktem Stecker einschaltet, wurde
nie gesetzt ([#566](https://github.com/wilbowes/EchoMuse/issues/566), [#669](https://github.com/wilbowes/EchoMuse/issues/669)). Auf älterer
Firmware holt `tinymix -D 0 "Audio_DacMux_Setting" On` aus einer Shell das bis
zum nächsten Neustart zurück.

### Der interne Lautsprecher ist leiser als beim Original.
Bei manchen Dots gemeldet und bei anderen desselben Modells nicht
([#630](https://github.com/wilbowes/EchoMuse/issues/630)); eine Einstellung dafür gibt es noch nicht.
`HP Driver Gain` mit `tinymix` zu ändern hält ein paar Sekunden, weil die
Firmware ihre eigene Lautsprecher-Wegwahl immer wieder zurückschreibt.

### Es klingt schlechter als das originale Alexa.
Teils richtig, teils behoben. Ein Übersteuern des DAC oberhalb von Unity Gain
wurde gefunden und korrigiert, das war der größte Anteil. Was bleibt: Das
Original wendet eine erhebliche Treiberkorrektur an, die wir noch nicht
haben — [#247](https://github.com/wilbowes/EchoMuse/issues/247).

### Die Musik pausiert, statt unter einer Sprachantwort leiser zu werden.
Ducking braucht Firmware, die Audio-Mixing ankündigt. Aktualisiere die
Geräte-Firmware; wenn sie weiter pausiert, sieh unter Gerät → Status nach und
melde es.

### Manche Befehle brauchen fünfzehn Sekunden bis zur Antwort.
Behoben in **2.23.0**; aktualisiere den Controller. Es traf kurze Befehle wie
„Stopp" und das Sprechen direkt nach dem Wakeword, weil Home Assistants
Erkennung des Sprechendes manchmal gar nicht erst anlief und ihr eigenes
Fünfzehn-Sekunden-Limit auslief. Passiert es weiterhin, melde es mit einem
Support-Bundle. [#485](https://github.com/wilbowes/EchoMuse/issues/485).

### Lange Antworten fangen spät an zu sprechen.
Standardmäßig spricht der Dot erst, wenn Home Assistant die ganze Antwort
hat — eine lange Antwort von einem langsamen Modell beginnt also spät.
Schalte **Konfiguration → Playback → Sprechen, während die Antwort entsteht**
ein, dann beginnt es mit dem ersten Satz. Es braucht einen Gesprächsagenten
und eine Sprachausgabe, die beide streamen, und ein Modell, das langsamer ist
als Sprache, kann zwischen den Sätzen stocken — kommt es also ruckweise,
schalte es wieder aus.

### Lange Antworten brechen mittendrin ab.
Behoben; aktualisiere den Controller. Bricht eine lange Antwort weiterhin
früh ab, ist ein Support-Bundle mit dem Zeitpunkt die richtige Meldung.

### Ein langsamer Gesprächsagent kommt nie zum Antworten.
Der Controller wartet 30 Sekunden auf den Beginn der Antwort von Home
Assistant und beendet dann das Gespräch — ein Agent, der Werkzeuge aufruft,
kann das überschreiten. Ab Controller 2.26.0 (Early Access ab 2.26.0-ea.2)
erhöhst du **Reply wait (seconds)** in den Optionen des Add-ons, oder
`EM_TTS_WAIT_TIMEOUT` im Container, auf bis zu 120 ([#805](https://github.com/wilbowes/EchoMuse/issues/805)).

### Lange Antworten brechen mittendrin ab.
Behoben; aktualisiere den Controller. Bricht eine lange Antwort weiterhin
früh ab, ist ein Support-Bundle mit der Uhrzeit die richtige Meldung.
[#324](https://github.com/wilbowes/EchoMuse/issues/324).

### Kann ich ihn unterbrechen, während er spricht?
Ja — sag das Wakeword noch einmal. Aktiviere es unter **Config → Wake word →
Barge-in**, falls noch nicht geschehen.

### Kann er Timer?
Ja — frag danach, wie du es erwarten würdest, und er klingelt auf dem Echo
selbst.

Zum Stoppen drückst du die Aktionstaste, oder du sagst das Wakeword und danach
irgendetwas („Stopp", „sei still", in jeder Sprache). Das Wakeword pausiert
den Klingelton und zeigt den Lausch-Ring; sagst du vier Sekunden lang nichts,
klingelt es weiter. Jeder Echo, der dich hört, kann einen Timer stoppen, der
auf einem anderen klingelt. Ein Befehl, der über einen klingelnden Timer
gesprochen wird, stoppt den Timer und geht **nicht** an Home Assistant — sag
ihn also noch einmal, wenn es still ist.

Das ist Controller 2.26.0 (Early Access ab 2.26.0-ea.1). Davor ließ sich ein
klingelnder Timer nur mit einem englischen Stoppwort wie „stop" oder „cancel"
beenden.


---

## Geräte und Flotte

### Ein Firmware-Update ist gescheitert.
Behoben in `controller-v2.18.0` — **aktualisiere zuerst den Controller**, dann
noch einmal versuchen. Zwei Fehler steckten dahinter: Die Übertragung löschte
den Rückfall-Slot, bevor überhaupt etwas gesendet wurde, und eine einzige
Fehlermeldung deckte fünf verschiedene Ausgänge ab.

Auf einem älteren Controller half diese Umgehung: ein Gerät nach dem anderen
aktualisieren, mit dem Gerät nah am Access Point.

**Ein Gerät niemals mitten im Update vom Strom trennen.**

### Ein Gerät reagiert nach einem Update nicht mehr.
Gerät → **Updates** bietet einen Rückfall auf den vorherigen Slot an. Hilft
das nicht, ist ein Support-Bundle samt Zeitpunkt die richtige Meldung.

### Ich habe ein Gerät gelöscht und es lief weiter.
Behoben — aktualisiere den Controller. Ein gelöschtes Gerät wirft jetzt seine
Verbindung ab und kommt als ausstehend zurück.

### Ich habe ein Gerät neu hinzugefügt und sein Sprach-Port fehlt.
Gleiche Behebung, gleiche Antwort: Controller aktualisieren.

### Kann Home Assistant das Zuhören eines Geräts beenden oder sagen, ob sein Mikrofon stumm ist?
Ja, beides — über zwei getrennte Bedienelemente.

**Wake word** ist die Auswahl, die Home Assistant an jeden Sprachsatelliten
hängt. **No wake word** verhindert, dass das Gerät aufwacht; wählst du das
Wakeword, ist es wieder an (beide Auswahlfelder, auch **Wake word 2**). In
einer Automation nimmst du `select.select_option` mit `no_wake_word` oder dem
Namen des Wakewords. Die Wahl übersteht einen Neustart des Controllers. Das
Mikrofon bleibt an, also hören `start_conversation` und `ask_question`
weiterhin zu. Im Standardmodus [Zuhören](listening.md) hört der Echo sein
Wakeword weiterhin selbst, und der Controller schließt diese Sitzung sofort.
Bis das Schließen ankommt (meist ein Bruchteil einer Sekunde, nie mehr als 3
Sekunden) sendet der Echo, was auf das Wakeword folgt.

**Microphone Muted** (`binary_sensor`) ist die physische Stummtaste,
schreibgeschützt — denn nur die Taste kann wieder öffnen. Prüf ihn vor
`assist_satellite.ask_question`: ein stummes Gerät nimmt nichts auf, und HA
wartet ohne Zeitgrenze auf eine Antwort.

Die beiden sind unabhängig voneinander: die Taste ändert die
Wakeword-Einstellung nie. Das **Mute** des Media Players ist noch einmal etwas
anderes — es schaltet nur den Lautsprecher stumm.

### Mein Gerät hat seine Home-Assistant-Entitäts-IDs geändert.
Das passiert immer, wenn ein Gerät gelöscht und neu hinzugefügt wird — HA
schlüsselt Entitäten auf die Identität, und ein neu hinzugefügtes Gerät ist
ein neues. Die alten IDs lassen sich nicht mitnehmen. Benenne die Entitäten in
HA um, wenn du die alten Namen zurück brauchst.

### Einstellungen für ein Gerät oder für alle?
Die Konfiguration ist je Abschnitt zugeordnet. Ein Gerät folgt der Flotte in
jedem Abschnitt, den es nicht überschreibt — änderst du also die
Ring-Einstellungen eines Geräts, folgen sein Mikrofon und sein Wakeword
weiterhin den Flottenänderungen. **Gerät → Status → Config** sagt dir, was
gerade gilt.

### Zwei Geräte antworten beide, wenn ich das Wakeword sage.
Sollten sie nicht — die Arbitrierung wählt eines aus. **Config → Wake word →
Arbitration window** verbreitert das Fenster, in dem Geräte verglichen werden.
Wenn danach immer noch beide antworten, melde es.

Antwortet der falsche — etwa ein Echo quer durchs Haus statt der neben dir —:
Ab Controller 2.26.0 (Early Access ab 2.26.0-ea.2) antwortet der Echo, der
dich am lautesten gehört hat. Davor war es der, der dich zuerst gehört hatte
([#747](https://github.com/wilbowes/EchoMuse/issues/747)).

### Kann ich einen defekten Echo gegen einen neuen tauschen und seine Historie behalten?
Noch nicht — [#133](https://github.com/wilbowes/EchoMuse/issues/133).

### Das Gerät verbindet sich nach einem Neustart nicht wieder mit dem WLAN.
Hat dein Netzwerk keinen Internetzugang, hält Android es für schlecht und
tritt ihm nicht mehr automatisch bei. **Behoben für Geräte, die der aktuelle
Assistent eingerichtet hat**
([#317](https://github.com/wilbowes/EchoMuse/issues/317)). Ein davor
eingerichtetes Gerät kann weiterhin hineinlaufen; das auf einem Gerät im Feld
zu bereinigen ist
[#439](https://github.com/wilbowes/EchoMuse/issues/439).

### Mein Gerät hat keinen Helligkeitssensor.
Manche Dots haben einen Sensor aus zweiter Quelle verbaut, der einen anderen
Treiber bindet. Bekannt, und die Behebung ist auf unserer Hardware nicht
überprüfbar — [#90](https://github.com/wilbowes/EchoMuse/issues/90) — eine
Meldung von betroffener Hardware ist also wirklich nützlich.

---

## Privatsphäre

### Telefoniert Revoice nach Hause?
**Nein.** Keine Telemetrie, keine Analytics, keine Absturzberichte, kein
Installationszähler. Die Folge steht deutlich in
[configuration.md](configuration.md#was-dein-netzwerk-verlässt): Niemand,
auch nicht die Entwickelnden, weiß, wie viele Leute es benutzen.

### Was verlässt denn mein Netzwerk?
Eine Sache: Der Controller fragt einmal pro Stunde bei `api.github.com` nach,
welches die neueste Version ist, damit das Dashboard dir sagen kann, dass es
ein Update gibt. Firmware wird von GitHub geladen, wenn du dich für ein Update
entscheidest. Setze `update_check_interval` auf `0`, um auch das abzustellen.

### Wird mein Sprachton irgendwohin geschickt?
Standardmäßig erst nach dem Wakeword. Der Echo horcht selbst darauf und
schickt nichts, bis er es hört; danach geht, was du sagst, zu deinem
Controller und zu deinem Home Assistant, über dein LAN, bis du aufhörst zu
sprechen. Wohin er danach geht, entscheidet die Spracherkennung, die du in HA
eingerichtet hast — das ist deine Wahl, nicht unsere.

Ein Echo, der das Wakeword **auf dem Controller** erkennen lässt, sendet
stattdessen dauerhaft dorthin, und das Dashboard sagt, welche das tun. Siehe
[listening.md](listening.md).


### Kann ich ein Support-Bundle bedenkenlos an ein öffentliches Issue hängen?
Ja, das ist so entworfen. Es ist eine Positivliste: keine Transkripte, kein
gespeicherter Ton, keine WLAN-Namen, keine IP-Adressen, keine von dir
vergebenen Gerätebezeichnungen, keine Zugangsdaten, keine Dateipfade. Es ist
schlichtes JSON — [mach es lieber selbst auf](support-bundle.md), statt uns
zu glauben.

### Ist die Verbindung zwischen Gerät und Controller verschlüsselt?
Ja, sobald der Echo gekoppelt ist. Einen neuen Echo freizugeben koppelt ihn.
Einen Echo, der noch auf `plain ws` steht (Zeile „Verbindung" im
Status-Reiter), koppelst du, indem du seine Aktionstaste fünf Sekunden hältst
und die Kopplung im Dashboard freigibst; bei Firmware, die zu alt zum Fragen
ist, bietet der Status-Reiter stattdessen **Koppeln** an. **Die
ESPHome-Verbindung zu Home Assistant ist weiterhin unverschlüsselt**,
einschließlich Mikrofonton —
[#341](https://github.com/wilbowes/EchoMuse/issues/341).


---

## Hardware und Umfang

### Funktioniert das mit einem Echo Dot Gen 3 / Show / Studio?
Unterstützt wird heute nur der Echo Dot Gen 2 („biscuit"). An Portierungen aus
der Community wird gearbeitet: Echo Show 8
([#358](https://github.com/wilbowes/EchoMuse/pull/358)), Echo Show 5
([#36](https://github.com/wilbowes/EchoMuse/issues/36)) und Echo 2
([#687](https://github.com/wilbowes/EchoMuse/pull/687)), und @shortgame11 hat Revoice in einem Fork auf einem
Echo Dot Gen 3 am Laufen
([#527](https://github.com/wilbowes/EchoMuse/issues/527)).
Andere Boards sind willkommen — die Android-spezifische Fläche umfasst rund
zwanzig Aufrufstellen, ein neues Board ist also überwiegend ein Binding für
Mikrofon, Lautsprecher, LEDs und Tasten.


### Hängt es von Amazons Software ab?
Kaum, und das bleibt bewusst so. Es ist ein Linux-Dienst auf ALSA, i2c, evdev
und sysfs, der zufällig auf Android läuft, weil das nun mal auf der Kiste war.
Eine Änderung, die einen Amazon-Blob zurück in den Audiopfad setzt, geht in
die falsche Richtung — auch wenn sie besser klingt.

### Gibt es ein Video davon?
Ja — siehe [#193](https://github.com/wilbowes/EchoMuse/issues/193), dort
sammeln sich Aufnahmen aus der Community.

### Ich will helfen. Wo fange ich an?
Issues mit den Labels **`good first issue`** und **`ready`** haben einen
abgeschlossenen Entwurf. Alles mit `needs-design` oder `needs-decision` ist
noch nicht baureif, egal wie klein es aussieht — frag vorher nach, damit du
nichts schreibst, was wir dann ablehnen müssen.
