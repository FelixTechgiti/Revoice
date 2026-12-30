# Device firmware changelog

Release notes for the firmware binary, one section per version. The
heading is the version WITHOUT the `v` prefix, because that is what
`.github/workflows/cut-release.yml` matches when it builds the tag
annotation from this file — `## 2.15.0-fx.1` for the tag `v2.15.0-fx.1`.

Headings INSIDE an entry are `###` or deeper. A `## ` line starts a new
version section, and that is what the extractor stops at.

Newest first. Written for the person deciding whether to push this to a
device they rely on, so it says what changed, what to expect, and what is
required of them.

## 2.75.0-fx.1

### Taubheit wird als Rate gemessen, nicht als Stille

Die Prüfung „dieses Gerät hört das Netz nicht" schlug nur bei absoluter
Stille an. Ein Echo, das noch ein Rinnsal empfängt, galt damit als gesund —
auch bei 3 % dessen, was ein Rechner im selben Netz sieht, und in diesem
Zustand ist es für jedes Telefon im Haus unsichtbar.

Am 2026-09-24 gemessen, Vergleichsrechner auf derselben Funkzelle: 235
Pakete pro Minute beim gesunden Empfänger, 2 beim Echo. Faktor 117, und
jede Anzeige nannte das Gerät gesund.

Jetzt gibt es drei Ausgänge statt zwei — gehört, ausgehungert, still. Ein
Rinnsal bekommt einen längeren Blick als Stille, bevor es gemeldet wird.

**Das ändert nur, was im Protokoll steht.** Ein Taubheitsurteil schreibt
eine Zeile und verkürzt den Prüfabstand; es startet nichts neu und
unterbricht keine Wiedergabe. Wer keine solche Zeile im Protokoll hatte,
merkt von diesem Update nichts.

Der Schwellwert von 6 Paketen pro Minute ruht auf einem einzigen gemessenen
Netz. Falls ein sehr ruhiges Netz eine Warnung bekommt, die es nicht
verdient: Das ist die erwartete Richtung des Fehlers, und es kostet nichts
außer der Zeile.

## 2.74.0-fx.1

### Die Stummschaltung reitet auf der Anmeldung mit

**Ein stumm geschaltetes Echo las sich auf dem Controller nach jedem
Neuverbinden als nicht stumm.** Mikrofon tatsächlich tot, rote Tasten-LED,
Schalter in Home Assistant auf aus. Ausgelöst von jedem Controller-Neustart,
jedem Add-on-Update und jedem Verbindungsabriss.

Mute erreichte den Controller bisher nur als Änderung, und eine Änderung ist
für einen Controller unsichtbar, der bei ihr nicht dabei war. Die
Anmeldenachricht trägt den Zustand jetzt mit.

Am Gerät ändert sich sonst nichts: Die Stummschaltung bleibt Sache des
Geräts, bleibt über einen Neustart erhalten, und sie lässt sich weiterhin
**nicht** über das Netz aufheben. Das neue Feld wird nur gelesen; es gibt
keinen Weg, von außen stumm zu schalten oder stumm zu lassen, den es vorher
nicht gab.

**Braucht Controller 2.83.0-fx.1 oder neuer**, um gelesen zu werden. Ältere
Controller ignorieren das Feld, und dann bleibt alles, wie es war.

### Nichts weiter

Keine Änderung an Audio, Wakeword, LEDs, WLAN oder den Endpunkten. Wer die
Stummschaltung nicht aus Home Assistant bedient, kann dieses Update
auslassen.

## 2.73.0-fx.1

### Der Ring gehört wieder dir, auch wenn das Mikrofon aus ist

**Seit 2.71.0-fx.1 leuchtete bei stummem Mikrofon wieder der ganze Ring rot,
und nichts anderes kam dagegen an.** Das war nicht so gedacht: die rote
Mikrofontaste zeigt an, dass das Mikrofon aus ist, und der Ring bleibt frei —
für Home Assistant und für alles, was du sonst darauf zeigen lässt. Der grosse
Upstream-Sync hatte das umgedreht.

Jetzt wieder: stumm schalten färbt nur die Taste. Der Ring macht weiter, was
er gerade machte, und eine Farbe, die du über Home Assistant setzt, bleibt
auch im stummen Zustand stehen.

**Was du dafür aufgibst,** und das gehört dazu: ein Blick auf den Ring sagt
nicht mehr, ob das Mikrofon aus ist. Die Taste sagt es, und sie ist die
einzige Anzeige am Gerät, die keine Ringfarbe überschreiben kann. Wenn du
unsicher bist, sag das Wakeword — ein stummes Echo reagiert nicht.

Auf einem Echo mit FireOS 6 gehört die Tastenleuchte Amazons eigenem Treiber,
der beim Neustart vergisst, was war. Das Echo gleicht nach jedem Tastendruck
und bei jedem Start ab und entscheidet jede Abweichung zugunsten von „stumm".

## 2.72.0-fx.1

### Ein Echo ohne WLAN nimmt ein neues vom Handy entgegen

**Umgezogen, Router getauscht, WLAN-Namen geändert: das Echo bekommt das neue
Netz jetzt über Bluetooth aus der Home-Assistant-App, ohne Kabel und ohne
Neueinrichtung.** Name, Einstellungen und die Verbindung zum Controller
bleiben.

Die Aktionstaste sieben Sekunden halten. Auf einem Echo ohne Netz bietet es
dann zehn Minuten lang die WLAN-Einrichtung an — der Ring pulst langsam blau
statt orange — und ein kurzer Druck lässt das Handy herein. Auf einem Echo mit
Netz, aber ohne Controller, koppelt dieselbe Geste weiterhin.

Das braucht emOS 0.11.1-fx.1 auf dem Echo: ältere Stände starten die Firmware
gar nicht erst, wenn das WLAN fehlt. Die Anleitung steht unter "Give an Echo
new WiFi from your phone" in `docs/fixing-problems.md`.

Am echten Gerät verifiziert (Echo 15LE, iOS-App): ein gutes Netz wurde
übernommen und behalten, ein falsches Passwort gemeldet und zurückgedreht. Die
App zeigt nach einem Fehler weiter "Verbunden" — das ist ein Fehler in ihrem
Improv-Baustein, nicht in der Firmware.

### Der WLAN-Status kostet keinen Flash-Schreibvorgang mehr

**Jeder Statusbericht — alle 30 Sekunden — hat bisher eine Datei auf dem eMMC
angelegt und gelöscht.** Das `wpa_cli` von Android 5.1 legt seinen Socket
unter `/data` ab, und das Echo fragt es bei jedem Takt.

Gemessen an einem Dot 2 auf dem 64-Bit-emOS-Abbild: **60.000
Schreibanforderungen, 640 MB, in 5,3 Tagen.** Auf dem 32-Bit-Abbild mit
unserem eigenen `wpa_cli`, das `/tmp` benutzt, waren es 223. FireOS 5 hat
dieselbe Binärdatei. Verschleiß ist noch keiner messbar.

Status und Signalstärke sprechen jetzt direkt mit dem Supplicant, über eine
Adresse ohne Datei. `wpa_cli` bleibt für Suchläufe und Einstellungen, die
jemand selbst anstößt, und als Rückfalloption.

### Echo 2: das Licht zeigt wieder auf die Stimme

Der Echo 2 hat den Ring und die Mikrofone des Dot 2, aber seine LED 0 stand
auf ungeprüften 240 Grad, und der Mikrofonabstand fehlte — der Zeiger ging
daneben. Beides ist jetzt nachgemessen (225 Grad, Aktionstaste zwischen LED 7
und 8). Die festen Daten aller drei Boards stehen in `docs/boards.md`, und ein
Test fällt um, wenn Tabelle und Code auseinanderlaufen.

### Nicht geprüft

Der Zeiger des Echo 2 ist am Gerät nachgemessen, die neue WLAN-Einrichtung auf
einem Dot 2 gelaufen. Auf dem Dot 3 ist beides nicht gelaufen.

## 2.71.0-fx.1

### ⚠ Lies das zuerst: dieses Release wird von einem neuen Compiler gebaut

**Das Compiler-Image hat in diesem Stand Go 1.24.0 auf 1.27.5 gehoben.** Das
NDK und das Basis-Image sind unverändert, aber der Compiler selbst ist einer,
mit dem noch kein Binary auf echter Hardware gelaufen ist. CI übersetzt
dieses Image nie — es gibt also keinen Testlauf, der dir das abnimmt. Ein
abgedrifteter Compiler zeigt sich zuerst als ein Binary, das das Gerät nicht
ausführt.

**Was dich davor bewahrt, und warum du trotzdem danebenstehen solltest:** Die
Firmware liegt in zwei Slots. Beendet sich der Server dreimal hintereinander
in weniger als 15 Sekunden, legt `start_server.sh` den Symlink auf den alten
Slot zurück und startet damit — dein Echo kommt also mit 2.70.0-fx.1 wieder,
ohne dass du etwas tust. Läuft der neue Server einmal 15 Sekunden oder
länger, gilt der Start als gelungen und der Zähler fällt zurück.

Was dieser Schutz nicht abdeckt: ein Binary, das startet und sich danach
falsch verhält. **Aktualisiere ein Echo zuerst, nicht alle**, und lass es
einen Tag laufen, bevor der Rest folgt.

### Das Echo hört besser, und es kostet weniger

- **Zwei Wakewords pro Echo** (#112). Das zweite wird im Dashboard gewählt und
  landet beim nächsten Verbinden auf dem Gerät.
- **Die Aufnahme liest eine Periode hinter dem Hardware-Zeiger.** Vorher las
  sie am Zeiger und bekam Audio, das die DMA noch nicht geschrieben hatte —
  ohne Fehlermeldung. Darauf standen ein halbes Dutzend Korrekturstufen, die
  jetzt nichts mehr auszugleichen haben.
- **Das Melspektrogramm läuft nativ auf pffft statt in ONNX Runtime**, für das
  eine Modell 29-mal billiger; bei jedem Laden gegen das installierte Modell
  geprüft, und bei Abweichung bleibt ORT zuständig und sagt warum.
- **Eine private Sitzung beginnt am Ende des Wakeworts** (#1173), nicht davor.
- **Das Mikrofon öffnet seine ALSA-Aufnahme neu, wenn sie endet.** Vorher
  blieb das Echo danach endgültig taub.
- **Während einer Antwort hören mehrere Mikrofone mit** (Dot 3: alle drei), so
  dass Dazwischenreden auch dann erkannt wird, wenn die Strahlrichtung nicht
  stimmt.

### Klang

- **Der Dot 3 bekommt sein eigenes Voicing**, mit Schutz aus den gemessenen
  Werten seines Treibers, und einen Lautstärkeboden bei −50 dB.
- **Der Radar zischt im Leerlauf nicht mehr**: der Verstärker geht nach fünf
  Sekunden Stille wieder auf stumm (#1153). Sein Lautstärkeboden liegt
  ebenfalls bei −50 dB (#1157).
- **Die Echounterdrückung rechnet auf pffft mit NEON**, mit 80-ms-Frame und
  80-ms-Tail und einem Filter je Mikrofon; die Hardware-Referenz wird gegen
  Aliasing gefiltert, damit auch Stereo einrastet (#273).

### Ring und Bedienung

- **Der Ring zeigt zur Stimme**, auf beiden Dots, statt zum gerade benutzten
  Mikrofon.
- **Identify hat eine eigene Ring-Ebene** mit eigener Nachricht und
  Capability.
- **Dot 3: die Stummschaltung folgt dem Hardware-Latch**, so dass zwei schnelle
  Tastendrücke Ring und Tastenlicht nicht mehr auseinanderlaufen lassen.
- **„Config applied" nennt die Einstellungen, die sich geändert haben**
  (#1334).

### Streaming

- **Sendspin liest den 13-Byte-Kopf der Spezifikation immer.** Die alte
  Schätzung las bei einem Vorlauf ab 16,78 Sekunden das oberste Byte von
  `send_ahead` mit und machte aus Opus Rauschen (#1377).
- **Der Client sendet nur noch die Formen der Spezifikation.** Music Assistant
  vor 2.10.7 wird damit nicht mehr unterstützt.
- **Turn-Audio geht als Opus nach oben**, mit dem Sprachwert, den das Echo
  selbst vergeben hat.

### Sicherheit

- **Eine CA-Datei, die sich nicht verwenden lässt, schliesst die Verbindung**,
  statt auf unverschlüsselt zurückzufallen.
- **SSH auf emOS** lässt sich pro Echo einschalten; `tinysshd` startet die
  init, nicht die Firmware, also ist es auch dann erreichbar, wenn der Server
  nicht hochkommt.

### Nicht geprüft

Dieses Release ist **ohne UAT-Lauf** geschnitten. Es gibt keinen Bericht unter
`docs/uat-results/` dafür, und keines der oben genannten Geräteverhalten ist
auf echter Hardware nachgemessen worden. Was geprüft ist: die gesamte
Go-Testsuite, `go vet`, der Build mit dem gepinnten Compiler und die
emOS-Checks, alle in CI.

## 2.70.0-fx.1

### Spotify Connect kann wieder in der Liste auftauchen

Dein Echo stand dauerhaft in der AirPlay-Liste und in keiner Spotify-Liste.
Der Grund lag nicht bei Spotify, sondern bei uns.

Damit das Gerät auffindbar bleibt, auch wenn es Anfragen aus dem Netz nicht
mehr hört, merkt sich die Firmware die Ankündigungen ihrer eigenen Dienste und
schickt sie alle 45 Sekunden erneut. Dieser Speicher fasste **acht** Pakete —
und shairport-sync allein kündigt zwei Dienste an und füllte alle acht Plätze.

Schlimmer: Ist der Speicher voll, verdrängt ein neues Paket nur dann eines,
wenn es **mehr** Einträge mitbringt. librespots Ankündigung ist schlanker als
die von AirPlay. Sie wurde also nicht knapp verdrängt, sondern bei jeder
Runde abgelehnt, solange das Gerät lief.

Der Speicher fasst jetzt 32. Das ist gefahrlos, seit v2.67.0-fx.1 nur noch
Pakete vom Gerät selbst hineinkommen — fremder Netzverkehr kann ihn nicht mehr
füllen, und damit wird er nie mehr voll.

**Was du merkst:** Dein Echo kann wieder in der Spotify-App erscheinen. Dass es
erscheint, ist damit nicht garantiert — siehe unten.

### Und ein Zähler, der niemand war

Die Firmware hat die Ablehnungen die ganze Zeit mitgezählt und niemandem
gesagt. In der stündlichen Logzeile stand nur „8 record set(s)" — also genau
die Zahl, die nach einem gesunden Speicher aussieht, während in Wahrheit die
Obergrenze erreicht war. Die Zeile nennt jetzt auch gesehen, gespeichert,
abgelehnt und zurückgesetzt.

### Was das NICHT behebt

Ob librespots Ankündigung überhaupt bis zu diesem Speicher kommt, ist noch
offen: Eine Messung zählte nach einem librespot-Neustart ein eigenes Paket, nach
einem shairport-Neustart drei. Im Quelltext von libmdns 0.10.1 kündigt
librespot bei jeder Registrierung an, und es hält Port 5353 — die Lücke ist
also unerklärt. Diese Fassung räumt eine von zwei möglichen Ursachen weg; die
neue Zeile mit `refused=` wird zeigen, ob es die einzige war.

Ebenfalls offen bleibt #76: libmdns verwirft ein ganzes Anfragepaket, sobald
darin ein Fragetyp vorkommt, den es nicht kennt — ein iPhone im Netz genügt.

`in CI verifiziert`: `go test`, `go vet` für ARM und `gofmt` sind grün. Mit dem
alten Wert 8 fallen beide neuen Tests. Auf Hardware ist nichts gemessen.
Siehe #386.

## 2.69.0-fx.1

### AirPlay fängt deutlich schneller an zu spielen

Bisher vergingen zwischen dem Druck auf Play und dem ersten Ton rund zwei
Sekunden. Das war kein Messfehler und auch nichts, was am Netz lag: Es ist die
Vorlaufzeit, die das sendende Gerät vorgibt, und das Echo hat sie vollständig
übernommen.

Ab dieser Fassung gibt das Echo 1,2 Sekunden davon zurück. Es bleiben 0,8
Sekunden — genug, damit ein verlorenes Paket noch mehrfach nachgefordert
werden kann, bevor es gebraucht wird; diese Grenze stammt aus den
Nachforder-Zeiten von shairport-sync selbst und ist nicht geschätzt.

**Was du merkst:** Play reagiert schneller, Pause ebenso, und der Abstand
zwischen Tippen und Ton fühlt sich an wie bei einem gekauften AirPlay-2-
Lautsprecher.

**Was das kostet, und das steht hier, weil es dich betreffen kann:** Der
Puffer gegen WLAN-Aussetzer ist jetzt kürzer. Wenn das Echo weit vom Router
steht oder das Band stark belegt ist, können Aussetzer hörbar werden, die
vorher der große Puffer verschluckt hat. Das ist auf echter Hardware **nicht
gemessen** — falls es bei dir aussetzt, sag Bescheid: der richtige nächste
Schritt ist dann ein größerer Wert, nicht die Rückkehr zu zwei Sekunden.

### Warum es überhaupt zwei Sekunden waren

shairport-sync bekommt zwei Angaben: wie viel Ton das Gerät hinter ihm
zwischenspeichert, und wie viel von der Vorlaufzeit es zurückgeben soll. Diese
Firmware hat bisher nur die zweite geschrieben — mit dem Wert der ersten. Für
den Klang war das richtig, aber damit blieb die erste Angabe auf dem Standard
des Ausgabe-Backends, 1,0 Sekunden gegen tatsächlich 0,171. Und genau diese
Angabe begrenzt, wie viel Vorlaufzeit überhaupt zurückgegeben werden darf:
shairport-sync verwirft stillschweigend alles darüber und nimmt wieder die
volle Vorlaufzeit. Beide Angaben stehen jetzt getrennt in der Konfiguration.

Gelesen im Quelltext von shairport-sync 4.3.7, der hier gebaut wird — `in CI
verifiziert`: `go test`, `go vet` für ARM und `gofmt` sind grün, auf Hardware
ist davon nichts gemessen. Siehe #389.
## 2.68.0-fx.1

### Pause an AirPlay hält jetzt wirklich an

Bisher hat dein Echo nach dem Pausieren noch sekundenlang weitergespielt.
Der Grund: shairport-sync hört beim Pausieren einfach auf, Audio zu
schicken — ein Ende-Signal gibt es auf diesem Weg nicht. Was schon im
Puffer des Geräts lag, lief also in aller Ruhe zu Ende.

shairport sagt durchaus Bescheid, über denselben Metadaten-Kanal, über den
auch der Lautstärkeregler kommt. Nur hat das niemand gelesen. Jetzt wird
beim Pausieren und beim Stoppen der gepufferte Ton verworfen.

### Zwei Dinge, die dabei herauskamen

**Die Metadaten wurden auf den meisten Geräten gar nicht erst angefordert.**
Sie hingen an der Einstellung „AirPlay-Lautstärke ändert die
Gerätelautstärke", und die ist standardmäßig aus. Pausieren ist keine
Geschmacksfrage, also werden die Metadaten jetzt immer angefordert, sobald
AirPlay läuft.

**Und selbst dann wären die Pausemeldungen verworfen worden.** Der Parser
hat jedes Metadaten-Element ohne Nutzlast weggeworfen — und genau das sind
die Transportmeldungen: sie bestehen nur aus ihrem Code. Richtig, solange
nur die Lautstärke gelesen wurde; falsch ab dem Moment, in dem etwas
anderes dazukam.

### Nebeneffekt, den du merken wirst

Das Umschalten der Lautstärke-Einstellung startet den AirPlay-Empfänger
nicht mehr neu. Vorher hat es das getan — mitten in einer laufenden
Wiedergabe — um eine Konfigurationsdatei zu schreiben, die sich gar nicht
geändert hätte.

### Was das NICHT behebt

Die Verzögerung, bis nach dem Play-Druck der erste Ton kommt. AirPlay 2
bringt im gepufferten Modus rund zwei Sekunden von sich aus mit; das ist
Apples Design. Was unsere Kette obendrauf legt, ist bisher nur
konfiguriert und nicht gemessen.

### Verifikation

In CI verifiziert (`go test`, `gofmt`, `go vet` für ARM mit `-tags server`).
Die Tests wurden gegengeprüft, indem die Änderung zurückgedreht wurde — drei
fallen dann um. Am echten Gerät **nicht verifiziert**: das zeigt sich erst,
wenn jemand Pause drückt.
## 2.67.0-fx.1

### Dein Echo startet AirPlay und Spotify nicht mehr alle elf Minuten neu

Das Gerät hat sich bisher mehrmals pro Stunde selbst repariert, und die
Reparatur war ein Neustart beider Empfänger. Auf Studio waren das an einem
Tag **21 Reparaturen und 45 Neustarts von shairport-sync**. Jeder davon
beendet eine laufende AirPlay-Wiedergabe und nimmt das Gerät für rund vier
Sekunden aus jeder Geräteliste.

Diese Reparatur hat nie etwas repariert. Sie hat sich nur selbst bestätigt:
Der Test, der entscheidet ob das Echo das Netz noch hört, hat die Pakete am
Zähler einer Firewall-Regel gezählt — und diese Regel zählt auch die
Ankündigungen, die das Echo **selbst** verschickt. Ein Neustart der
Empfänger erzeugt genau solche Ankündigungen. Der Test hat also sein eigenes
Echo gehört und daraus geschlossen, dass die Reparatur gewirkt hat.

Nachgemessen am Gerät, mit nach Absender getrennten Zählern: in 22 Minuten
kam **kein einziges** Paket von einem anderen Rechner an, während die
Reparatur zweimal „hört das Netz wieder" meldete — über genau die zwei
Pakete, die das Echo Sekunden vorher selbst gesendet hatte.

Auch das rätselhafte Elf-Minuten-Muster löst sich damit auf: es war die
Rechnung des Tests selbst (zweimal fünf Minuten bis zur Diagnose, eine
Minute bis zur nächsten Messung), nicht irgendetwas im Netz.

### Was sich sonst ändert

Der Test misst jetzt an der richtigen Stelle — am mDNS-Socket, der ohnehin
offen ist und Absender ohnehin unterscheiden muss. Er meldet weiterhin im
Protokoll, wenn das Gerät nichts mehr hört, und **unternimmt nichts mehr
dagegen**. Dass dein Echo trotzdem in den AirPlay- und Spotify-Listen
auftaucht, erledigt seit 2.65.0-fx.1 die regelmäßige Selbstankündigung.

Die zweite Reparatur bleibt unverändert: Wenn die Gruppenmitgliedschaft
wirklich verloren geht, startet das Gerät die Empfänger weiterhin neu. Dafür
gibt es einen belegten Mechanismus.

### Verifikation

In CI verifiziert (`go test`, `go vet` für ARM mit `-tags server`, `gofmt`).
Die Fehlanalyse selbst ist am echten Gerät verifiziert, über zwei
aufeinanderfolgende Reparaturen mit nach Absender getrennten Zählern.
Dass dadurch weniger Neustarts passieren, ist **nicht verifiziert** — das
zeigt sich erst im Betrieb.

## 2.66.0-fx.1

### Nur eine Diagnose-Möglichkeit, nichts was du merkst

Diese Fassung ändert am Verhalten des Echos nichts. Sie macht es möglich,
den AirPlay-Empfänger auf dem Gerät ausführlicher protokollieren zu lassen —
abgeschaltet, solange niemand es ausdrücklich einschaltet.

**Warum das gebraucht wird:** Eine AirPlay-2-Wiedergabe bricht auf einem
Testgerät nach wenigen Sekunden ab, während das Telefon weiter glaubt, es
spiele. Am Gerät gemessen: die Verbindung stand 63 Sekunden, Ton kam 1,4
Sekunden lang. Warum der Empfänger abbricht, sagt nur er selbst, und dafür
muss er mehr erzählen als sonst.

**Zu tun ist nichts**, und es ist auch nichts eingeschaltet. Wer nichts von
AirPlay-2-Abbrüchen merkt, kann dieses Update überspringen.

## 2.65.0-fx.1

### Der Echo meldet sich jetzt von selbst, statt auf eine Frage zu warten

**Die beiden Reparaturen aus 2.63.1-fx.1 und 2.64.0-fx.1 haben es nicht
behoben**, und die Release-Notizen beider Fassungen haben behauptet, sie täten
es. Das war falsch. Wer den Echo danach weiterhin nur zeitweise in der
AirPlay-Liste gesehen hat, hat nichts verkehrt gemacht.

Was tatsächlich passiert: Der Echo hört phasenweise auf, Gruppennachrichten
anzunehmen — zwanzig Sekunden nichts, dann wieder ein paar Sekunden lang alles.
Woran das liegt, ist weiterhin offen. Alles, was das Gerät selbst darüber
anzeigt, sieht die ganze Zeit gesund aus, und beide bisherigen Erklärungen
haben sich bei der zweiten Messung nicht bestätigt.

**Senden funktioniert durchgehend**, auch während nichts ankommt. Genau das
nutzt diese Fassung. Bisher hat der Echo gewartet, bis ihn jemand fragt, und
dann geantwortet — wer nicht hört, antwortet nie. Ab jetzt sagt er alle 45
Sekunden von sich aus, wer er ist und was er kann. Telefone und Rechner merken
sich das zwei Minuten lang, also steht der Eintrag durchgehend da, auch während
der Echo gerade taub ist.

Er erfindet dabei nichts: Er hört mit, was seine eigenen beiden Dienste beim
Start über sich selbst ansagen — das läuft geräteintern und hängt nicht am Funk
— und schickt genau diese Ansage später noch einmal.

**Zu tun ist nichts.** Nach dem Update sollte der Echo dauerhaft in der
Spotify-App und in der AirPlay-Liste stehen, auch während er nichts hört.

### Was diese Fassung nicht behebt

Die Ursache. Ein Echo, der nichts hört, bekommt auch sonst nichts vom Netz mit,
und ein Gerät, das ihn zum allerersten Mal sucht und noch nichts von ihm
gespeichert hat, muss abwarten, bis die nächste Ansage kommt — höchstens 45
Sekunden. Was der Empfang macht, wird weiter gemessen.

### In Apple Home taucht der Echo weiterhin nicht auf

Das ist kein Fehler dieser Fassung und auch keiner der vorigen. Der
AirPlay-Empfänger auf dem Echo spricht AirPlay, aber kein HomeKit, und Apple
Home listet nur HomeKit-Geräte. Der Echo gehört in die AirPlay-Auswahl
(Kontrollzentrum, Lautsprechersymbol), nicht in die Home-App.

## 2.64.0-fx.1

### Jetzt bleibt der Echo wirklich in den Spotify- und AirPlay-Listen stehen

**Die Reparatur aus 2.63.1-fx.1 war die falsche.** Sie hat nichts kaputt
gemacht und sie hat auch nichts geholfen. Wer 2.63.1-fx.1 aufgespielt hat und
den Echo weiterhin nicht gefunden hat, hat alles richtig gemacht — diese
Fassung ist die, die es behebt.

Der Echo hörte nach einer Weile auf, Gruppennachrichten anzunehmen. Dass er zu
der Gruppe gehört, über die Telefone ihn finden, stand im System weiterhin
richtig da; angenommen wurden die Nachrichten trotzdem nicht mehr. Es lag also
nicht am Router, und die vorige Fassung hat genau dort gesucht.

Die WLAN-Hardware führt eine eigene kleine Liste der Gruppen, auf die sie
hören soll, und diese Liste wird irgendwann stillschweigend leer, ohne dass
sich im System etwas ändert. Deshalb sah jede Anzeige gesund aus. Der Echo
lässt jetzt die Gruppen einfach alle durch und prüft alle dreißig Sekunden
nach, dass das noch so ist.

**Zu tun ist nichts.** Nach dem Update sollte der Echo dauerhaft in der
Spotify-App und in der AirPlay-Liste stehen.

### Was das kostet

Der Echo nimmt jetzt auch Gruppennachrichten an, die ihn nichts angehen. In
einem Heimnetz sind das ein paar pro Sekunde, und das fällt neben allem
anderen, was das Gerät ohnehin tut, nicht auf. In einem sehr belebten Netz
wäre es messbar. Die gemessene Alternative ist, dass Spotify Connect und
AirPlay gar nicht gehen.

Die Durchlassregel wird nur gesetzt, solange einer der beiden Dienste
eingeschaltet ist. Wer beide aus hat, zahlt nichts.

### Was gemessen wurde

Am Gerät, am 12.10.2026: über zwanzig Sekunden kam kein einziges Paket an,
während sechs andere Geräte im selben Netz dieselbe Anfrage beantworteten.
Nach dem Umlegen der Durchlassregel kamen nach zwei Sekunden wieder welche an,
und beide Dienste waren sofort sichtbar und erreichbar — ohne dass sonst etwas
angefasst wurde.

Offen bleibt, was die Liste in der Hardware überhaupt leer werden lässt, und
ob die Durchlassregel über Tage hält. Beides steht in #367.

## 2.63.1-fx.1

### Der Echo bleibt in den Spotify- und AirPlay-Listen stehen

**Bisher verschwand er nach wenigen Minuten aus beiden Listen und kam von
selbst nie zurück.** Nur ein Neustart beider Dienste holte ihn wieder, und
auch der hielt nur ein paar Minuten. Das ist der Grund, aus dem Spotify
Connect und AirPlay 2 auf diesem Gerät praktisch unbenutzbar waren, obwohl
beide liefen und alle Anzeigen im Dashboard gesund aussahen.

Der Echo muss dem Netz regelmäßig sagen, dass er noch zu der Gruppe gehört,
über die Telefone und Rechner ihn finden. Das tat er bisher genau einmal beim
Einschalten. Vergisst der Router oder Access Point diesen Eintrag — was nach
gut vier Minuten passiert —, hört er auf, dem Echo diese Nachrichten
zuzustellen. Und die eine Nachfrage, die den Eintrag erneuern würde, gehört
selbst zu genau der Sorte, die dann nicht mehr ankommt. Der Zustand kann sich
also nicht mehr von allein lösen.

Diese Firmware meldet sich jetzt alle zwei Minuten von selbst. Das kostet zwei
sehr kleine Pakete und nichts weiter.

**Zu tun ist nichts.** Nach dem Update sollte der Echo dauerhaft in der
Spotify-App und in der AirPlay-Liste stehen. Falls er doch wieder verschwindet,
ist das ein neuer Befund und gehört in ein Issue — mit der Angabe, wie lange er
nach dem Neustart sichtbar war.

### Was dabei sonst noch gemessen wurde

Am echten Gerät geprüft: ohne diese Meldung kam beim Echo überhaupt keine
Gruppennachricht mehr an — null Pakete, während sechs andere Geräte im selben
Netz auf dieselbe Anfrage antworteten. Nach einer einzigen von Hand
geschickten Meldung war der Empfang neun Sekunden später zurück, und beide
Dienste waren wieder sichtbar und erreichbar.

Die beiden bisherigen Selbstheilungen bleiben als Rückfallebene erhalten. Sie
starten die Dienste neu und unterbrechen damit, was gerade läuft; sie sollten
jetzt kaum noch auslösen.

### Warum die Nummer 2.63.0-fx.1 fehlt

Sie wurde angelegt und nie veröffentlicht. Der Release-Workflow prüft die Form
des Tags, bevor dessen Name in eine Shell gerät, und diese Prüfung zählte die
erlaubten Zusätze einzeln auf — ohne den Zusatz, den jede Fassung dieses Forks
trägt. Der Lauf brach nach acht Sekunden ab, mit dem Tag bereits angelegt. Ein
Tag lässt sich nicht mehr verschieben, sobald ein Workflow auf ihm gelaufen
ist, also bekommt derselbe Inhalt hier die nächste Nummer. Inhaltlich ist
nichts anders.

## 2.62.0-fx.1

### Der Lautsprecher kommt von selbst zurück, wenn er aus den Listen verschwindet

**Das ist die Fortsetzung von 2.61.0-fx.1, und dort war die Reparatur eingebaut
und konnte nicht auslösen.**

Das Gerät verliert nach einer Weile die Fähigkeit, Gruppennachrichten im Netz zu
empfangen — und ohne die findet es kein Telefon mehr, weder für AirPlay noch für
Spotify. Die eingebaute Selbsthilfe merkt das daran, dass nichts mehr ankommt.
Nur zählte sie dafür jedes eingehende Paket auf diesem Kanal mit, auch solche,
die direkt an das Gerät gerichtet sind. Davon kommen ein, zwei pro Minute an,
und das reichte, damit sie das Gerät für gesund hielt.

Gemessen am 22.09.2026: neun Pakete in knapp sechs Minuten, während das Gerät
auf keine einzige Anfrage antwortete und vierzehn andere Geräte im Netz jede
beantworteten. In einer Stunde Taubheit hat die Reparatur kein einziges Mal
angeschlagen.

Jetzt wird nur noch gezählt, was tatsächlich fehlt. Merkt das Gerät, dass seit
einigen Minuten nichts mehr ankommt, meldet es sich neu an — und ist danach
wieder auffindbar.

**Während Musik läuft, passiert das nicht.** Eine laufende Wiedergabe ist von dem
Fehler nicht betroffen, und die Reparatur würde sie unterbrechen.

### Die Angabe zur AirPlay-Fassung stimmt jetzt

Im Zustands-Reiter stand, welche Fassung die *Einstellung* auswählt — nicht
welche tatsächlich läuft. Die beiden können auseinanderliegen, weil ein Wechsel
erst beim nächsten Neustart des Empfängers greift. Auf einem Gerät, das
nachweislich AirPlay 2 fuhr, stand dort „klassisches AirPlay".

Das war mehr als ein falsches Wort: Es war die einzige Stelle, an der man es
hätte ablesen können, und sie widersprach dem, was das Gerät im Netz ankündigte.

Jetzt beschreibt die Anzeige die laufende Fassung. Liegt die Einstellung
daneben, steht das ausdrücklich dabei — mit dem Hinweis, dass sie beim nächsten
Neustart des Empfängers greift.

### Eine Regel aus 2.61.0-fx.1 war wirkungslos ausgeliefert

Die Regel, mit der das Gerät die Nachfragen des Routers beantworten darf, wurde
in der vorigen Fassung zwar mitgeliefert, aber nie gesetzt. Sie stand auf der
falschen von zwei Listen. Auf keinem Gerät war sie in Kraft.

Das ist jetzt behoben. Ob sie den Fehler oben ganz verhindert, ist weiterhin
offen — auf dem Router, an dem gemessen wurde, kommen diese Nachfragen selten.
Die Reparatur greift so oder so.

## 2.61.0-fx.1

### AirPlay 2 kann eine Verbindung endlich annehmen

**Wer AirPlay 2 benutzt, braucht dieses Update — vorher konnte es nicht
funktionieren.** Bisher sah es so aus: Der Lautsprecher erscheint in der Liste,
man tippt ihn an, es passiert nichts, und kurz darauf ist er verschwunden.

Dahinter steckten mehrere getrennte Fehler. Zwei davon sind hier behoben, ein
dritter in `endpoints-v1.20.0`.

Für jede AirPlay-2-Sitzung öffnet der Empfänger zusätzliche Verbindungen und
nennt dem Telefon, unter welchen Nummern es ihn erreicht. Diese Nummern wählte
bisher das Betriebssystem frei — und damit konnte die Firewall des Geräts sie
nicht kennen. Das Telefon rief also an einer Tür an, die niemand geöffnet
hatte. Jetzt stammen sie aus einem festen Bereich, den die Firewall benennt.

Dazu kommt die andere Hälfte der mDNS-Regel aus emOS 0.9.0-fx.1: Anfragen aus
dem Netz erreichen das Gerät jetzt überhaupt erst. Die beiden Updates gehören
zusammen; einzeln bringt keines den vollen Nutzen.

### Der Lautsprecher verschwindet nicht mehr nach ein paar Minuten

**Das betrifft Spotify Connect genauso wie AirPlay.** Wer kennt, dass das Gerät
erst da ist, dann weg, und nach einem Neustart wieder da — das ist dieser
Fehler.

Der Router merkt sich, welche Geräte Gruppennachrichten hören wollen, und fragt
das regelmäßig nach. Diese Nachfrage ist selbst eine Gruppennachricht. Hat der
Router einmal aufgehört, das Gerät zu beliefern, kommt ausgerechnet die eine
Frage nicht mehr an, die alles wieder in Gang setzen würde. Der Zustand hält
sich dann selbst am Leben, bis irgendetwas neu startet — weshalb ein Neustart
immer geholfen hat.

Die Firmware erkennt das jetzt daran, dass tatsächlich nichts mehr ankommt, und
meldet sich von sich aus neu an. Gemessen: vor der Neuanmeldung null Pakete in
zwanzig Sekunden, danach 579.

**Während Musik läuft, passiert das nicht.** Eine laufende Wiedergabe ist von
dem Fehler gar nicht betroffen, und die Reparatur würde sie unterbrechen — sie
wartet, bis die Musik zu Ende ist.

Dazu darf das Gerät jetzt die Nachfragen des Routers überhaupt beantworten;
bisher verwarf die Firewall sie. Ob das den Fehler ganz verhindert, ist offen —
auf dem Router, an dem gemessen wurde, kommen diese Nachfragen selten. Die
Reparatur oben greift so oder so.

### Die AirPlay-Uhr überlebt jetzt einen Neustart ihres Taktgebers

**Das erklärt AirPlay-2-Sitzungen, die ohne erkennbaren Grund nicht zustande
kamen, obwohl vorher alles lief.** AirPlay 2 braucht einen zweiten Dienst, der
die Uhrzeit vorgibt. Startete dieser Dienst aus irgendeinem Grund neu, las der
Empfänger danach eine Uhr weiter, die niemand mehr stellte — und konnte das
nicht bemerken, weil ein stehengebliebener Wert sich für ihn wie ein besonders
stabiler liest.

Gefunden hat man das nur zufällig; gemeldet wurde es an keiner Stelle. Ab dieser
Fassung wird der Empfänger mit seinem Taktgeber zusammen neu gestartet.

### Was zusätzlich nötig ist

Die passenden Endpunkt-Programme kommen mit `endpoints-v1.20.0`. Darin steckt
der dritte Fehler: Das Gerät kündigte sich als AirPlay-2-Empfänger an und
gleichzeitig, auf dem Dienst, der die Musik überträgt, als AirPlay 1 — mit
widersprüchlichen Angaben darüber, was es kann. Am Netz gemessen und behoben.

Ob damit alles zusammen reicht, ist noch nicht an einem Gerät nachgewiesen; die
drei Fehler sind einzeln belegt, ihr Zusammenspiel nicht. Wer das Update
einspielt und AirPlay 2 ausprobiert, liefert genau den fehlenden Beleg.

## 2.60.0-fx.1

### Spotify Connect und AirPlay erscheinen wieder

**Nur für emOS-Geräte.** Auf FireOS war beides nie betroffen.

Ein emOS-Gerät war in Spotify und in AirPlay schlicht nicht zu sehen. Das
Merkwürdige daran: Von innen sah alles gesund aus. Die Dienste liefen, hatten
ihre Netzwerkanschlüsse offen, waren der richtigen Multicast-Gruppe
beigetreten und beantworteten sogar Anfragen, die man ihnen direkt schickte.
Nur *melden* taten sie sich nie — und ohne diese Meldung findet sie kein
Telefon und kein Lautsprecher-Menü.

Der Grund liegt unter beiden Programmen: Sie fragen das System, welche
Netzwerkschnittstellen es gibt, und bekommen unter emOS keine brauchbare
Antwort. Ein Dienst, der nicht weiß, auf welchem Weg er erreichbar ist, meldet
sich gar nicht erst — still, ohne Fehlermeldung, mit einwandfrei aussehenden
Anschlüssen.

Am 22.09.2026 gemessen: Auf eine AirPlay-Anfrage im Netz antworteten zwanzig
Geräte, das Echo nicht. Mit der Angabe, welche Schnittstelle es benutzen soll,
war es binnen Sekunden da.

Ab dieser Fassung sagt die Firmware beiden Diensten, auf welcher Schnittstelle
sie antworten sollen. Sie muss sie nicht mehr selbst suchen.

### Was du merkst

- **Der Dot taucht in Spotify Connect und in AirPlay auf** — als Ausgabegerät
  im Telefon, im Spotify-Menü und auf dem Mac.
- **AirPlay 2 bleibt vorerst aus** auf Geräten mit FireOS 6: Dessen Empfänger
  startet dort aus einem anderen Grund nicht und wird getrennt behoben. Das
  klassische AirPlay funktioniert.
- Auf FireOS ändert sich nichts.

## 2.59.0-fx.1

### Die Prüfung der Namensauflösung fiel manchmal ganz aus

**Nur für emOS-Geräte, weiterhin eine Diagnose.**

Das Gerät prüft, ob es die Bibliothek für die Namensauflösung benutzen kann,
und meldet das Ergebnis. Diese Prüfung wird von drei Stellen aus angestoßen —
Spotify, AirPlay und dessen Zeitgeber — und sie einigen sich darauf, sie nur
einmal zu machen.

Die Einigung fand aber statt, **bevor** gemessen wurde. Kam eine Stelle zuerst
an, die gar nichts prüfen konnte, hakte sie die Sache ab, und die Stelle, die
es gekonnt hätte, kam nie dran. Das Gerät meldete dann „keine Auskunft" über
eine Bibliothek, die auf dieselbe Frage kurz zuvor geantwortet hatte.

Ab jetzt zählt das Urteil für ein bestimmtes Programm, und wer nichts prüfen
kann, hakt auch nichts ab.

Zusätzlich steht im Bericht, **welches** Programm geprüft wurde. Ohne das
sahen „geprüft und schwieg" und „konnte nichts prüfen" gleich aus.

## 2.58.0-fx.1

### Eine ausgetauschte Namensauflösung wurde nicht neu geprüft

**Nur für emOS-Geräte, weiterhin eine Diagnose.**

Das Gerät prüft seit 2.55.0-fx.1, ob es die Bibliothek für die
Namensauflösung laden und benutzen kann. Diese Prüfung lief bei jeder
*Zustandsänderung* — und „die Datei liegt da" blieb dieselbe Aussage, auch
wenn der Controller inzwischen eine **andere** Datei dorthin geschrieben
hatte.

Genau das ist aber der Normalfall: Der Controller tauscht die Bibliothek im
laufenden Betrieb aus. Das Ergebnis war ein Urteil, das nicht falsch war,
sondern veraltet — und wie eine Aussage über den gerade installierten Stand
aussah. Das ist die unangenehmere Sorte.

Die Prüfung läuft jetzt auch, wenn sich die Datei ändert.

**Was weiterhin offen ist:** warum Spotify und AirPlay auf emOS keine Namen
auflösen. Diese Fassung sorgt dafür, dass die Antwort im Protokoll den
aktuellen Stand beschreibt.

## 2.57.0-fx.1

### Das Gerät prüft jetzt, ob die Namensauflösung wirklich auflöst

**Nur für emOS-Geräte, weiterhin eine Diagnose.** Sie repariert Spotify und
AirPlay nicht — sie sagt, woran es liegt.

Die Prüfung aus 2.56.0-fx.1 beantwortete, ob das Gerät die Bibliothek laden
kann. Auf einem echten Gerät gemessen lautet die Antwort: **ja, sie wird
geladen.** Und Spotify scheitert trotzdem, mit unveränderter Meldung.

Damit ist die nächste Frage, was die Bibliothek zurückgibt, wenn sie
tatsächlich nach einem Namen gefragt wird — und das kann von außen niemand
sehen. Also fragt sie sich jetzt selbst: Beim Start eines Endpunkts löst sie
einmal den Namen auf, an dem Spotify scheitert, und schreibt das Ergebnis ins
Log.

Im Updates-Reiter stehen dadurch drei Zustände statt einem:

- *Installiert, aber das Gerät konnte sie nicht laden*
- *Installiert und geladen, aber es löst nichts auf*
- *Installiert und löst Namen auf*

**Ebenfalls behoben:** 2.56.0-fx.1 meldete auf diesem Gerät „konnte sie nicht
laden", obwohl sie geladen wurde. Der Programmlader gibt beim Start
routinemäßig Hinweise aus, die keine Fehler sind, und die Firmware las sie als
solche. Wer 2.56.0-fx.1 aufgespielt hat, sollte diese Fassung nehmen — die
Auskunft von dort war falsch.

## 2.56.0-fx.1

### Die Diagnose aus 2.55.0-fx.1 hat sich selbst falsch gemessen

**Nur für emOS-Geräte. Wer 2.55.0-fx.1 aufgespielt hat, braucht diese
Fassung — die Auskunft von dort war falsch.**

2.55.0-fx.1 prüft, ob das Gerät die Bibliothek für die Namensauflösung laden
kann. Dafür lädt es sie testweise in ein Programm. Das gewählte Programm war
die Systemkonsole — und die ist auf dem Echo 64-bittig, während die
Bibliothek 32-bittig ist, so wie Spotify und AirPlay es sind.

Das Ergebnis war deshalb immer dasselbe: *abgelehnt, weil 32-bit statt
64-bit*. Eine korrekte Bibliothek, von einem Prüfling abgelehnt, der gar
nicht gefragt werden durfte.

Geprüft wird jetzt mit dem Programm, um das es tatsächlich geht — librespot
beziehungsweise dem AirPlay-Empfänger, den dieses Gerät startet. Und es
zählen nur die Meldungen des Programmladers: Ein Endpunkt, der aus eigenem
Antrieb eine Warnung schreibt, wird nicht mehr als Ladefehler gelesen.

**Was weiterhin offen ist:** ob die Bibliothek in Spotify und AirPlay geladen
wird. Die Antwort aus 2.55.0-fx.1 war keine; diese Fassung holt die richtige.

## 2.55.0-fx.1

### Das Gerät sagt jetzt, ob es die Namensauflösung überhaupt laden konnte

**Nur für emOS-Geräte, und nur eine Diagnose — es repariert nichts.** Wenn
Spotify und AirPlay bei dir laufen, brauchst du diese Fassung nicht.

Seit 2.54.0-fx.1 bringt der Controller eine kleine Bibliothek aufs Gerät, mit
der Spotify und AirPlay unter emOS Namen auflösen können. Was bisher niemand
sehen konnte: ob das Gerät sie **auch tatsächlich lädt**.

Androids Programmlader darf eine Bibliothek ablehnen. Er schreibt dann eine
Warnung, verwirft sie und startet das Programm trotzdem. Für alles, was von
außen sichtbar ist, sieht das genauso aus wie ein Gerät, das die Datei nie
bekommen hat: Der Endpunkt startet, findet keinen Namen, beendet sich, und
versucht es eine Minute später wieder. Der Updates-Reiter meldet die ganze
Zeit „Installiert", und das stimmt sogar — die Datei liegt da.

Die Firmware fragt jetzt einmal direkt nach und schreibt die Antwort ins Log.
Der Controller zeigt sie im Updates-Reiter als eigenen Zustand an:
*Installiert, aber das Gerät konnte sie nicht laden*.

**Was du davon hast:** Falls Spotify oder AirPlay nach dem Update von
2.54.0-fx.1 weiterhin nicht gehen, steht ab jetzt im Log, woran es liegt —
statt dass drei mögliche Ursachen ununterscheidbar bleiben.

## 2.54.0-fx.1

### Spotify Connect und AirPlay lösen auf emOS wieder Namen auf

**Wenn dein Echo emOS fährt, ist das die Fassung, auf die du gewartet hast.**
Spotify Connect und AirPlay starteten dort, versuchten es jede Minute neu und
kamen nie über den ersten Schritt hinaus — die Auflösung eines Namens. Unter
FireOS ändert sich nichts; dort hat das nie gefehlt.

**Was kaputt war, saß nicht bei uns.** emOS beantwortet Namensanfragen selbst,
weil Amazons Systembibliothek es nicht kann, und diese Antwort war
nachweislich richtig: Byte für Byte dieselbe Form, die Android selbst sendet,
mit der richtigen Adresse. Amazons Bibliothek lehnt sie trotzdem ab — und
lehnt jede andere Form ab, die Android senden könnte. Acht wurden probiert.
Es gibt also keine Antwort, die wir hätten schreiben können.

Deshalb beantwortet die Firmware die Anfrage jetzt selbst. Eine knapp 5 KB
große Bibliothek springt vor die kaputte Stelle und benutzt den anderen Weg,
den dasselbe emOS anbietet und der einwandfrei funktioniert. Sie wird in
librespot, shairport-sync und nqptp geladen, wenn das Gerät emOS fährt und die
Datei installiert ist.

**Du brauchst beides.** Diese Firmware allein reicht nicht:

1. Diese Firmware aufspielen.
2. Im Updates-Reiter unter **Streaming-Endpunkte** die *Namensauflösung
   (emOS)* installieren.

Fehlt die Datei, sagt das Log es beim Start eines Endpunkts in einer Zeile,
statt weiter stumm zu scheitern.

**Nebenbei behoben:** `localhost` wird in der Bibliothek beantwortet, bevor
irgendjemand gefragt wird. Bisher ging der Name an den Router, und ein Router,
der ihn nicht kennt — eine FRITZ!Box tut das —, machte AirPlay 2 unmöglich,
weil dessen Zeitgeber sich genau darüber erreicht.

**Was bewusst fehlt:** Die Bibliothek ist kein vollständiger Namensdienst. Sie
beantwortet IPv4. Ein ausdrücklich nach IPv6 gefragter **Name** wird
abgelehnt, statt eine IPv4-Adresse in einer IPv6-Hülle zurückzugeben — eine
falsche Antwort wäre hier schlimmer als keine. IPv6-**Adressen** und das
Binden auf alle Schnittstellen funktionieren vollständig.

**Nicht am Gerät verifiziert.** Diese Fassung ist in CI geprüft — gegen
Androids eigene Header für das echte Ziel, byteweise gegen die Strukturen, die
der Kernel liest, und auf die Symbolliste, ohne die die Bibliothek lädt und
nichts täte. Ob librespot danach bei Spotify ankommt und ob shairport-sync und
nqptp sich finden, kann nur ein Gerät beantworten. Wenn du es ausprobierst und
es klemmt, ist das Firmware-Log die Stelle, die es sagt.

## 2.53.0-fx.1

### Das Gerät sagt jetzt, welches emOS es gebootet hat

**Wenn du noch auf 2.51.0-fx.1 oder älter bist, hol dir diese Fassung statt
2.52.0-fx.1** — sie enthält alles aus 2.52.0 und spart dir einen zweiten
Durchlauf.

Bisher stand die emOS-Version des Geräts nur im Updates-Reiter, und der
Controller musste sie über eine Shell-Runde von etwa 26 Sekunden erfragen.
Für einen Reiter, den du absichtlich öffnest, ist das in Ordnung; für eine
Liste von Geräten ist es unmöglich. Also konnte an keiner Stelle stehen,
dass ein emOS-Update offen ist, und ein Bestand mit veralteten Geräten sah
aus wie einer ohne offene Updates.

Die Firmware meldet die Version jetzt beim Anmelden mit. Sie steht in
`/etc/os-release`, die das Gerät ohnehin schon liest, um zu bestimmen, ob es
unter emOS oder FireOS läuft — es kostet also eine Zeile mehr und keinen
zusätzlichen Zugriff.

Unter FireOS wird nichts gemeldet, weil es dort nichts zu melden gibt.

### Was du tun musst

Nichts über das Update hinaus. Der Controller braucht 2.62.0-fx.1 oder neuer,
um etwas damit anzufangen; mit einem älteren Controller schadet das Feld
nichts, es wird schlicht ignoriert.

### Ausserdem: alles aus 2.52.0-fx.1

Der Lautsprecherschutz lässt sich für die Klinkenbuchse abschalten — der
vollständige Text steht unten unter 2.52.0-fx.1. Kurz: praktisch alles unter
160 Hz wird weggefiltert, und mit einem Stecker in der Buchse liegt der
Treiber, den das schützt, gar nicht mehr im Signalweg. Die Einstellung ist
ab Werk aus, und warum sie kein Automatismus ist, steht dort.

## 2.52.0-fx.1

### Der Lautsprecherschutz lässt sich für die Klinkenbuchse abschalten

**Nur interessant, wenn du den Echo über die Kopfhörerbuchse an einen
Verstärker oder an Aktivboxen angeschlossen hast. Sonst ändert dieses Update
für dich nichts — die neue Einstellung ist ab Werk aus.**

Der Lautsprecherschutz nimmt tiefe Frequenzen heraus, die der kleine Treiber
im Echo nicht liefern kann. Das ist richtig, solange dieser Treiber spielt.
Steckt ein Kabel in der Buchse, liegt er gar nicht mehr im Signalweg — die
Schaltkontakte der Buchse trennen ihn —, und der Schutz filtert dann nur noch
den Bass weg, den deine Anlage sehr wohl könnte.

Gemessen an der Kette selbst, eingeschwungener Sinus:

| Frequenz | Dämpfung durch den Schutz |
|---:|---:|
| 31,5 Hz | −28,6 dB |
| 63 Hz | −19,0 dB |
| 160 Hz | −1,9 dB |

Also praktisch alles unter 160 Hz. Wer das an einer guten Anlage hört,
beschreibt es als „kein dynamischer Umfang, klingt nur nach Mitten", und das
ist eine genaue Beschreibung dieser Kurve.

### Was du tun musst

Nichts, wenn du keine Klinke benutzt.

Sonst: Gerät → Konfiguration → Wiedergabe → Erweitert → **Schutz am
Klinkenausgang aussetzen**. Der Schalter wirkt sofort, ohne Neustart, und nur
solange etwas eingesteckt ist — ziehst du das Kabel, ist der Schutz wieder da.

### Warum es eine Einstellung ist und nicht automatisch passiert

Weil eine Sache nicht nachgemessen ist. Am Gerät wurde einmal beobachtet, dass
die Regelung für den internen Verstärker auf „aus" stand, während der interne
Lautsprecher hörbar spielte — und seit der Korrektur der Klinkenverstärkung
hat das niemand wiederholt. Falls diese Regelung den internen Treiber nicht
wirklich abschaltet, spielt er mit Stecker weiter mit, und ihm ungefilterten
Bass zu schicken wäre nicht gut für ihn.

Automatisch umzuschalten hieße, das auf jedem Gerät zu tun, gestützt auf eine
Annahme, die niemand geprüft hat. Als Schalter kostet es dich einen Klick und
alle anderen nichts.

**Und der Schalter ist zugleich die Prüfung**: schalte ihn ein, mach die
externen Boxen aus, spiel Musik ab und hör auf den Echo selbst. Kommt daraus
Bass, dann schaltet die Regelung den internen Treiber nicht ab — dann bitte
wieder ausschalten und in Issue #254 Bescheid geben.

Der Limiter bleibt in beiden Fällen an. Er trug bei normalem Pegel ohnehin
nichts zum Problem bei und ist das Einzige, was verhindert, dass die
EQ-Regler im Dashboard übersteuern.

## 2.51.0-fx.1

### AirPlay 2 kann jetzt überhaupt starten: es gab kein 127.0.0.1

**Wenn du AirPlay 2 eingeschaltet hattest und es nie lief, ist das der Grund.
Ohne AirPlay 2 ändert dieses Update für dich nichts.**

AirPlay 2 besteht aus zwei Programmen, die über einen Kontrollport auf dem
Loopback miteinander reden. Auf einem emOS-Gerät gab es dieses Loopback nicht:
Linux richtet `lo` nicht von selbst ein, Androids init tut es, unseres tat es
nicht. Es gab also **kein 127.0.0.1, für kein Programm** — von der ersten
Sekunde nach dem Flashen an, und niemandem aufgefallen, weil bis dahin nichts
danach gefragt hatte.

Die Firmware bringt das Loopback jetzt beim Start selbst hoch. Auf FireOS
passiert dabei nichts: Sie liest erst nach, ob die Schnittstelle oben ist und
die Adresse trägt, und schreibt nur, wenn nicht.

**Der richtige Ort dafür ist emOS' init**, und der bekommt es auch — aber der
fährt nur in einem Boot-Image mit, das du flashen müsstest. Diese Fassung
erreicht dich per OTA. Beide zusammen heisst: Ein Gerät ist künftig auch
korrekt, bevor die Firmware startet, und in einer Konsolensitzung, in der sie
gar nicht läuft.

**Was noch dazugehört:** die reparierten AirPlay-2-Binaries in
`endpoints-v1.11.0` und Controller 2.55.0-fx.1, der sie überhaupt installiert.
Ohne alle drei bleibt AirPlay 2 aus.

## 2.50.0-fx.1

### Ein neu installierter AirPlay-2-Empfänger wurde nicht gestartet

**Nur wichtig, wenn du AirPlay 2 benutzen willst; sonst ändert dieses Update
nichts.**

Das Gerät fährt einen einzigen AirPlay-Empfänger und wählt nur aus, welche
Datei das ist. Nach der Installation des AirPlay-2-Empfängers hat es diesen
Wechsel nicht vollzogen: Der Controller meldete die Installation als
erfolgreich, und das Gerät lief weiter mit der Datei, mit der es gestartet war
— eine neue Datei ersetzt keinen laufenden Prozess. Aufgefallen wäre das als
„installiert, aber es ist immer noch klassisches AirPlay", bis irgendwann etwas
anderes den Empfänger neu gestartet hätte.

Der zugehörige Schalter im Dashboard braucht Controller 2.53.0-fx.1; vorher
liess er sich nicht einschalten.

**Nicht am Gerät verifiziert**, was AirPlay 2 angeht: Es ist bis heute kein
AirPlay-2-Empfänger auf einem Echo gestartet worden.

## 2.49.0-fx.1

### Das Gerät kann zwischen den beiden AirPlay-Empfängern wählen

**Diese Firmware ist die Voraussetzung dafür, AirPlay 2 überhaupt anschalten zu
können.** Ohne sie bleibt der Schalter im Dashboard ausgegraut, mit dem Hinweis,
dass diese Firmware nur den klassischen Empfänger fahren kann.

Das Gerät hat ab jetzt Platz für zwei Empfänger nebeneinander: den klassischen
und den mit AirPlay 2. Welcher läuft, sagt die Einstellung; was der laufende
kann, fragt die Firmware weiterhin die Datei selbst. Deshalb kann nicht
passieren, dass die Einstellung etwas behauptet, was die Datei nicht hält — und
fehlt die AirPlay-2-Datei noch, läuft der klassische Empfänger weiter, statt
dass gar kein AirPlay mehr geht.

**Umschalten kostet keine Übertragung.** Beide Dateien bleiben liegen, der
Schalter entscheidet nur, welche gestartet wird. Zurück geht es genauso, auch
wenn das Netz gerade schlecht ist — bei etwas, das noch nie auf echter Hardware
lief, war das der Grund, es so zu bauen.

Dazu eine Kleinigkeit, die erst mit zwei Empfängern auftreten kann: Wird
umgeschaltet, während eine abgestürzte alte Instanz noch den AirPlay-Port
festhält, räumt die Firmware jetzt beide Empfänger ab, nicht nur den, den sie
gerade startet. Sonst wäre das ein Echo, das im AirPlay-Menü erscheint und nie
spielt — derselbe Fehler wie früher, nur durch die neue Tür.

**Zu tun ist nichts.** Wer AirPlay 2 nicht anschaltet, merkt von diesem Update
nichts; der klassische Empfänger läuft unverändert weiter.

**Nicht am Gerät verifiziert**, was AirPlay 2 angeht: Es ist bis heute kein
AirPlay-2-Empfänger auf einem Echo gestartet worden.

## 2.48.0-fx.1

### AirPlay 2 lässt sich zum ersten Mal ausprobieren

**Es gibt jetzt AirPlay-2-Binaries.** Das Baurezept dafür lag seit Tagen im
Baum und war noch nie gelaufen; seit heute läuft es durch und liefert zwei
Dateien: einen shairport-sync mit AirPlay 2 und nqptp, den Uhren-Daemon, ohne
den AirPlay 2 nicht synchron spielt.

**Was das bringt:** AirPlay 2 hat rund eine halbe Sekunde Verzögerung, wo
klassisches AirPlay etwa zwei Sekunden hat. Das ist genau die Verzögerung, über
die du dich beschwert hast, und sie steckt im Protokoll — an unserer Seite war
da nichts mehr zu holen. Dazu kommen die Aufnahme in die Home-App und die
Synchronisation mit anderen AirPlay-2-Geräten.

**Was diese Firmware dafür beiträgt:** Sie sieht dem installierten Binary an,
ob es AirPlay 2 kann, und startet den Uhren-Daemon nur dann. Neu ist, dass sie
auch **meldet, wie es ihm geht** — läuft er, wie oft musste er neu starten,
woran ist er zuletzt gescheitert.

Das ist nicht Kosmetik. nqptp braucht zwei Netzwerk-Ports für sich allein und
beendet sich sofort, wenn er sie nicht bekommt. Von aussen sieht ein Gerät in
diesem Zustand völlig gesund aus: Das Binary ist da, klassisches AirPlay
funktioniert weiter, und nur der AirPlay-2-Ton läuft auseinander. Ohne diese
Meldung gäbe es nirgends einen Hinweis darauf — und bei einer Sache, die noch
nie auf echter Hardware gelaufen ist, ist das der Unterschied zwischen „geht
nicht" und „ich weiss, woran es liegt".

Dazu: Wird der Uhren-Daemon ausgetauscht, startet die Firmware ihn jetzt neu.
Vorher wäre die neue Datei installiert worden und der alte Prozess
weitergelaufen — hörbar wäre daran nichts gewesen, der Ton wäre einfach weiter
unsynchron geblieben.

**Zu tun ist erst einmal nichts.** Wer AirPlay 2 ausprobieren will, findet die
Anleitung im Controller-Changelog zu 2.51.0-fx.1. Wer klassisches AirPlay
benutzt, merkt von diesem Update nichts — die neue Ausgabe erscheint nur bei
einem AirPlay-2-Binary.

**Nicht am Gerät verifiziert.** Es ist bis heute kein AirPlay-2-Binary
irgendwo gestartet worden, auf keinem Echo. Was geprüft ist: dass gebaut wird,
dass die Dateien für die richtige Architektur sind und nur Bibliotheken
brauchen, die das Gerät hat, und dass die Firmware-Logik hier stimmt.

## 2.47.0-fx.1

### Die Verzögerung beim Quellenwechsel ist weg — sie war meine

**In 2.46.0-fx.1 habe ich einen Fehler behoben und dabei einen neuen
eingebaut.** Der alte war schlimmer (nach Spotify kam von AirPlay gar kein
Ton), der neue war hörbar: Jeder Wechsel der Tonquelle hat den Lautsprecher
dazu gebracht, den Musikstrom für beendet zu erklären — und danach wartet er
erst wieder, bis sein Puffer gefüllt ist, bevor etwas zu hören ist.

Gemeldet als „AirPlay nach Spotify hat gedauert, bis Ton kam" und „Spotify ist
beim Titelwechsel verzögert". Im Log stand es deutlich: fünf Strom-Enden in
einer Minute, wo eines hingehört.

**Die Ursache:** Der Reparaturgriff, den 2.46 bei jedem Besitzerwechsel
aufruft, macht zwei Dinge auf einmal — er löst die Sperre, die den Ton
verschluckt, UND meldet den Strom als beendet. Gebraucht wird bei einer
Übergabe nur das Erste. Ein Wechsel der Quelle ist nicht dasselbe wie ein
Abspielprogramm, das sagt, es sei fertig.

**Was du merkst:** Der Wechsel zwischen Spotify und AirPlay geht wieder
zügig, und ein Titelwechsel auch. Die Behebung aus 2.46 bleibt vollständig
erhalten — nach Spotify kommt von AirPlay weiterhin Ton.

**Was du dafür tun musst:** nichts.

## 2.46.0-fx.1

### Nach Spotify kam von AirPlay kein Ton mehr — behoben

**Am Gerät gefunden, 2026-09-13, genau während du es gemeldet hast.** Der
Ablauf war jedes Mal derselbe: Spotify spielt, der Titel endet, du wechselst
auf AirPlay — und es bleibt still. Die Lautstärkeregelung wirkte dabei auch
tot, weil es schlicht nichts zu regeln gab.

**Die Ursache:** Wenn Spotify aufhört zu spielen, wirft die Firmware die
angesammelten Audiodaten weg. Dabei schaltete sie den Musikkanal in einen
Zustand, der *alles Weitere* verwirft — gedacht für die Sprachausgabe, wo der
Controller hinterher ein ausdrückliches „Stream zu Ende" schickt. Spotify und
AirPlay schicken so etwas nie; sie hören einfach auf zu schreiben. Also blieb
der Zustand bestehen, und der Kanal hat von da an jede Audioperiode
weggeworfen — **ohne einen einzigen Fehler zu melden.**

Deshalb sah von außen alles gesund aus: Das Gerät meldete, dass AirPlay
spielt, shairport-sync arbeitete, der Lautsprecher lief, die Lautstärke kam
an. Nur Ton kam keiner.

**Was sich ändert:** Quellen ohne Stream-Ende verwerfen jetzt nur noch die
Warteschlange und nicht mehr alles Kommende. Zusätzlich wird der Kanal bei
jedem Besitzerwechsel der Musikebene sauber übergeben — damit ist dieser
Fehler auch dann unmöglich, wenn später jemand die falsche Stelle erwischt.

**Was du merkst:** AirPlay spielt nach Spotify wieder. Falls du in diesen
Zustand geraten warst, half bisher nur ein Neustart des Spotify-Endpunkts;
das ist jetzt nicht mehr nötig.

## 2.45.0-fx.1

### Die Firmware reicht ihre Audiogeräte nicht mehr an Unterprozesse weiter

**Am Gerät gefunden, 2026-09-13, und es ist ein Fund ohne Symptom — noch.**
librespot und shairport-sync hielten beide denselben Zugriff auf den
Lautsprecher wie die Firmware selbst. librespot ist bewusst ganz ohne
Audio-Unterstützung gebaut und kann so ein Gerät gar nicht öffnen; es hatte den
Zugriff also von der Firmware geerbt, als diese es startete.

**Warum das gefährlich ist, obwohl gerade nichts kaputt war:** Wenn die
Firmware den Lautsprecher schließt, bleibt er belegt, solange ein Unterprozess
ihn noch hält. Das nächste Öffnen kann dann scheitern — und zwar aus einer
Richtung, in die die vorhandene Wartelogik gar nicht schaut. Genau daran hing
ein Gerät schon einmal achtzehn Minuten fest.

**Was sich ändert:** Die Firmware markiert ihre Audiogeräte jetzt so, dass sie
beim Start eines Unterprozesses nicht mitwandern — an der Stelle, an der sie
geöffnet werden, und damit für alle rund zwanzig Programme, die diese Firmware
startet, auf einmal.

**Was du dafür tun musst:** nichts, und du wirst nichts davon merken. Es ist
eine Absicherung gegen einen Fehler, der schwer zu diagnostizieren wäre, wenn er
einträte.

## 2.44.0-fx.1

### Ein fehlgeschlagenes Spotify-Stück wirft AirPlay nicht mehr raus

**Am Gerät verifiziert, 2026-09-13.** Der Besitzer hat es gemeldet und es ist
genau so passiert: Spotify hat AirPlay mit in die Knie gezwungen.

Was in vier Zeilen im Log steht, eine Sekunde auseinander: Ein DJ-Kontext von
Spotify konnte nicht geladen werden. librespot hat trotzdem einen
Ersatz-Titel gestartet. Dieser Ton hat die Musikebene beansprucht — und damit
die **laufende** AirPlay-Sitzung verdrängt, wozu bei AirPlay das Beenden von
shairport-sync gehört. Damit ist die Verbindung deines Handys endgültig weg;
sie kommt absichtlich nicht von allein zurück. Fünf Sekunden später hat auch
Spotify aufgehört. Ergebnis: aus einer Funktion, die ohnehin nicht geht, wurde
eine zweite, die vorher lief.

**Was sich ändert:** Wenn Spotify gerade gemeldet hat, dass es ein Stück nicht
laden kann, darf es die Musikebene nur noch übernehmen, wenn sie **frei** ist.
Läuft etwas anderes, bleibt es laufen. Sobald Spotify wieder einen echten
Titel lädt, gilt wieder das Übliche: Wer zuletzt gestartet wurde, gewinnt.

**Was sich NICHT ändert, und das ist Absicht:** Startest du normal etwas auf
Spotify, während AirPlay läuft, übernimmt Spotify wie bisher. Das ist der
Sinn der Sache und bleibt so.

**Was du dafür tun musst:** nichts. Kein Neustart, keine Einstellung.

**Was damit weiterhin nicht geht:** Spotify DJ selbst. Der bleibt unspielbar,
und der Grund steht in 2.43.0-fx.1. Neu ist nur, dass er nichts mehr mitreißt.

## 2.43.0-fx.1

### Spotify DJ kann nicht abspielen, und das Log sagt es jetzt in einer Zeile

**Am Gerät verifiziert, 2026-09-13, in einer laufenden Sitzung von 45 Minuten:**
Alle sieben schweren Spotify-Fehler in diesem Zeitraum betrafen **denselben**
Kontext — den DJ. Keine normale Playlist, kein Album, kein einzelner Titel ist
je gescheitert; sie liefen vor und nach jedem dieser Fehler weiter, und
librespot ist kein einziges Mal abgestürzt.

**Warum DJ nicht geht:** Spotify liefert für die DJ-Playlist einen Kontext mit
genau einer Seite, null Titeln und keiner Adresse, unter der man welche
nachladen könnte. Die Titel des DJ kommen von einem eigenen Dienst, den die
Antwort selbst benennt (`lexicon_context_url`) — und librespot kennt diesen
Dienst nicht. Es fragt den gewöhnlichen Weg, bekommt nichts, und gibt auf.

**Daran ist auf unserer Seite nichts zu reparieren.** Es ist keine kaputte
Einstellung und kein Fehler der Firmware; librespot spricht dieses Protokoll
schlicht nicht. Was du merkst, wenn du DJ auswählst: Der Echo verschwindet aus
der Wiedergabe, bis du etwas anderes auswählst. Alles andere spielt normal.

**Was sich in dieser Version ändert, ist das Log.** Bisher hat librespot bei
jedem dieser Fehler den kompletten Datensatz ausgegeben — rund 60 Zeilen
Struktur, in denen die drei Angaben, auf die es ankommt, untergehen. Die
Firmware fasst diesen Block jetzt zu einer Zeile zusammen (welcher Kontext, wie
er heißt, wie viele Zeilen unterdrückt wurden) und hängt eine zweite Zeile an,
die den Befund benennt. Die Zahl der unterdrückten Zeilen steht bewusst dabei:
Ein stilles Log soll nicht wie ein leeres aussehen.

**Was du dafür tun musst:** nichts. Es ist eine reine Verbesserung der
Fehlersuche und ändert an der Wiedergabe nichts.

**Nicht behoben, weil es nicht behebbar ist:** DJ selbst. Das bleibt offen und
ist als eigener Punkt festgehalten.

## 2.42.0-fx.1

### Die AirPlay-Lautstärke hat noch nie funktioniert — jetzt schon

**Der Fehler lag bei uns, nicht bei deinem Handy.** shairport-sync schickt seine
Lautstärkeänderungen durch eine Leitung, die die Firmware auslesen muss. Diese
Leitung war fast immer zu: Die Firmware hat sie geöffnet, sofort festgestellt,
dass gerade nichts drin steht, wieder geschlossen und eine Sekunde gewartet —
und in dieser Sekunde wirft shairport-sync alles weg, weil es nicht wartet.

Am Gerät gemessen, mitten in einer laufenden AirPlay-Wiedergabe: **niemand hielt
die Leitung, und es war noch nie ein einziger Wert angekommen.**

Die Firmware hält die Leitung jetzt dauerhaft offen. Damit kann shairport-sync
sie nicht mehr verpassen.

**Warum das so lange unentdeckt blieb**, und das ist der unangenehme Teil: Ich
hatte die Kette gestern „am Gerät geprüft", indem ich einen Wert selbst
hineingeschrieben habe — und mein Schreibbefehl *wartet*, bis jemand liest.
Genau der Unterschied, an dem es scheiterte. Die Prüfung hat also die Hälfte
bestätigt, die ohnehin ging, und über die kaputte nichts ausgesagt. Der neue
Test schreibt jetzt so, wie shairport es tut, und schlägt gegen den alten Stand
fehl.

**Was du davon merkst:** Mit „AirPlay volume moves this Echo" (Konfiguration →
Streaming) setzt der Lautstärkeregler deines Abspielgeräts die Lautstärke des
Echo, und der Ring blitzt auf.

## 2.41.0-fx.1

### Die Spotify-Lautstärke funktioniert jetzt wirklich — und die Pause auch

**Zwei Dinge, die ich als repariert gemeldet habe, waren es nie.** Beide hingen
am selben Fehler, und beide sind mit dieser Version tatsächlich behoben:

- der Spotify-Regler, der die Lautstärke des Echo setzen sollte
- das schnelle Verstummen beim Pausieren (die 6–7 Sekunden Nachlauf)

Beide laufen über ein kleines Skript, das librespot bei jedem Ereignis
aufruft. Dieses Skript benutzte `printf` — einen Befehl, den die Shell des Echo
**nicht hat**, weder eingebaut noch als Programm. Jeder Aufruf endete mit
„Befehl nicht gefunden", in einer Warnung, die nirgends auffiel. Es hat also
seit dem Tag, an dem es eingebaut wurde, nie eine einzige Zeile geschrieben.

Dazu kam ein zweiter Fehler beim Regler: der Schalter, der librespot davon
abhalten sollte, selbst leiser zu machen, wird von unserem Audio-Ausgang
stillschweigend ignoriert. librespot hat also weiter in Software gedämpft —
genau die zwei übereinanderliegenden Lautstärken, die die Einstellung
abschaffen sollte. Jetzt wird der richtige Schalter benutzt.

**Was du davon merkst:** Mit „Spotify volume moves this Echo" (Konfiguration →
Streaming) setzt der Regler in der Spotify-App die Lautstärke des Echo und der
Ring blitzt auf. Und eine Pause ist nach etwa einer Sekunde still statt nach
sieben.

### AirPlay-Lautstärke: unsere Hälfte ist geprüft

Die Firmware-Seite ist am Gerät nachgewiesen — eingespeiste Lautstärkedaten
kommen an, werden umgerechnet und gesetzt. Falls der AirPlay-Regler bei dir
trotzdem nichts tut, liegt es daran, ob shairport-sync die Änderung überhaupt
meldet, und das hängt am abspielenden Gerät. Dafür brauche ich einen Test mit
dir zusammen; die Firmware ist an dieser Stelle in Ordnung.

## 2.40.0-fx.1

### Die Warnung „dieser Echo hört das Netz nicht" war falsch — und zwar immer

**Wenn du diese Warnung seit v2.37.0-fx.1 im Log hattest: sie hat nie
gestimmt.** Bitte installier dieses Update, dann verschwindet sie.

Die Messung dahinter hat den Echo etwas gefragt und auf Antworten gewartet, die
auf diesem Gerät gar nicht ankommen können: FireOS verwirft alles, was
unaufgefordert hereinkommt, und die Antworten kamen genau so herein. Die
Messung hat also die Firewall gemessen statt das Netz — und immer „nichts
gehört" gemeldet, egal wie gesund das Netz war.

Wie falsch das war, zeigt das Gerät selbst: zum Zeitpunkt der Warnung hatte
seine eigene Firewall **93.704 Netzwerk-Suchpakete durchgelassen**. Der Echo
hört das Netz einwandfrei.

**Was stattdessen gemessen wird:** der Zähler der Firewall selbst. Der kann
nicht danebenliegen, weil er dasselbe Stück Software ist, das die Pakete
durchlässt — was durchgelassen wurde, ist gezählt worden. Nebenbei schickt der
Echo dafür nichts mehr ins Netz; vorher hat er alle paar Minuten jedes Gerät im
Haus um eine Antwort gebeten.

**Was das nicht erklärt:** warum ein Gerät in der AirPlay- oder Spotify-Liste
fehlt. Dafür fällt jetzt nur eine falsche Spur weg. Die Netzwerkprüfung im
Controller (Gerät → Status) bleibt die Stelle, die diese Frage beantwortet.

## 2.39.0-fx.1

### Ein Fehler, der stundenlang lief und den niemand sehen konnte

**Sendspin scheiterte auf einem Gerät alle zwei Minuten, stundenlang, und
nichts davon kam jemals im Controller-Log an.** Gefunden, weil jemand zufällig
eine Root-Shell auf dem Gerät hatte — genau die Lage, die der Log-Weiterleiter
abschaffen sollte.

Der Grund ist eine Wortlücke. Die Firmware reicht Logzeilen an den Controller
weiter, wenn sie nach einem Fehler klingen — `failed`, `exited`, `timeout` und
ähnliche. Go schreibt einen abgelaufenen Zeitgeber aber als **`context
deadline exceeded`**, und darin steht kein `timeout`. Die häufigste Art, wie
ein Go-Programm sagt „Zeit abgelaufen", war also die eine, die nicht gehört
wurde.

Steht jetzt in der Liste. Ein abgebrochener Vorgang (`context canceled`)
bleibt bewusst draußen — das ist ein normales Beenden, kein Fehler, und den
Kanal damit zu fluten wäre schlimmer als die Lücke.

**Was das für dich ändert:** Fehler dieser Art tauchen künftig im
Home-Assistant-Log und im Support-Paket auf, statt nur auf dem Gerät. Warum
Sendspin auf diesem Gerät nicht verbindet, ist eine eigene Frage und wird
getrennt verfolgt.

Wenn du 2.38.0-fx.1 noch nicht installiert hast: diese Version enthält sie.

## 2.38.0-fx.1

### Die Warnung aus 2.37.0-fx.1 sagte einen Satz zu viel

Die neue Meldung „dieser Echo hört niemanden im Netz" endete mit „also steht er
in keiner Liste". **Am Gerät gemessen stimmt das nicht**, und zwar schon beim
ersten Mal: der Echo meldete die Warnung, und im selben Moment sagte die
Netzwerkprüfung des Controllers „jeder aktivierte Endpunkt ist im Netz
sichtbar", mit acht anderen Spotify-Geräten in Sicht.

Beides war richtig. **Hören und gehört werden sind zwei Richtungen**, und ein
Gerät kündigt sich von sich aus an, ohne dass es dafür eine Anfrage hören muss.
Es kann also taub sein und trotzdem in der Liste stehen.

Die Warnung sagt jetzt nur noch, was gemessen wurde, und verweist für die Frage
„bin ich sichtbar" auf die Netzwerkprüfung des Controllers, die sie
beantwortet. Wer den alten Satz gelesen, in die Liste geschaut und das Gerät
dort gefunden hätte, hätte die ganze Messung für kaputt gehalten.

Sonst ändert sich nichts. Ein Update lohnt nur, wenn du die Warnung im Log
siehst und wissen willst, was sie wirklich bedeutet.

## 2.37.0-fx.1

### It now records when this Echo cannot hear the network

Nothing to switch on, nothing to do. This is a measurement, and it is here
because the fault it measures is currently invisible.

**The symptom is an Echo that disappears from the Spotify and AirPlay pickers
while everything about it looks perfectly healthy.** It stays reachable, the
dashboard shows it connected, both endpoints are running, and every check that
can be run on the device comes back clean — because the problem is that
multicast queries from the rest of the network stop arriving. Nothing answers
what it never hears, so it is in no list, and it has no way of knowing.

The firmware now asks the network the same question every few minutes, and
writes a line to the log when the answer changes:

- when it stops hearing anybody at all, with what it heard last and when
- when it starts again, **with how long it was out**

Those lines reach the controller, so they land in the Home Assistant log and in
a support bundle rather than only on the device. One line per change, never one
per check.

**It does not try to fix anything**, and that is deliberate. The cause sits in
the access point or the radio path rather than in this device, so every repair
available here would be a guess — and a guess that restarts the endpoints looks
like a fix while changing nothing. What was missing is how long these outages
last and how often they happen; that is what this collects, and it is what
decides what to do about them. See issue #142.

The check costs one small query every five minutes while things are normal, and
one a minute while they are not. It runs only while Spotify Connect or AirPlay
is switched on — with both off there is nothing to be discovered.

## 2.36.0-fx.1

### Pausing Spotify now stops the sound

**It used to keep playing for another six or seven seconds.** Starting was
never slow — a second or two — and that asymmetry is what identified the
cause: the device's music buffer holds 5.46 seconds, librespot keeps it full
because the pipe between them backpressures rather than the other way round,
and pausing simply stopped the refill. Everything already queued played out.

The firmware now discards it. Only when Spotify is the source actually playing
— a pause on an idle Spotify must not throw away what AirPlay, Sendspin or
Home Assistant have queued — and not at the end of a track, where a flush
would cut the last second off every song to start the next one.

### The Spotify slider can now set this Echo's volume

**Off by default, and it is a setting rather than a behaviour.** Until now the
slider in the Spotify app turned the music down inside librespot, which left
you with two volumes stacked on top of each other: the Echo's own, and a
second one in front of it that nothing else could see.

Turn on **Spotify volume moves this Echo** (Config → Streaming) and the slider
sets the device volume instead, flashing the ring the way a button press does.

**Read the label before you switch it on.** This Echo has ONE volume and
shares it with the assistant, so turning Spotify down to a fifth turns the next
spoken answer down to a fifth as well. That is what the setting means, and it
is the reason it is a choice rather than the default.

AirPlay has had the same switch since 2.21.0-fx.1 and they are independent —
turning one on says nothing about the other.

### What it needs of you

Nothing for the pause fix. The volume setting needs **librespot 0.8.0 or
newer** on the device: the flags that stop it attenuating in software do not
exist in 0.7.1. Install it from the dashboard's endpoint store if you have not
already — 0.7.1 also cannot play at all on some accounts, which is a separate
reason to.

## 2.35.0-fx.1

### The device repairs two pieces of network state Android takes back

**Both were found on a live device on 12 September, and between them they
explain a long run of reports that had been filed as separate faults:** the
Echo vanishing from the Spotify and AirPlay pickers at the same moment,
minutes at a time, always fixed by a reboot, with every reading on the device
itself looking perfectly healthy while it happened.

You do not have to do anything after this update. Both repairs run on their
own and are silent while nothing is wrong.

#### The mDNS multicast membership

An Echo announces itself by joining a multicast group, `224.0.0.251`. That
membership lives in the kernel against the network interface, not in the
programs — so anything that takes the interface down and back takes it away,
and nothing tells them. librespot and shairport-sync carry on holding their
port, in perfect health as far as they can tell, while no query ever reaches
them again. Both go invisible together, because they lost the same thing.

Measured while it was happening, with both endpoints running and the
controller talking to the device the whole time:

    Spotify Connect was not seen from this device, while 7 other host(s)
    on the network did answer. The scan works; this device is not being heard.

The firmware now reads the membership every 30 seconds and restarts the
endpoints when it has gone. Two consecutive readings have to agree before
anything is restarted — a re-association is exactly when the membership is
briefly and legitimately absent — and repeated repairs back off to at most
one every 30 minutes, so a fault that cannot be repaired this way does not
become a restart loop instead.

#### The firewall rules

The firmware opens the ports its endpoints need at startup. Thirty-nine
minutes later, on the same device, every one of them was gone and only
Amazon's own rules remained, while the default-deny policy counted 137
dropped packets. Android rebuilds that table on network events and keeps only
what it wrote itself.

The rules are now checked on the same 30-second tick and re-applied when
something has been removed. The check costs one listing; the repair only runs
when there is something to repair.

#### What this does not answer

**Why the membership is lost is still unknown.** This repairs it reliably and
cheaply; it does not explain it. Each repair is logged with a running count,
and that count is the instrument for answering the question properly — a
device that reports one repair a day and a device that reports twenty are
different problems.

## 2.34.0-fx.1

### Turning the AirPlay 2 clock daemon off now closes its ports

A firewall rule that nothing can remove is a port left open for a service
that is not running. The two PTP ports the clock daemon needs were opened
correctly and were never in the list the firmware removes from, so switching
the daemon off left UDP 319 and 320 accepting connections with nothing behind
them.

Nothing was exposed that a running daemon would not also have exposed, and
the daemon is not installed on any device in this fleet yet — but the whole
point of writing rules from the firmware rather than by hand is that turning
a feature off takes its rules with it.

Two tests now make this class of mistake fail rather than ship: one drives it
(enable the daemon, disable it, check the ports are gone), and one reads the
source and requires every rule constructor to appear in the removal list, so
the next one added cannot be forgotten.

## 2.33.0-fx.1

### Everything this fork has built now works on emOS too

**Preparation for running an Echo with no Amazon userspace on it at all.**
Nothing changes on a FireOS device: every behaviour below is identical there,
and the whole of this release is about what happens on the other base.

The firmware takes hardware away from Amazon's services on the way up — the
mixer before the microphone, the media server before the speaker, the ring
driver before the LEDs, the button service before the buttons. Under emOS
none of those services exist, and the requests were being made anyway.

**One of them decided whether the Echo started at all.** The button
initialiser returned whatever `stop acebutton` returned, and the firmware
treats that as fatal. Whether an emOS device booted therefore rested on what
Amazon's `stop` does when it has no property service to talk to — it happens
to ignore the failure and exit 0, so it would have worked. Resting "does this
Echo come up" on a vendor binary's undocumented exit code is not something to
leave in place because it happens to hold.

Also on emOS: the Bluetooth proxy no longer tries to disable an Android
Bluetooth stack that is not installed, and the microphone no longer logs a
failure about a service that does not exist on every single boot.

### Changing the WiFi network works on emOS

**This one would genuinely have been broken**, and silently: the dashboard's
network change is the only control here that reaches past the kernel into
Android's framework. FireOS runs wpa_supplicant under that framework and the
only safe lever is `svc wifi disable`/`enable`; emOS runs it directly, has no
`svc`, and the change would have been refused every time with an error about
a missing file.

emOS now gets its own path, and everything around it is unchanged — the
backup, the association and address checks, the automatic rollback when the
new network does not work, and the recovery at startup if the power went out
mid-change. That safety net is what makes this shippable before anyone has
tried it on a real emOS device: the worst case is that the Echo puts its old
network back and reboots, not that it ends up somewhere nobody can reach it.

### A correction to 2.31.0-fx.1's notes

That entry said emOS has no firewall so there is nothing to open. **Half
right.** emOS has no default-deny policy — that is one of Amazon's startup
scripts, which does not run — but it does mount Amazon's system partition, so
`iptables` is there and works. The Echo writes the same four rules, into a
table that already accepts everything. They do nothing, which is correct, and
they cost nothing worth measuring.

## 2.32.0-fx.1

### Spotify Connect recovers instead of failing for ever

**If your Echo has been restarting its Spotify endpoint every few seconds,
this fixes it, and you will need to tap the speaker once in the Spotify app
afterwards.**

librespot remembers the last Spotify login so the Echo stays authorised across
reboots. When Spotify stops accepting that stored credential — the account's
password changed, the authorisation was revoked, it simply expired — librespot
exits, our supervisor restarts it, it reads the same dead credential and exits
again. Measured on a device on 12 September: `Login request was denied:
INVALID_CREDENTIALS` every 15 to 30 seconds, indefinitely.

**The loop also breaks the one thing that would have repaired it.** Signing in
from the app is a two-step exchange: the app reads a key from the Echo,
encrypts your credential against it, and sends it back. That key is made fresh
every time librespot starts, so a restart in between means the Echo cannot
decrypt what it was sent and answers `MAC mismatch`. The repair path was
failing because of the fault it would have fixed.

The refused credential is now deleted, and librespot comes back up the way a
speaker nobody has used yet does: advertised, waiting to be picked. **Open
Spotify, tap this Echo once, and it stays authorised again.**

A rejection from a phone (`MAC mismatch`) deliberately does NOT count — that is
somebody else's credential failing to decrypt, and treating it as ours would
sign the speaker out whenever an app's sign-in raced a restart.

### Confirmed from the field: the firewall fix works

The same log shows a Spotify client reaching the Echo and attempting a login —
an inbound connection, which is exactly what FireOS dropped before 2.31.0-fx.1.
Discovery is no longer the problem.

## 2.31.0-fx.1

### Spotify Connect and AirPlay are reachable at last — the Echo was firewalling them

**If your Echo has never appeared in the Spotify app or an AirPlay picker,
this is why, and this release fixes it.** Nothing about the announcements was
ever wrong: they went out, the whole network heard them, and every reading we
could take on the device said the endpoints were healthy. What nobody had
checked was whether anything could *connect back*.

FireOS runs a default-deny firewall with an allowlist of Amazon's own ports.
Read off a device on 2026-09-12:

```
-P INPUT DROP
-A INPUT -i wlan0 -p tcp -m state --state RELATED,ESTABLISHED -j ACCEPT
-A INPUT -i wlan0 -p udp -m udp --dport 5353 -j ACCEPT      <- mDNS
-A INPUT -i wlan0 -p tcp -m tcp --dport 4070 -j ACCEPT      <- Alexa
-A INPUT -i wlan0 -p udp -m udp --dport 5000 -j ACCEPT      <- UDP, not TCP
-A INPUT -p icmp -m state --state RELATED,ESTABLISHED -j ACCEPT
```

Multicast DNS is allowed, so the Echo advertises itself perfectly. Established
connections are allowed, so the three links to the controller — all of which
the Echo dials *outward* — have always worked faultlessly. But a phone
answering that advertisement is a **new inbound connection**, and it is
dropped. Note the fourth line: Amazon opened UDP 5000 for something of their
own, while AirPlay's control port is **TCP** 5000, so even the port that looks
open is not the one we need.

The firmware now opens exactly the ports its own enabled endpoints need, and
closes them again when you turn an endpoint off:

- **Spotify Connect** — TCP 36000, librespot's discovery listener.
- **AirPlay** — TCP 5000 for the session, UDP 6001–6010 for the audio. The
  UDP range is the half that is easy to miss: with only the control port open,
  a session connects and then plays nothing.
- **Ping** — the Echo answers a ping now. It never did, which is why a healthy
  device on a healthy network reads as "not on the network" to anyone trying
  to diagnose it. An afternoon went into that mistake.

Those port numbers are now **pinned** and passed to librespot and
shairport-sync from the same constants the firewall rule is built from.
librespot previously picked a random discovery port on every start, which no
firewall rule can name.

**What is required of you:** nothing. The rules are applied at startup and
again whenever a setting changes, and they are scoped to `wlan0`, to the INPUT
chain, and to those exact ports. The firmware never changes the firewall
policy and never flushes the table — Amazon's own rules, including the one
that keeps the controller link alive, are left exactly as they are.

**What to expect:** after the update, your Echo should appear in the Spotify
app and in AirPlay pickers within a few seconds of the endpoints being
enabled, and should answer `ping`. If it does not appear, the endpoints
themselves may simply be switched off — check Config → Audio-Endpunkte in the
dashboard.

**On emOS there is no such firewall**, so there is nothing to open; the
firmware says so once in the log and does nothing further.

## 2.30.0-fx.1

### An Echo that cannot verify the controller no longer goes silently dead

**This is the other half of the fault described in controller 2.38.0-fx.1,
and it is the half that prevents a repeat.**

The encrypted link is verified against a name inside the controller's
certificate. When that check fails the Echo has, until now, simply retried —
for ever, at five-second intervals, with no fallback and nothing anybody
could read. There is no way in: the Echo's shell is reached through the
controller it cannot connect to, and a power cycle changes nothing.

It now falls back to the unencrypted link after three consecutive
verification failures, says loudly why in the log the controller collects,
and keeps re-testing the encrypted one about once a minute so a repaired
controller is picked up on its own. The dashboard shows the link as **ws
(plain)** instead of **wss (TLS)**, which is the point: a fault you can see
beats one you cannot.

Two deliberate limits. The link token is **not** sent over the fallback — if
verification failed because something is on the network rather than because
of a stale name, handing it the shared secret would be worse than the
outage — and **Require encrypted device connections**, if you have enabled
it, still refuses the fallback outright. Only a failure to VERIFY counts: a
controller that is merely switched off refuses both links equally and never
moves a device off encryption.

### Settings that survived a reboot stopped surviving an update

The rename moved two files the Echo keeps for itself, and nothing carried
them across, so both were silently lost the moment a device took the new
firmware:

- **the remembered controller address**, which is what lets an Echo
  reconnect in seconds after an update instead of searching the network for
  it — losing it put every updated device straight back on the slow path
  the file exists to avoid;
- **the microphone mute state**, which came back unmuted.

Both are now read from the old location when the new one is empty, and
re-written to the new one, so this happens exactly once per device and then
never again.

### The Echo now records what its radio was doing while it was unreachable

**Nothing here changes behaviour.** It adds one measurement to a log that is
only written when something is already wrong, and it exists because the last
outage could not be explained afterwards.

On 11 September an Echo was unreachable for 22 hours while still holding its
network address. From the controller's side it was invisible — a scan heard
seven other Spotify Connect devices and two other AirPlay devices on the same
network, and not this one. From the Echo's side the controller did not answer
either. So both halves of the network failed at once on an interface that
still looked configured, and the log had nothing that could say why.

The `no controller` lines in the Echo's own log now carry the WiFi state
alongside the address: whether the radio is still associated, which access
point to, and the signal strength. That separates the two explanations — a
connection that is up and carrying nothing, or one that has dropped and is
searching — which need opposite fixes.

Nothing acts on it yet, on purpose: the repair for one of those cases is to
drop and re-make the WiFi connection, and doing that to a device whose only
remote access IS that connection is not something to attempt on a guess.

To read it: **Devices → your Echo → Updates → Fetch supervisor log**, after
the next outage. Requires controller 2.38.0-fx.1 or newer, which reads the
whole file.

## 2.29.0-fx.1

### The Echo finds the controller again in seconds, not half an hour

**After the controller restarts — every add-on update — the Echo could lose
it for over half an hour, while sitting on the network perfectly healthy.**
Measured on a live device on 11 September: four times in one day, browsing for
4m16s, 33m26s, 38m5s and 36m56s, plus one gap of 2h17m. The Echo never
restarted, its Spotify and AirPlay receivers ran throughout, and a ping to the
controller answered in 1.6ms the whole time.

The cause is one probe. The Echo remembers where the controller was and tries
that address first; if it does not answer, it falls back to searching the
network by name — **and then never tried the remembered address again** for as
long as the search took. The one moment that first probe is certain to fail is
a controller restart, which is also the case that fixes itself seconds later.

The remembered address is now re-tested before every search round. An update to
the controller add-on should now cost the Echo a few seconds rather than the
rest of the evening.

**This does not fix why the search itself can go unanswered for tens of
minutes** — that is still open. It stops that being the only way back.

### What is required of you

Nothing. If your Echo has been dropping off after add-on updates and coming
back only when you pull the plug, this is the update for it.

## 2.28.0-fx.1

The AirPlay volume slider moves the Echo's volume — which it could not do
before, on any device — and the Echo stops telling the network its name is
`localhost`.

### The Echo has a name of its own

It booted reporting `localhost`. Both streaming endpoints publish their
service with a record saying "reach me at `<hostname>`", so what went out was
`localhost` — and any device that looked the name up got its own `127.0.0.1`
back, connected to itself, and never listed the Echo at all.

It is now named after its serial (`revoice-<serial>`), set before either
endpoint starts. Nothing else on the device used the old name.

**This is a fix, not the fix**, for an Echo missing from AirPlay or Spotify
Connect. Running both endpoints at once is a second, separate problem — each
brings its own discovery service and two on one device interfere — tracked in
issue #77. Until that is resolved, one at a time is reliable.

### AirPlay volume control works at all

The setting existed, the dashboard saved it, the controller pushed it and the
Echo stored it. Nothing ever read it back: the internal accessor every
consumer goes through was a hand-written copy that did not carry this one
field, so the code deciding whether to ask shairport-sync for volume messages
always saw "unset" and never asked. The feature has been inert since the day
it shipped, with every panel reporting it as on.

Turning it on now does what it says: the slider in the iPhone's AirPlay
control changes the Echo's own volume, so spoken answers get louder and
quieter with it, and the ring shows the level like any other volume change.
Off by default, and unchanged when off.

**Requires the `endpoints-v1.1.0` shairport-sync**, which the controller
installs by itself when the setting is on.

A test now fails if any future setting is stored and then dropped the same
way — the failure had no symptom other than the feature quietly doing
nothing.

## 2.27.0-fx.1

A replaced streaming binary is actually used, and music played from Music
Assistant lands on time.

### A replaced streaming binary is actually used

Installing a new librespot or shairport-sync over one that was already running
left the Echo running the old program — a replaced file does not change what a
running process is executing. The Echo can now be asked to restart just that
endpoint, so the binary you installed is the one running.

It refuses while somebody is listening to it, and says so rather than cutting
the music off.

### Sendspin audio no longer settles a beat behind

Music Assistant tells each speaker the exact instant to play every chunk, and
the Echo aims for it by measuring how much audio is still ahead in its own
pipeline. It was only counting half of it — the part the sound hardware knows
about, not the buffer in front of that — so it aimed at the wrong moment,
corrected towards the wrong moment, and stayed there.

On its own that is latency you would probably not name. In a group with any
other speaker it is an echo, and nothing on the Echo reported anything wrong,
because every number it had agreed with itself.

### What is required of you

Nothing. If you use Music Assistant groups, this is the update to take.

## 2.26.0-fx.1

The AirPlay slider can move the Echo's own volume.

### What's new

Turning the volume down in the AirPlay control on a phone did nothing to the
Echo. The receiver was quietly turning the audio down inside itself, so the
Echo's volume, its ring and Home Assistant all stayed exactly where they were
while the phone believed it was in charge — and the quietening threw away
resolution the speaker's own volume control would have kept.

There is now a setting for it, under Streaming: **AirPlay volume moves this
Echo**. With it on, the slider sets the Echo's volume, flashes the cyan volume
ring the way a button press does, and is remembered like any other volume
change. Muting on the phone reaches actual silence rather than "very quiet".

**It is off by default, and the reason is worth reading before you turn it
on.** An Echo has one volume, shared with the assistant. Turn AirPlay down to
20% and the assistant's next spoken answer is at 20% too. That is arguably
what "set the device volume" means, and it is what was asked for — but it
should be your decision rather than a surprise, so it is a switch.

Takes effect when AirPlay next starts, so toggle AirPlay off and on after
changing it.

### What is required of you

Nothing, unless you want it. This also needs the rebuilt shairport-sync from
the endpoints release — the previous build could not report volume at all.
Install it from the device's Updates tab, or let the automatic fetch do it.

## 2.25.0-fx.1

The Echo remembers where its controller is, and says whether Spotify and
AirPlay are actually running.

### What's new

**This is the fix for "the Echo disappears after an update and only comes back
when I unplug it."**

When the Echo restarts — which every firmware update does — it had no memory
of the controller it had been talking to seconds earlier, and had to find it
again by broadcasting on the network. After a restart that broadcast search
often finds nothing, for minutes, while the Echo sits there with a perfectly
good network connection. Pulling the plug fixed it, because a full reboot
repairs whatever the restart broke.

Measured on a device, the first boot of the previous release, from the log
that now survives a power cut:

```
16:34:39  v2.24.0-fx.1 starting
16:35:58  no controller for 1m15s — 4 browse rounds, wlan0=192.168.178.140
16:40:18  no controller for 5m35s — 8 browse rounds, wlan0=192.168.178.140
16:45:00  (reboot) — connected within seconds
```

The firmware started correctly. The network was fine and the Echo's own
address is right there. Only the *finding* was broken, and the same
restart-then-reboot pair appears six times in that one day.

So the Echo now writes down the controller's address whenever it registers,
on storage that survives both a reboot and an update, and tries that address
first when it starts. A restart reconnects in seconds without broadcasting at
all.

If the controller has genuinely moved, the remembered address simply does not
answer within three seconds and the Echo searches for it exactly as before —
so this can cost three seconds and never a wrong answer. The address is
written only when it changes, because that storage cannot be replaced.

The log also now says **which** of the two failed: a remembered address that
does not answer means the network, and no answer to a broadcast while the
address does answer means the broadcast. Those want opposite fixes and
previously read the same.

### Spotify and AirPlay now say whether they are running

The dashboard could tell you librespot and shairport-sync were **installed**.
It could not tell you whether they were running, and those are not the same
thing — an Echo can have the right file, of the right size, marked executable,
and still appear in no AirPlay list at all. That happened for two hours on a
real device: a leftover copy from before an update was still holding the
network port, so every new attempt gave up immediately, and every screen said
it was fine.

The Echo now reports, every thirty seconds, whether each one is actually
running, how long it has been up, and — if it is not — how many times it has
tried to start and why the last attempt ended. The streaming settings show it
directly: *"shairport-sync: running — up 2h"*, or *"shairport-sync: NOT
running — 118 start attempts — last exit: exit status 1"*.

An Echo on older firmware, and an Echo that has only just connected, both say
nothing rather than claiming something is down. Being wrong in that direction
is how a warning becomes one people learn to scroll past.

### What is required of you

Nothing. The remembering starts one update after this one — this release is
the one that begins writing the address down.

## 2.24.0-fx.1

The Echo now keeps a record that a power cycle cannot erase.

### What's new

**When an Echo cannot find the controller, there is no way to ask it why.**
The device's own log lives in memory, so pulling the plug — the only thing
left to try — erases it. Its shell runs through the controller, so with the
controller missing there is no shell either. Four restarts on one day ended
that way, each after 8 to 30 minutes of an orange pulsing ring, and each took
its explanation with it.

The firmware now writes the few things worth keeping to the same persistent
file the start-up script already uses, on storage that survives a power cut
and an update. Four kinds of line: which firmware version actually started,
a controller that cannot be found (with the device's own IP address, which is
what separates "this Echo is off the network" from "this Echo is on the
network and the controller is not answering"), a controller that is found and
never accepts the connection, and a speaker Android will not hand over.

A working device writes **one line per start** and nothing else. Fault lines
are spaced out deliberately — after one minute, then five, fifteen, thirty,
and half-hourly after that — because the storage they go to cannot be
replaced and these faults can last all night. Anything shorter would wear the
flash of every device that ever restarts, and every ordinary restart is
finished inside that first minute.

Each fault also writes one line when it clears, so the file says how long it
lasted rather than only that it happened.

### What is required of you

Nothing. If your Echo goes quiet and does not come back, the file is already
waiting — the controller collects it by itself after a failed update, and it
is in a support bundle. Pull the plug as you always would; the record is what
survives it.

## 2.23.0-fx.1

The Echo can now say what went wrong.

### What's new

**Until now, when something failed on the device, the reason stayed on the
device.** The Echo writes its log to memory, and the only thing it ever sent
onward was a periodic memory summary. So a receiver failing to start every
minute for two hours was visible only to somebody willing to open a root shell
on their own hardware — which is exactly what diagnosing this week's AirPlay
fault took.

Failures and a few lifecycle lines are now forwarded to the controller and
appear in its log, where they can be read without touching the device, and are
included in a support bundle. Everything still goes to the device's own log
unchanged; this adds a copy of the lines worth reading.

It is deliberately rationed — six lines a minute — because the same connection
carries the health checks that decide whether the Echo is considered online,
and flooding it would break the thing it reports on. When lines are held back,
the next one through says how many.

### What is required of you

Nothing. If you report a problem after this, the answer is far more likely to
be in a support bundle already.

## 2.22.0-fx.1

AirPlay and Spotify Connect survive an update.

### What's new

**After every update the Echo vanished from the AirPlay list, and came back
only after being unplugged.** This is what that was, and it was not about the
network announcement at all.

The Echo runs AirPlay and Spotify Connect as separate programs. Updating the
firmware restarts the firmware — but not those two, which keep running and keep
holding the network ports their protocols are defined on. The new copy then
cannot claim the port, gives up immediately, and tries again a minute later,
for ever. Nothing is announced because nothing is running.

Each start now takes the ports back from a leftover copy before starting its
own. That also repairs a device already stuck in the loop, which is every
device that has been updated — no power cycle needed. The programs are stopped
on the way down as well, but that is the tidy half rather than the fix: it
cannot run if the firmware is killed outright or crashes.

**A device with a cable in the headphone socket no longer fights Android for
the speaker.** Android keeps the speaker for itself while a plug is present,
and since 2.20.0 the firmware asked for it back every few seconds — for ever,
on a device where the answer was never going to change. That worked out at
stopping an Android system service roughly every 2.6 seconds, all day. It now
asks a few times and then settles into a slow retry, so a plugged-in Echo is
quiet about it and picks the speaker up promptly if it does become free.

**A device whose speaker Android will not release no longer floods its own
log.** Since 2.20.0 such a device runs normally and stays silent, which is
deliberate — but it was reporting the refusal for every fragment of audio,
about twenty times a second, into a log held in memory. That crowded out the
very lines needed to explain it. It now says so once every few seconds and
counts what it suppressed.

### What is required of you

Nothing. If AirPlay or Spotify were missing since your last update, they come
back on this one without unplugging anything.

## 2.21.0-fx.1

AirPlay is about a second quicker.

### What's new

**Roughly a second of the AirPlay delay was ours, and it is gone.** The
speaker fills about a second of audio before it starts playing anything. That
cushion exists for music sent by the controller over WiFi, where a two-second
network stall used to punch an audible hole in a track — but AirPlay and
Spotify Connect run as programs on the Echo itself and hand their audio over
a pipe, with no network in between. There was nothing for the cushion to
absorb, and because both of those pace themselves in real time, the delay
never went away after the first second: every sample waited behind it.

Those two sources now start after about 170 milliseconds instead. Music sent
from Home Assistant is unchanged and keeps the full cushion.

**AirPlay is also told what the Echo adds behind it**, so it hands the audio
over correspondingly earlier and the sound lands when your phone intended.
This is the smaller half of the win, and the direction of the correction comes
from shairport-sync's documentation rather than from a measurement on real
hardware — if the delay gets slightly worse rather than better, that is the
sign to flip, and it can be corrected on a device without a new firmware.

What remains is AirPlay's own protocol delay of about two seconds, which is
imposed by the sender and is not ours to shorten.

### What is required of you

Nothing. If music from Home Assistant develops gaps it never had, that is the
one change that could cause it — tell us, because it would mean the cushion is
being applied to the wrong source.

## 2.20.0-fx.1

The Echo comes up even when the speaker does not.

### What's new

**2.19.0-fx.1 did not fix it.** That release made the device ask Android
again, repeatedly, to hand back the speaker while it waited — which wins the
race most of the time. It still lost it, and the device still had to be
unplugged.

So the device no longer waits for the speaker before doing anything else. The
controller connection, the network announcement, the buttons, the mute and the
LED ring all start straight away, and the speaker opens behind them, trying
again every few seconds until it succeeds. Losing that race now costs the
sound rather than the whole Echo — and the ring shows its orange
no-controller pulse instead of staying dark, which is the difference between
a device you can diagnose and one that looks broken.

This also stops depending on the diagnosis being right. If something other
than Android's media service is holding the speaker, the Echo still comes
back; it simply stays silent and says so in its log.

### What is required of you

Nothing. If a device is reachable but silent after an update, that is this
change working — give it a few seconds, and tell us if the sound does not
return.

## 2.19.0-fx.1

The Echo comes back on its own after an update.

### What's new

**After an update the device stayed dark until it was unplugged.** The
firmware restarted correctly every time — the supervisor log shows it — and
then never came back online, with the ring not even showing the orange
no-controller pulse.

It never got that far. The speaker is opened before anything else starts, and
Android's media service takes it for itself when a plug is in the jack. At a
cold boot that service is still starting and lets go in a fifth of a second;
after an update it is fully up, and the one request to release it had already
been spent. The open then waits for ever, and mDNS, the controller connection,
the buttons and the LEDs are all behind it. The device now asks again while it
waits, which is what makes an update behave like a power cycle.

**A volume press on a muted device turned the ring red.** A leftover of the
rule that mute owns the ring, which went away when the ring became Home
Assistant's — the microphone button's own LED is the mute indicator now. It
painted over whatever colour Home Assistant had set, and Home Assistant was
never told.

### What is required of you

Nothing. If an update still leaves the device dark, unplug the jack before
starting the next one and tell us — that narrows it to the same cause rather
than a new one.

## 2.18.0-fx.1

Two fixes for the streaming endpoints, both found on a real device.

### What's new

**Home Assistant said the Echo was playing AirPlay long after it had
stopped.** The Audio and Audio Source entities from 2.17.0-fx.1 read
`airplay` for as long as the device stayed up, even with nothing playing and
the connection dropped.

The plane was only ever given back when shairport-sync *exited* — and it is a
daemon that runs continuously so the Echo stays in the AirPlay list. When a
phone disconnects it simply stops sending audio, so nothing was released. The
claim now expires after two seconds of silence and is taken again with the
next note. Spotify Connect had the identical fault and is fixed with it.

**The Spotify build could never advertise itself.** librespot was compiled
without `with-libmdns`, which is one of its own default features and the whole
of how a speaker appears in the Spotify app. It ran perfectly, `spotifyEnabled`
was on, the Echo was simply never in the list — and turning the setting off and
on could not help, because there is no announcement to resend.

### What is required of you

**Rebuild and reinstall librespot** if you use Spotify Connect —
`device/librespot/build.sh`, then Updates → Streaming endpoints. The firmware
update alone does not fix it; the fault is inside the binary you installed.
The build script now refuses to produce another one like it.

Nothing is required for the AirPlay fix beyond this update.

## 2.17.0-fx.1

The Echo now tells the controller when it is playing something of its own.

### What's new

**Spotify Connect, AirPlay and Sendspin were invisible to Home Assistant.**
All three play from programs running on the Echo — no audio passes through the
controller — so Home Assistant's media player reported idle over music that
was audibly playing.

The firmware now reports which source owns its speaker, both on every handover
and on the register message, so a reconnect mid-track does not read as
silence. The controller turns that into two Home Assistant entities, **Audio**
and **Audio Source**; see the controller's own notes for the automation this
was built for.

Nothing here changes what the speaker does or how it sounds. It is one small
message on a transition, and the entities only appear once the controller is
on 2.26.0-fx.1 or newer.

### What is required of you

Nothing beyond the update. The two entities appear on their own once both
halves are new enough.

## 2.16.0-fx.1

The headphone jack works, and the Echo finally knows what time it is.

Everything upstream shipped after v2.14.0, on top of the fork's own
v2.15.0-fx.1.

### What's new

**The external jack was silent, and now it is not.** Its output stage sits at
the FLOOR of its range whenever a plug goes in — on a stock Dot, Amazon's
audio software raises it; nothing of ours ever did. So the jack was not
broken, it was at minimum gain, which is why it read as "the jack does not
work" and survived for months. The same omission from the other side: a Dot
booted with a cable already in played out its internal speaker. Both are
handled now, in both directions and at startup.

**The Echo takes the time from the controller.** These devices boot with a
nonsense clock and no battery, and until now nothing corrected it. Needs
controller 2.24.0-fx.1 or newer, which is the half that sends it.

**The ambient light sensor stops flooding the crash log.** It was writing to
the one channel that survives a reboot, which is the channel you need
readable when something has gone wrong.

**The codec's own audio routes are brought up.** This changes nothing on a
normal Echo and matters enormously if one ever runs without Amazon's
software: the audio HAL had been silently configuring the codec all along,
and nothing in our firmware ever did. Without it both the microphones and
the speaker come up powered down.

### What you need to do

Nothing. The jack fixes take effect on their own; the clock needs the
matching controller.

Spotify Connect and AirPlay are still announced and still unusable — the two
programs they need have never been built. See issue #16.

### Updating

The device keeps its previous binary in the other slot and rolls back to it
on its own after three fast exits, so a bad update costs a reboot rather than
a device. Update one Echo first and listen to it before doing the rest.

## 2.15.0-fx.1

The Echo can now play music that never touched the controller, and the LED
ring is a Home Assistant light.

First firmware release from the FelixTechgiti fork. It contains upstream's
v2.14.0 in full, plus the work below. The `-fx.1` suffix keeps fork tags from
colliding with upstream's; it has no other meaning.

### What's new

**The ring is an HA light.** Every LED except the one under the microphone
button is yours — colour, brightness, and three notification effects (Notify,
Alert, Sweep) selectable as light effects. Voice states still outrank it: the
light decides the RESTING colour, not what you see mid-turn. The mute LED
never changes hands.

**Mute from Home Assistant, one way.** A switch that only closes. Turning it
on mutes the microphone; turning it off does not unmute it — that stays a
physical act at the device, because the red LED under the button is a promise
and nothing over the network should be able to break it while the LED still
makes it.

**Streaming the device does itself** — Sendspin (Music Assistant groups),
Spotify Connect and AirPlay, each off by default under Config → Streaming.
Home Assistant always wins the speaker; a local source is ended rather than
starved when it does.

**The output chain runs on the device**, post-mix, so one limiter finally
sees voice and music summed and a tone change is heard in ~43ms rather than
~4s. Pair this with controller 2.23.0-fx.1 or newer — an older controller
shapes the audio as well, which is two limiters in series and audibly wrong.

### What you need to do

**Spotify and AirPlay need a binary that is not in this release.** The
firmware reports `not_installed` and the dashboard disables both toggles with
the reason, rather than offering a switch that saves and plays nothing. The
build recipes are in `device/librespot/` and `device/shairport/` and have not
been run yet.

**AirPlay is CLASSIC AirPlay**, not AirPlay 2. The dashboard says so.

**Sendspin has never completed a handshake against a live Music Assistant.**
The protocol is implemented and tested against itself; the first real connect
is still owed. It is off by default.

### Updating

Nothing is required of you beyond pressing Update. The device keeps its
previous binary in the other slot and rolls back to it on its own after three
fast exits, so a bad update costs a reboot rather than a device. Update one
Echo first and listen to it before doing the rest.
