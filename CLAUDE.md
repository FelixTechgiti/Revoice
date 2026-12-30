# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

It holds the rules. The why behind them (incidents, measurements, worked
examples, dates) is in `docs/history/root.md` under the same headings; read
the matching section there before changing that area or a rule.

**Before diagnosing a fault, reopening a decision or changing a default, grep
`docs/history/` and `JOURNAL.md` for the symptom, setting or function name.**
The stories behind the rules are no longer loaded; this is how they are found.
JOURNAL.md is an archive to 2026-10-25. **A finding that produces no commit**
(a measurement, a cause ruled out, a hardware fact) **goes in
`docs/history/<area>.md` as a dated bullet under the matching heading.**

## Arbeitsregeln für diesen Fork

**Dieser Abschnitt ist deutsch, alles darunter bleibt englisch**, und das ist
kein Stilbruch, sondern die billigere Hälfte einer Abwägung: Der Rest dieser
Datei ist geerbte Projektkenntnis, die mit Upstream merged. Eine übersetzte
Fassung wäre bei jedem Sync ein Vollkonflikt auf der ganzen Datei — derselbe
Grund, aus dem der Go-Modulpfad `github.com/wilbowes/EchoMuse` heißt. Neue
Regeln dieses Forks stehen hier; sie stammen aus `FelixTechgiti/FahrliX` und
gelten, weil sie dort jeweils etwas gekostet haben.

**Die drei, die am meisten kosten, wenn sie fehlen:** vor dem ersten Code
prüfen, ob es schon jemand tut (§1) · keine Backticks in einem Argument, das
die Shell ersetzt (§2) · dazusagen, WIE verifiziert wurde (§3).

### §1 Vor dem ersten Code: prüfen und anmelden

Mehrere Sitzungen können parallel an diesem Repo arbeiten. Doppelt gebaute
Arbeit ist der teuerste vermeidbare Fehler, weil eine fertige Lösung weg muss.

```bash
gh issue view <nr>                   # Zuweisung + Kommentare
gh pr list --state open              # offener PR dazu?
git fetch origin && git branch -r    # existiert schon ein Branch?
git log --oneline origin/main -15    # oft wird gemergt, ohne dass ein Branch bleibt
```

Dann **anmelden — zuweisen und kommentieren**. Die Zuweisung allein
benachrichtigt niemanden, der Kommentar tut es:

```bash
gh issue edit <nr> --add-assignee @me
gh issue comment <nr> --body-file /tmp/kommentar.md
```

- **Ohne Issue** nichts bauen, was größer als ein Einzeiler ist. Ein Issue
  anzulegen ist das Gegenteil einer Reservierung — es macht die Aufgabe erst
  sichtbar; also auch bei einem gerade selbst angelegten Issue anmelden.
- **Nach jeder längeren Pause erneut prüfen.** Ein „übernehme ich" von gestern
  ist keine Reservierung.
- **Die Prüfung gilt auch für Untersuchungen, nicht nur für Code.** Verdoppelte
  Diagnosezeit ist bei einem flüchtigen Fehler der teuerste Teil.
- **Ist es doch passiert: die gemergte Fassung gewinnt**, auch wenn die eigene
  für besser gehalten wird. Nicht drüberschieben — beisteuern, was ihr fehlt
  (Tests, Randfälle, Doku), und Abweichungen am Issue zur Diskussion stellen.
  Eine Gegenmessung, die der anderen widerspricht, ist mehr wert als eine
  zweite Lösung.

### §2 Backticks in Shell-Argumenten

**An jeder Stelle, an der die Shell den Inhalt ersetzt, führt sie Backticks als
Befehl aus** — doppelt gequotete Argumente und Here-Dokumente ohne
Anführungszeichen am Begrenzer. Die Bedingung ist das Ersetzen, nicht ein
bestimmter Unterbefehl: `gh issue comment --body`, `gh issue create --title`,
`git commit -m`, `python3 - <<PYEND` sind alle betroffen.

Das trifft dieses Repo härter als die meisten: Commit-Nachrichten und diese
Datei nennen fast nur Symbole, Pfade und Flags — also Backticks.

```bash
git commit -F nachricht.txt             # statt -m "… `Symbol` …"
gh issue comment <nr> --body-file datei.md
gh issue create --title 'Titel mit `Symbol`'   # einfache Anführungszeichen
cat > datei.md <<'EOF'                  # Begrenzer gequotet: nichts wird ersetzt
EOF
```

**Der Begrenzer darf im Text nicht vorkommen.** Er wird an jeder Zeile geprüft,
die genau so lautet — auch mitten in einem Codeblock. Ein Here-Dokument, das
mit `ENDE` schließt und das Wort `ENDE` in einem Beispiel enthält, endet dort,
und der Rest des Textes läuft als Shell-Befehle weiter.

Zwei Dinge, die man sonst nicht bemerkt:

- **Der Aufruf meldet Erfolg.** Der Schaden steht mitten im Text — aus einem
  Symbol wird die Ausgabe eines Befehls oder nichts. Also **hinterher
  gegenlesen**: `git log -1 --format=%B`, `gh issue view <nr> --json comments`.
- **Der Schaden kann auch ein Hänger sein.** Ein `gh`- oder `git`-Aufruf, der
  ungewöhnlich lange braucht, ist erst einmal ein Verdacht auf Backticks — der
  eingesetzte Befehl kann alles sein, auch etwas, das Dateien anfasst.
  Gegenlesen hilft dann nicht, weil nichts entsteht, was zu lesen wäre.

Vor dem Merge lässt sich das reparieren (`git commit --amend -F datei`,
`git push --force-with-lease`). Danach steht es in der Historie, und die ist
das Projektgedächtnis.

### §3 Was „fertig" heißt

**Immer dazusagen, WIE verifiziert wurde**, mit genau diesen Worten, damit sie
durchsuchbar bleiben:

| Formel | heißt |
|---|---|
| am echten Gerät verifiziert | auf einem gerooteten Echo durchgespielt |
| in CI verifiziert | `go test` / `pytest` / `go vet` gelaufen, keine Hardware |
| nicht verifiziert | nur gebaut, sonst nichts |

Die dritte wegzulassen, wenn sie zutrifft, ist schlimmer als ein roter Test:
Der nächste verlässt sich auf etwas, das nie geprüft wurde.

**Was nur am Gerät geht, wird ein Issue — kein Absatz im Chat.** Hardware ist
hier die Ausnahme, nicht die Regel: Die Testsuiten decken absichtlich nur die
reinen Logikmodule ab (siehe „Build and test quickref" unten), und der Rest
lässt sich auf keinem Rechner beantworten. Ein Befund, der im Chat bleibt, ist
verloren, sobald die Sitzung endet — und genau der wird gebraucht, wenn jemand
das Gerät gerade in der Hand hat. Das Issue nennt: woran man Erfolg erkennt,
woran Misserfolg, und was bei einem Fehlschlag mitzubringen ist.

### §4 Git

- **Vor JEDEM Push `git fetch origin`**, nicht nur zu Sitzungsbeginn.
- **Für neue Arbeit immer ein neuer Branch ab aktuellem `main`**, und nach
  einem Merge **nie** weiter auf denselben Branch pushen. GitHub hält den PR
  für abgeschlossen; neue Commits hängen dann ohne offenen PR daran.
- **Branches nach dem Merge löschen** (`gh pr merge --delete-branch`). Am
  2026-09-12 gemessen: **114 Remote-Branches, 101 davon längst in `main`
  gemergt.** Ein liegengebliebener Branch mit überholten Fassungen ist eine
  Falle — wer daraus später einen PR öffnet, überschreibt die bessere Lösung.
  **Ob eine Sitzung das selbst kann, hängt an ihrer Anmeldung** — siehe die
  Tabelle in der Regel weiter unten. Mit der `gh`-Anmeldung dieses
  Arbeitsplatzes geht es. Wo der `403` kommt, beim Merge in der Weboberfläche
  löschen oder am Ende der Sitzung dazusagen, welche Branches offen sind —
  sonst wächst die Liste genau so weit wie schon einmal.

  **Die Bedingung ist GEMERGT, und beim selben Aufräumen wurde sie
  überschritten**: 113 der 114 Refs fielen, aber nur 101 waren gemergt. Ein
  gemergter Branch ist eine Kopie von etwas, das in `main` steht; ein
  ungemergter ist die **einzige** Kopie seiner Arbeit. Vier davon sind in
  offenen Issues benannt (#111, #112, #113, #114), jedes mit dem Satz „lebt nur
  auf dem Branch X" — und X gibt es seitdem nicht mehr.

  Verloren ist nichts, und das ist nachgesehen statt angenommen: die
  Tip-Commits lösen über die API weiterhin auf und ihre Bäume lassen sich
  vollständig lesen (`GET /repos/:o/:r/contents/<pfad>?ref=<sha>`).

  **Ob `git fetch origin <sha>` eine unerreichbare SHA holt, hängt wieder an
  der ANMELDUNG** — dieselbe Bedingung wie beim Schreiben, einen Absatz
  weiter unten, und hier zum zweiten Mal zu weit aufgeschrieben worden. Mit
  der `gh`-Anmeldung dieses Arbeitsplatzes geht es: gemessen an `c2e8d4a`
  (Spitze eines gelöschten Branches, beweisbar kein Vorfahr von `main`) in
  einem frischen leeren Klon, am 2026-09-12 und am 2026-09-13 erneut. Wo es
  nicht geht, bleibt der API-Lesepfad oben.

  Das zählt, weil #111–#114 SHAs als Wiederherstellungsweg nennen: Ein Satz,
  der diesen Weg für tot erklärt, kostet den nächsten die Arbeit, die dort
  archiviert ist.

  Ein Commit ohne Ref hängt trotzdem daran, dass GitHub nicht aufräumt. Wer
  so einen Branch löscht, hält die SHA in einem Issue fest; wer daraus wieder
  Arbeit macht, legt zuerst wieder ein Ref an (`git push origin
  <sha>:refs/heads/archive/<name>`, mit der `gh`-Anmeldung des
  Arbeitsplatzes — über den Proxy einer Sitzung ist der Ref-Schreibpfad
  geblockt, auch der, den `create_branch` nimmt).

  **Und `git branch -r --merged` beantwortet die Bedingung nicht allein**: Ein
  per SQUASH gemergter Branch taucht dort nie auf, weil sein Tip kein Vorfahr
  von `main` ist — GitHub markiert den PR trotzdem als merged und lässt den
  Branch stehen, wenn niemand `--delete-branch` gesagt hat. Am 2026-09-13 war
  `fix/134-emos-wizard-advice` genau das: Inhalt in `main`, Tip kein Vorfahr.
  Die Frage ist also „steckt der Inhalt in `main`" und nicht „sagt `--merged`
  ja" — bei einem Squash antwortet der PR, bei einem Merge-Commit die
  Vorfahrenschaft.
- **Ein PR, der ein Issue erledigt, schließt es**: `Closes #nnn` im Rumpf, nicht
  „Relates to #nnn". GitHub schließt nur bei den Schlüsselwörtern.

  **Und die Schlüsselwörter sind englisch, der Rumpf nach §6 deutsch** —
  eine Reibung zwischen zwei Regeln hier, und sie fällt in die stille
  Richtung. „Schließt #432" liest sich wie die Erfüllung dieser Regel und
  tut gar nichts; GitHub sucht `Closes`, `Fixes`, `Resolves` und deren
  Formen und sonst nichts. Am 2026-12-30 blieben #344 und #432 nach ihrem
  Merge offen, beide mit „Schließt" im Rumpf.

  Das Schlüsselwort ist ein Token, kein Satz: Es bleibt englisch, auch
  mitten im deutschen Text. Und weil ein Fehlschlag hier nichts rot macht,
  gilt die Gegenprobe aus §2 auch dafür — nach dem Merge nachsehen, ob das
  Issue wirklich zu ist. Ein Fehler,
  der längst behoben ist und offen dasteht, wird als nächstes priorisiert — und
  das trifft ausgerechnet die heikelsten Punkte, weil die zuerst gebaut werden.
  Bleibt ein Teil übrig, schließt der PR das Issue trotzdem, und der Rest wird
  ein neues Issue; ein halb erledigtes offenes Issue verrät niemandem, was
  daran noch fehlt.

  **Und dasselbe Schlüsselwort wirkt ÜBERALL im Text, in jeder Funktion.**
  GitHub sucht das Muster, nicht die Aussage: eine Frage, eine Verneinung, ein
  Zitat, eine Erklärung des Fehlers — alles gleich. Am 2026-09-12 hat das
  #142 **zweimal** geschlossen, und der zweite Fall ist der lehrreiche:

  | Versuch | wo | Text |
  |---|---|---|
  | 1 | PR-Beschreibung | das Schließwort mit `#142`, als rhetorische Frage, mit „**Nein**, bleibt offen" dahinter |
  | 2 | Squash-Nachricht | **dasselbe, in Anführungszeichen, als Beleg dafür dass Versuch 1 das Issue geschlossen hat** |

  Die Regel stand nach Versuch 1 schon hier — als „nicht in einer Verneinung",
  und das war zu eng. Der Fehler wurde beschrieben, indem er wiederholt wurde.
  Dieselbe Form wie die Tag-Regel und die Branch-Regel weiter unten: der Fall,
  an dem gemessen wurde, statt der Bedingung.

  Praktisch heißt das: **das Wort gar nicht tippen, außer man meint es.** Ein
  Issue, das offen bleiben soll, wird ohne Schlüsselwort genannt („#142 bleibt
  offen — dies ist Spur 3 von dreien"). Wer den Fehler dokumentieren muss,
  umschreibt das Muster, statt es zu setzen. In dieser Datei ist es harmlos —
  Dateiinhalt schließt nichts; **gefährlich sind nur Commit-Nachricht und
  PR-Beschreibung**, und das sind genau die beiden Stellen, an denen man beim
  Erklären zitiert.

  Und weil der Aufruf Erfolg meldet, gilt §2s zweite Hälfte auch hier:
  **nach jedem Merge nachsehen, welche Issues er geschlossen hat.** Beim
  zweiten Mal stand die Regel schon da und wurde nicht befolgt — die Prüfung
  kostet einen Aufruf und ist das Einzige, was den Fehler sichtbar macht.

- **Ein Merge nach `main` kann fremde offene PRs still brechen** — sie zweigen
  von einem älteren Stand ab, und Git meldet den Konflikt erst dem, der später
  rebast. Wer eine Datei groß umbaut, prüft danach, wer dieselbe Datei anfasst:
  `gh pr list --json number,headRefName,files`.
- **Was eine Sitzung an einer Ref schreiben darf, hängt an ihrer ANMELDUNG,
  nicht daran, dass sie eine Sitzung ist.** Nur Anlegen und Fortschreiben geht
  überall; alles andere wird von GitHub mit `403` auf `git-receive-pack`
  abgelehnt — und die Fehlermeldung nennt das nicht: Git meldet `the remote end
  hung up unexpectedly`, den 403 sieht nur, wer `GIT_CURL_VERBOSE=1` setzt.

  Zwei Messungen vom 2026-09-12, beide an diesem Repo, mit
  **unterschiedlichem Ergebnis** — deshalb steht hier die Anmeldung und nicht
  „eine Sitzung":

  | Anmeldung | Tag anlegen | gemergten Branch löschen |
  |---|---|---|
  | GitHub-App-Installationstoken (Sitzung über die Weboberfläche) | `403` | `403` |
  | `gh`-Keyring-Anmeldung dieses Arbeitsplatzes (`repo`, `read:org`, `gist`) | nicht gemessen | **ging** — 113 Branches gelöscht, die Liste von 114 auf 1 gebracht |

  **Für Tags ist der Weg `cut-release.yml`**, beschrieben unten unter
  „Releasing on this fork" — erst dort lesen, nicht am Tag herumprobieren.
  Fürs Löschen gilt: erst versuchen, und nur wenn der 403 kommt, die
  Weboberfläche nehmen. Eine Sitzung, die es könnte und es aufgrund dieser
  Regel nicht tut, händigt jemandem eine Liste von Knöpfen aus — genau das,
  was weiter unten bei `cut-release.yml` als Fehler benannt ist.

  **Hier stand am 2026-09-12 kurzzeitig „eine Sitzung darf nur anlegen und
  fortschreiben", und das war zu weit** — dieselbe Form wie die Tag-Regel, die
  es korrigiert hat, nur eine Ebene höher: Es nannte den Fall, an dem gemessen
  wurde, statt die Bedingung. Die Bedingung ist das Token.

### §5 Urheberschaft: kein Claude, in keinem Feld

**Autor dieses Forks ist Felix Walser.** Entschieden am 2026-09-12; die
Historie soll das abbilden, nicht das Werkzeug.

**Die Bedingung ist die Zuschreibung, nicht der Trailer.** Der Trailer ist nur
die Stelle, an der es am häufigsten auffällt; betroffen sind vier Felder, und
jedes hat eine Selbstprüfung, die einen Aufruf kostet:

| Feld | Selbstprüfung |
|---|---|
| Commit-Autor | `git log -1 --format='%an <%ae>'` |
| Trailer in der Nachricht | `git log -1 --format=%B` |
| Autor von Issue, PR und Kommentar | `gh api user --jq .login` — **vor** dem Anlegen |
| Squash-Nachricht beim Merge | Titel und Rumpf selbst setzen |

**Die dritte Zeile prüft niemand**, weil sie sich nicht wie Urheberschaft
anfühlt: Ein Issue ist keine Arbeit am Code. Es steht aber in derselben Liste,
und dort ist der Autor das Erste, was dasteht.

**Das überschreibt die Voreinstellung der Sitzung.** Claude Code trägt von sich
aus `Co-Authored-By` in Commits und einen „Generated with Claude Code"-Hinweis
in PR-Beschreibungen ein; hier nicht. Und `git config user.name` entscheidet es
nicht: Eine Sitzung, die über die GitHub-App arbeitet, bekommt ihre Identität
aus dem Installationstoken.

**Rückwirkend wird nichts umgeschrieben.** Am 2026-09-12 gemessen: 16 der
letzten 30 Commits tragen `Claude <noreply@anthropic.com>` im Autorenfeld, 27
der letzten 50 einen Trailer. Das bleibt stehen — die Historie ist das
Projektgedächtnis, und ein Rewrite von `main` träfe jeden Klon.

### §6 Sprache

Zwei Sprachen, und die Trennung läuft nicht nach Geschmack, sondern danach,
**wer es liest**: Nutzer deutsch, wer am Code arbeitet englisch. Das ist nicht
neu entschieden, sondern der Stand, den dieser Fork sich schon gegeben hat —
am 2026-09-12 an den Dateien selbst nachgesehen:

| Deutsch — für Nutzer | Englisch — für die Arbeit am Code |
|---|---|
| Chat | Issues, PR-Titel und -Kommentare |
| Commit-Nachrichten und PR-Beschreibungen | dieser Abschnitt ausgenommen: der Rest dieser Datei, `device/CLAUDE.md`, `controller/CLAUDE.md` |
| `README.md`, `docs/` | `SETUP.md`, `EM_CONTROLLER_SPEC.md` — Referenz, keine Anleitung |
| **beide** `CHANGELOG.md` — wer sie liest, entscheidet über ein Update | |
| dieser Abschnitt | Code, Kommentare, Log-Zeilen |
| | **jeder PR gegen `wilbowes/EchoMuse`** |

**Die Zeile darüber stand hier bis zum 2026-09-21 andersherum** — sie trennte
die beiden `CHANGELOG.md` und begründete das damit, dass der eine
Firmware-Notizen seien. An der Datei nachgesehen stimmte das nicht: seit
2.38.0-fx.1 ist jeder Eintrag in `device/CHANGELOG.md` deutsch, und das ist
richtig so, weil beide denselben Leser haben — jemanden, der entscheidet, ob
er ein Update auf sein eigenes Gerät schiebt. Die alte Begründung nannte, wo
die Datei erzeugt wird, nicht wer sie liest.

**Rückwirkend bleibt sie gemischt**, englisch bis 2.37.0-fx.1 und deutsch ab
2.38.0-fx.1, und das bleibt so: ein Changelog ist der Record und wird nicht
umgeschrieben. Das ist genau der Zustand, den der Absatz unten „schlechter als
eine Datei in der falschen Sprache" nennt — hier ist es der Preis dafür, dass
der Record steht, und nicht das Ergebnis einer halben Übersetzung.

**Wo der Bestand schon eine Sprache hat, gewinnt der Bestand.** Die offenen
Issues sind englisch; eine deutsche Hälfte dazu macht die Liste unsuchbar, und
Suchbarkeit ist der einzige Grund, warum eine Sprache pro Feld überhaupt eine
Regel ist. Dieselbe Überlegung hält die beiden `CHANGELOG.md` auseinander,
obwohl sie gleich heißen — der eine wird von jemandem gelesen, der ein Update
erwägt, der andere von jemandem, der Firmware baut.

**Eine Datei wird nicht nebenbei übersetzt.** Eine halb übersetzte Datei ist
schlechter als eine in der falschen Sprache, weil sie sich beim Suchen wie zwei
Dateien verhält. Wer umstellt, stellt die ganze Datei um und sagt es im
Commit.

- Umlaute richtig schreiben, keine Ersatzschreibweisen (`ae`, `oe`, `ss`).
- **Bei Unsicherheit lieber fragen als raten** — aber erst alles erledigen, was
  von der Antwort nicht abhängt.

### §7 Umgebung: Windows

Der Arbeitsplatz ist `O:\Claude-Projekte\Revoice` unter Windows; gebaut und
gefahren wird auf Linux (Compiler-Image, CI, Controller-Container).

**Zeilenenden regelt `.gitattributes`, keine `core.autocrlf`-Sonderlocke** —
sonst entstehen Commits, die nur Zeilenenden umstellen. Der Fall, der hier
wehtut, ist aber der andere und war am 2026-09-12 messbar da: Ohne
`.gitattributes` und mit `core.autocrlf=true` sagte `git ls-files --eol`
`i/lf w/crlf` für **jedes** Skript, also auch für
`controller/device_payloads/revoice-debloat.sh`. Im Arbeitsbaum begann es mit
`#!/system/bin/sh` plus CR — ein Interpreter, den kein Gerät hat.

Produktiv trug das nichts aus, weil der Controller die Payloads aus dem auf
Linux gebauten Image liest. Es trägt aus, sobald eine Sitzung eine Datei aus
**diesem** Arbeitsbaum aufs Gerät schiebt oder byteweise vergleicht — und der
Fehler meldet sich als „not found" für eine Datei, die dasteht.

**Die allgemeine Form: Eine Datei, die auf dem Gerät oder im Container gelesen
wird, darf keine Zeilenenden dieses Rechners tragen.** `.gitattributes` hält
das seit dem 2026-09-12 für Skripte, Payloads und `emos/`.

### §8 Regeln schreiben und wo was hingehört

- **`JOURNAL.md`** und beide `CHANGELOG.md` sind der Record und werden nicht
  rückwirkend umgeschrieben.
- **Issues**: alles Offene, alles, was jemand tun soll. **Keine zweite Liste in
  einer Datei daneben** — zwei Fassungen sind zwei Wahrheiten, und die zweite
  wird falsch, ohne dass etwas rot wird.
- **Commit-Rumpf und PR-Beschreibung**: Problem, Lösung, Verifikation. Lieber
  ausführlich; das ist die Projekthistorie.
- **Code-Kommentare: nur das Warum.** Kein Nacherzählen von Vorfällen und keine
  Daten — die stehen in der Commit-Historie, und ein Verweis dorthin veraltet
  nicht.
- **Ein Verweis auf eine Ansicht, ein Label oder einen Filter ist eine
  Behauptung über einen Zustand außerhalb dieses Repos, und die veraltet
  still** — anders als Code, den ein Test hält. Wer sich darauf verlässt, sieht
  einmal nach, ob es das noch gibt und noch alles zeigt.

**Eine Regel muss den allgemeinen Fall nennen, nicht den, an dem sie gefunden
wurde.** Wer hier etwas einträgt, schreibt die **Bedingung** hin, unter der sie
gilt („jede Stelle, an der die Shell ersetzt"), und den Fund nur als Beispiel.
Ein Beispiel ist schnell dazugeschrieben; eine zu enge Regel wird gelesen und
greift trotzdem nicht, weil der eigene Fall nicht wie der beschriebene aussieht.

**Und dieser Abschnitt selbst ist das, was ein Sync am leisesten löscht.** Am
2026-12-29 hat der Merge von 391 Upstream-Commits §1–§8 und „Releasing on this
fork" aus dieser Datei entfernt — 570 Zeilen, in einer Konfliktauflösung, ohne
dass irgendetwas rot wurde. Vier Tage lang galten die Regeln nur noch, soweit
jemand sie auswendig kannte. Gefunden wurde es nicht an einer fehlenden Regel,
sondern an zwei Verweisen, die ins Leere zeigten: „settled by §6 above" und
„§1–§8 above" standen weiter im englischen Teil, der mit Upstream merged.

Daraus zwei Dinge, und das zweite ist die allgemeine Form:

- **Ein Verweis über die Sprachgrenze hinweg ist der einzige Faden, an dem
  dieser Abschnitt hängt.** Er wird nicht entfernt, um „sauberer" zu sein — er
  ist der Alarm. `controller/tests/test_claude_md_fork_rules.py` hält beides:
  dass es die acht Überschriften gibt, und dass jeder `§N`-Verweis irgendwo in
  der Datei ankommt.
- **Eine Datei, die mit Upstream merged und Entscheidungen dieses Forks
  enthält, braucht einen Test, der die Entscheidung nennt** — nicht ihren
  Wortlaut, sondern dass sie noch dasteht. Dasselbe Muster wie bei
  `tests/test_pki_names.py`: eine Kopplung, die niemand angeheftet hatte.

## What this is

EchoMuse repurposes Amazon Echo Dot Gen 2 (FireOS 5 / Android 5.1, codename "biscuit") as an open-source voice assistant satellite:

- **`device/`** — Go binary that runs directly on the rooted Echo Dot
- **`controller/`** — Python asyncio WebSocket server that manages devices, runs wake word detection, and proxies to a voice pipeline
- **`oww_forge/`** — standalone Docker trainer for custom openWakeWord models (`oww_forge/README.md`). Prefer the published image (`forge-v*` → `ghcr.io/wilbowes/echomuse-forge`, `:latest` CUDA, `:latest-cpu`) to a local build; its Dockerfile's upstream pins must not move. `piper_voices.py`'s catalogue is **fetched, never hardcoded**.

Custom wake models upload via `/api/oww_models/upload` into `oww_models/` beside the DB, checked first by `em_oww_check` (loads in onnxruntime — not from aiohttp's `bytearray` — one float input `[N, T, 96]`, first output one score per frame, 0–1 on silence). Always score via `em_oww_models.prediction_key` (openwakeword keys by filename stem). Passing the check does not prove a model runs on an Echo's armv7 ORT: export a fixed `[1, 16, 96]` input, and put a new classifier architecture through `device/tools/oww_probe` on an Echo first.

## The name: Revoice, and what deliberately still says EchoMuse

The project was renamed from **EchoMuse** to **Revoice** on 2026-09-10, all
the way through: prose, UI strings, log channels, filenames, on-device paths
(`/data/local/etc/revoice`), the SQLite file (`revoice.db`), the published
image (`ghcr.io/felixtechgiti/revoice-controller`), the TLS server name
(`revoice-controller`), the emOS service entry (`svc_add("revoice", …)`) and
the `REVOICE_HOME_ASSISTANT_INGRESS` env var. Upstream is still called
EchoMuse; this fork is not.

**Four things kept the old name on purpose**, and each is a trap if
"finished the rename" is read as a reason to change them later:

- **The Go module path stays `github.com/wilbowes/EchoMuse`.** It is
  upstream's module path, it appears in every import line in `device/`, and
  it is invisible to users. Renaming it turns every weekly upstream sync into
  a full-file conflict on every Go file, permanently, in exchange for nothing.
- **Links to `github.com/wilbowes/EchoMuse/issues/...` stay**, because they
  are references to upstream's tracker, not to ours. So do
  `ghcr.io/wilbowes/echomuse-*` image references — those are images upstream
  publishes, including the digest-pinned base `ci.yml` scans against.
- **`JOURNAL.md` and both `CHANGELOG.md` files were not rewritten.** They are
  the record of what happened, and what happened happened under the old name.
  A changelog that claims Revoice shipped in v2.3.0 is a false record.
- **The `em_`/`EM_`/`emos`/`_emcontroller` short prefixes stay.** They are
  prefixes, not the name: renaming 47 Python modules, every import of them,
  every documented env var and the mDNS service type would break every
  existing `.env`, break discovery against fielded firmware, and change
  nothing anyone reads as branding.

**Three compatibility shims exist solely because of the rename**, and all
three are about files that the old name left on a device:

- `_sync_debloat` deletes `echomuse-debloat.sh` as it installs
  `revoice-debloat.sh`, and the wizard's install does the same. Magisk's
  `service.d` runs *every* script it finds, so a leftover means the debloat
  runs twice off two files that will drift.
- The wizard's init.rc patch treats `service echomuse` as already-patched.
  Without it, re-provisioning appends a SECOND service entry starting the
  same `start_server.sh`.
- The wizard's console-password clear removes BOTH
  `/data/local/etc/{revoice,echomuse}/console.pw`, and probes both. That
  block exists because the password record belongs to a PREVIOUS OWNER and
  emOS's init puts it in front of the console — so clearing only the new path
  on a device handed on from an EchoMuse install leaves the new owner locked
  out by exactly the password the step is there to remove.

None of it is dead code — delete it only once no device provisioned as
EchoMuse can reach this controller, which is not a date anybody can name.

**A fourth shim was MISSING, and it took the fleet down on 2026-09-11.** The
list above is of files the old name left on a device. What it did not cover
is the old name baked into a **certificate**, and that is the one that
bricks: `em_pki.TLS_SERVER_NAME` and the firmware's `tlsServerName` were
changed together, which is right for a fresh install and catastrophic for an
existing one, because the SAN is written into a leaf that PERSISTS in `tls/`.
A controller carried across the rename goes on presenting
`echomuse-controller` while firmware from v2.28.0-fx.1 demands
`revoice-controller` — so verification fails on every dial, and the device
had no fallback at all: it holds a CA, mDNS advertises `tls_port`, so it
redials wss for ever. There is no way to reach it, because its shell is
proxied by the controller it cannot connect to, and a power cycle changes
nothing. A device connected over wss on v2.27.0-fx.1 took v2.29.0-fx.1 and
never registered again.

Both halves are now fixed and both are worth keeping: `em_pki.server_names()`
presents BOTH names and `ensure_pki` re-issues the leaf **from the existing
CA** when the stored one is short a name (so no credential push is needed —
the CA is what devices pin, and rotating it would need the very link this
repairs); and `client.choosePlane` falls back to the plain plane after three
consecutive VERIFICATION failures, withholding the token, loudly, still
refused by `REQUIRE_DEVICE_TLS`. **The general rule: a constant that both
halves compare against is not renamed, it is ADDED TO** — and the test that
would have caught this (`tests/test_pki_names.py`) is a coupling nobody had
pinned, which is the reason to look for the unpinned couplings rather than
for more shims.

**The device also had no `em_devicepaths` of its own**, and the same rename
moved two files it keeps for itself: `controller.json` (the remembered
controller, so every updated device fell back to mDNS-only discovery — the
exact fault the cache exists to remove) and `state.json` (mute, silently
reset to unmuted). `device/internal/devicepaths` now reads the legacy
directory when the current one is empty and always writes the current one, so
each file migrates on its first write. Note the asymmetry with the controller
module, which WRITES both: the device is reading its own files, so a fallback
read is enough; the controller is pushing to somebody else's device and
cannot know which firmware will read it.

The upgrade is **not** transparent for an existing install: the database file,
the certificate SAN and the image name all changed. The procedure is in the
README's "Umstieg von EchoMuse" section, and it is the only place a user is
told to rename `echomuse.db` — losing that paragraph means somebody starts
with an empty fleet and does not know why.

## Who this file is for

It is checked in so that how the project is run can be seen (Wil, 2026-10-05),
and it is written for the maintainers' own sessions. If you are preparing a
contribution, or are an assistant working for someone who is:

- **The engineering rules apply to you**: capability negotiation, hardware by
  name, conforming to a spec and proving it, the listening rules.
- **The voice rules do not.** "Writing to people" and the
  `— Team EchoMuse (powered by Claude)` sign-off are for replies made on the
  project's behalf. Post as yourself. Never sign as Team EchoMuse, and never
  tell a user what the project will do.
- **Leave this file and the two directory-scoped ones out of your pull
  request.** We update them after a merge.

Written down because an assistant took the whole file as its own
instructions: five pull requests on 2026-10-04 were signed as the project,
a support reply on #712 read as an official answer, and #763 then rewrote the
sign-off rule itself.

## Where the detail lives

This file holds what is true across both halves. The depth sits in two
directory-scoped files, which load when you touch files in those trees — read
the relevant one before changing anything there.

- **`device/CLAUDE.md`** — building the firmware and the pinned compiler,
  the mic/audio pipeline, on-device wake word and asset distribution, the
  external audio jack, CPU topology and thermals, volume/mute persistence,
  the LED priority system, cgo.
- **`controller/CLAUDE.md`** — running the controller, the Home Assistant
  add-on and release channels, the ESPHome voice backend and HA entities,
  the output chain and ducking, schema migrations, config scoping, activity
  stats, support bundles, OTA, the emOS update, the provisioning wizard, the
  dashboard.

## Direction: portable, and not dependent on Amazon

**EchoMuse should run on more than one piece of hardware, with minimal change
per platform, and should not depend on Amazon's software to work.** Judge a
change by that. The Android surface in `device/` is about twenty call sites
(`tinymix`, `stop <service>`, `svc wifi`, `getprop`); the rest is ALSA, i2c,
evdev, sysfs and wpa_supplicant.

- **Prefer the Linux interface to the Android one**; isolate an unavoidable
  Android call rather than spread it.
- **Resolve hardware by NAME, not by number** — the wrong `event*` opens
  silently and leaves the buttons dead. Boards state their parts in
  `pkg/board` (`device/CLAUDE.md` → "Boards", `docs/boards.md`).
- **A change that makes a vendor blob necessary is going the wrong way**:
  at most a terminal opt-in for one platform. **Decline the direction, keep
  the findings** (PR #168).
- No Android build (LineageOS included) is the target: same vendor blobs.

Do not own the OS work, but do not prevent it: keep `pkg/led`, `pkg/mic`,
`pkg/speaker` and `pkg/buttons` honest as interfaces.

### emOS is the target, FireOS is the compatibility base

**"Should FireOS be dropped entirely" was asked on 2026-09-12 and answered no
— for now, and on distribution rather than on code.** The assessment and the
conditions that would change it are #120; this is the part that governs a
change while the answer stands.

The technical case for dropping it is real and is mostly **#117 / #141**: under
FireOS a plug in the headphone jack degrades the whole audio subsystem, the
controller sees `no mic frames for 10s` and tears down the satellite, and that
teardown is what users report as music stopping. Every register on both the
codec and the SoC is identical between audible and silent, so the live
hypothesis is Amazon's audio HAL — and **under emOS that hypothesis does not
exist**, with the line-out transition verified clean there on 2026-09-04.
Behind it sits everything that exists only to fight Android for hardware it is
not using: the `stop media` nudge loop, `waitForFreePcm`, `retryOpen`, the jack
drift reconciler, the debloat payload, the pm-hide list, `svc wifi`.

What forbids it today is not any of that:

- **emOS cannot ship a bootable image** — one carries the device's own kernel
  and DTBs, so only our own parts are published (the init, and emOS's WiFi
  tools) and each user assembles the image from their own boot partition.
  Dropping FireOS replaces a flash with a build step, for everybody.
- **amonet-biscuit v2.0.0 (10 September 2026) no longer closes the door, and
  that changed under us.** It replaces the bootloaders, after which FireOS 5
  does not boot. Until 0.5 emOS went with it, since our init was aarch64 and
  FireOS 6's kernel is 32-bit; emOS now builds for the architecture of the
  kernel it will run under and runs on both. So somebody following a third
  party's current instructions lands somewhere emOS supports — **on one
  measured boot and no completed install**, which is a different kind of
  answer from FireOS 5's.

  **This entry is worth re-reading before leaning on it**: it was the decisive
  argument for keeping the FireOS base, it stopped being true within four
  days, and nothing in this repository would have said so.
- **emOS is 0.5 — bench-proven, not field-proven.**

Two consequences for judging a change, and they are the whole point of writing
this down:

- **Design for emOS, then make it work on FireOS**, rather than the other way
  round. A path that only exists because Android is in the way is a workaround,
  not the design.
- **Say so at the call site when something is FireOS-only.** The cost of not
  doing it is not confusion now, it is that nobody can tell later which code
  leaves with FireOS and which was load-bearing all along — the same problem
  the rename shims have, where "delete it once no such device can exist" is
  only actionable because each one says what it is waiting for.

## Where a standard exists, conform to it and prove it

**If what we are handling has a known standard or spec, abide by the spec, and
have a test that proves it**, written from the spec's edges (min/max lengths,
every permitted character class, forbidden forms, published test vectors) and,
where possible, run against the real implementation. Worked example: #586.

**Never interpolate user-supplied text into a shell command** (serial console,
`adb shell`, `sh -c`). Send hex, base64 or a file.

## Writing to people: bottom line first

Anything a **person** reads leads with the answer and stays short — PR
comments, issue replies, review feedback, release notes. These go out on the
project's behalf to someone who did not sit through the reasoning: a reply the
reader has to decode before acting on it has failed, however accurate it is.

*Which language each of these is written in is settled by §6 above, and it is
not uniform: issue and PR text is English, controller release notes are German.
The rule below is about shape, and applies either way.*

- **The first line answers it** — the verdict, the decision, or the ask.
  Everything after is support the reader is free to skip.
- **Three points, maximum.** Evidence is the *number*, not the derivation:
  "4.6–7.1% packet loss" rather than a paragraph on how it was measured.
- **Match the recipient.** A contributor who sent working code gets
  specifics; a user with a dead device gets what to do next; a passing
  question gets one line.
- **Cut** process narration, restating the person's own issue back at them,
  and hedging. That includes narrating your own structure or candour — "I'm
  going to make three points", "the point is", "here's where it gets
  interesting", "to be honest". Make the points.
- **Offer detail rather than pre-empting it.** One line does that.

**Five habits to spend sparingly** (derived from claudisms.ai, CC0). Generated
prose is recognisable by frequency rather than by any single phrase, so these
are budgets, not bans — except the third, which is a ban.

**The target is prose that does not read as stock, and authorship is not the
point.** How this fork attributes its work is settled by §1–§8 above (§5:
author is Felix Walser, in every field), and none of that is about hiding a
tool — so do not write self-consciously to avoid sounding like a model; that
reads as strangely as the clichés do. Aim at clear. A reader's objection is to
stock phrasing, never to who typed it.

- **Say it; don't rate it.** No "this matters", "worth noting", "the most
  interesting part", "the right way". The reader decides what is important.
- **Plain verb before metaphor** — "is", "happens", "shows" ahead of "lives",
  "sits", "surfaces", "names", "carries". About one metaphor a page, where it
  does work a plain verb cannot.
- **Never contrastive negation**: "not X, it's Y", "not only X, but Y". Every
  published analysis of AI tells lands on this one first, and it is the
  easiest to write without noticing.
- **Vary sentence length.** Four short declaratives in a row is a tic; one
  short sentence after a long one is punctuation.
- **No corporate verbs**: leverage, unpack, double-click, surface.

**The exception is anything irreversible**, or anything asking someone to act
on their own hardware — an OTA, rooting, a schema migration, a partition
write. A truncated warning is how somebody bricks a device, so the caveat
stays whatever it costs in length.

**None of this applies to commit messages, this file, or code comments.**
Those are the record rather than correspondence, and their density is
load-bearing — the "why" written down here is what keeps a fixed bug fixed,
and most of this file exists because something was learned the expensive way.
Short where a person is being addressed; complete where something is being
recorded.

## Listening is private by default, and every claim about it is the Echo's own

**`docs/listening.md` is the spec; the wake word runs in one place per Echo.**
"On this Echo" (`owwOnDevice=on`, the default) sends nothing until the Echo's
own wake word fires, then only until end of speech; "On the controller"
(`off`) streams continuously and is labelled as streaming wherever it shows.
`shadow` is a developer diagnostic, not a user choice.

- **Privacy statements come from what the Echo REPORTS (`listen_state` →
  `em_listen.resolve`), never from configuration.** Unknown shows as unknown.
- **Nothing ever falls back to streaming.** An Echo that cannot run its own
  wake word is `degraded` (button only) and says why.
- **The device enforces its own limits** (ack timeout, max session length,
  mute, link loss), so no controller failure can leave an Echo streaming.

## Device/controller compatibility

Any device/controller pairing can occur in the field (`tests/test_capabilities.py`):

- **Negotiate by capability, never by version string.** The register message lists them (`internal/client/control.go`, `capabilities()`): `mic`, `speaker`, `leds`, `led_anim`, `buttons`, `oww_shadow`, `oww_trigger`, `button_hold`, `audio_mix`, `aec_hw_ref`, `oww_local_only`, `output_chain`, `wake_cue`, `volume_cue`, `remote_volume_arc`, `response_level`, `stock_sound`, `wake_mic`, `pairing`, `sendspin`, `identify_ring`, `playback_start`, `ble_connect`, `wake_clip`, `wake_word_off`, `wake_word_2`, `ambient_light` only when the sensor is readable, `thermal` only when the kernel exposes a thermal zone, and `ssh` only when the image carries tinysshd. A UI control whose feature is missing is **disabled with the reason**. `oww_shadow` (scores) and `oww_trigger` (acts) must stay two; without `audio_mix` keep the pause/resume path. When a capability cannot be proven at registration, report the runtime state separately (`aec_hw_ref` vs `aecRef` on stats) and gate UI on that.
- **Both ways**: the `ack` carries the controller's `features`. Adding a message is safe unnegotiated; MOVING one never is — the new path is silently discarded.
- **A static boot property rides REGISTER, not the stats tick, and is persisted** — its consumer (`em_reconcile.on_connect`) runs before the first tick. `base_os` (schema v21): absence means Android for payload gating, but must NOT disable a control.
- The controller sets the device clock via `time_ms` on the `ack`, stepped only past 30s; no NTP on the device.
- **Degrade to old behaviour, never to a wrong answer.** Unknown fields and messages are ignored; a missing measurement stores **NULL, not 0**.

## Versioning / releases

Three independent tag namespaces, each `git tag -a --cleanup=verbatim` (the
default strip deletes `#` heading lines from the notes):

**Releases are numbered `YYYY.M.P` from `2027.1.0`** (Wil, 2026-12-29): the
month it ships, then 0 for the release and 1, 2… for fixes to it; no leading
zero; EA is `-ea.N` (never `b1`: controllers in the field cannot parse it).
Controller, firmware and emOS share the scheme, and **a part takes the
release's number only when that part changed**, so the three can differ. A
month with nothing to ship is skipped, and UAT is never rushed to make one.
The numbers are not tied to Home Assistant's. A breaking change goes on the
first line of the notes, because the number no longer shows one. **Once
a part ships a 2027 number, never cut a lower one for it**: no Echo or
controller on the new number would be offered it. The forge keeps
its own numbers. The workflows refuse a misshapen tag
(`controller/tests/test_release_tag_guard.py` here; upstream's
`tests/test_release_tags.py` is not in this tree).

**That is upstream's scheme, and this fork has not adopted it** (2026-12-30).
Fork tags carry `-fx.N` and are on 2.x — `controller-v2.80.0-fx.1`,
`v2.71.0-fx.1`. The suffix is what keeps a fork tag from ever colliding with
an upstream one, and it is the reason this tree's tag guards pin the
CHARACTER CLASS of the suffix rather than enumerating it: upstream's
enumeration has refused a fork tag twice, once with the tag already created
and nothing published for it (`release.yml`, 2026-10-12). The guards accept a
year major already, because they never named the major. Moving to `YYYY.M.P`
here is a decision nobody has taken; until somebody does, read every
`YYYY.M.P` above as `X.Y.Z-fx.N`.

- **Device** `v*` → `release.yml` → Release with a `server` asset; OTA compares the embedded tag to `firmware_ver` — don't change the scheme. EA is `vYYYY.M.P-ea.N`, a prerelease that GA controllers skip by flag and name. Updates compare by version, never string (`version.firmware_update`).
- **emOS** `emos-v*` → `emos-release.yml` → `init` (aarch64) as its own asset, which must keep that name (`em_releases.fetch_emos`), and `init32` (armv7a) in `emos-payload.zip`; both static. **Only an init is ever published** — an image would redistribute Amazon's kernel. The `emos-v*` prefix keeps it out of `fetch_firmware` and stamps `/etc/os-release`. EA is `emos-vYYYY.M.P-ea.N`.
- **Controller** `controller-v*` → `controller-release.yml` → `ghcr.io/<owner>/revoice-controller` (amd64 + arm64; `felixtechgiti` for this fork — the owner is lowercased in one job output, see #417). No GitHub Release: the annotation is the only copy of the notes. Newest by parsed version, never list order. The update notice is **advisory only** (`tests/test_deploy.py`).

**A fault that got past our checks gets a test at the level that should have
caught it**, in the same release, shown to fail without the fix. A save is
tested on a new database and on ones the released code built
(`tests/test_released_databases.py`; add a fixture per GA with
`controller/tools/make_db_fixture.py`): replaying old migrations seeds today's
defaults, so it is neither. **Before any EA or GA tag, run
`tools/uat/rig.py up` on the image being tagged**: it applies the baseline,
which is a fleet save on a new database (`run_controls.py` needs an Echo),
**and `tools/uat/flash_idle.py` on an idle Echo of each base**: a fault that
only writes flash shows in no other check.

**UAT gates GA, not EA**: full run (`tools/uat`, `docs/uat-results/<GA>.md`)
on FireOS 5, emOS 32-bit and emOS 64-bit; a point release gets targeted
checks in its notes instead. Echoes are named by their last four characters in
anything published.

**A critical GA fix ships from `release/YYYY.M.P` off the GA tag**, never as an EA
(that would downgrade EA users): fix, pin and changelog only, the same fix on
main as its own PR, bench-checked on the UAT rig before tagging; main's
`controller/config.yaml` moves to it once the image exists.

**EA notes go in `controller-ea/CHANGELOG.md`, never the GA file.**

**Pipeline hygiene**: actions pinned by SHA, runners by release (never
`-latest`), base images by digest (`tests/test_workflow_pins.py`); workflows
default to `permissions: contents: read`; release workflows refuse a tag that
is not a version; the apt layer is keyed on the ISO week (`APT_SNAPSHOT`);
**every file the controller image downloads is sha256-checked** (inline, or
`controller/build-downloads.sha256`, which also refuses unlisted files;
`tests/test_build_downloads.py`).
Nothing checks build attestations before OTA yet.

**The release workflow re-tags `:sha-<short>`, it does not build**, and refuses
a commit whose main build failed. Order: merge → `Controller Build (main)`
green on the merge commit → tag. If the tag raced the build,
`gh run rerun <id>`; never re-cut the tag. A commit touching neither
`controller/` nor `controller-ea/` needs a `workflow_dispatch` build first.

Version resolution: `controller/version.py` (`EM_CONTROLLER_VERSION` → `git describe --match 'controller-v*'` → `dev`); pass the build arg on a local build.

### Releasing on this fork: the credential cannot write a tag

**Check `git ls-remote --tags https://github.com/wilbowes/EchoMuse` before
choosing a number.** This repository's own tag list is as stale as the last
sync, and the first pass at fork numbering picked `controller-v2.22.0` and
`v2.14.0` — both of which already existed upstream. `version.parse` ignores
the `-fx.N` suffix, so `2.23.0-fx.1` compares equal to `2.23.0` and the
dashboard's own comparisons are unaffected.

**A session's credential may only CREATE and FAST-FORWARD branches.** Every
other write to a ref is refused by GitHub with `403` on `git-receive-pack`,
and the rule is about the KIND of write rather than about tags — which is how
it was written down here at first, from the one case that had been hit.
Measured 2026-09-12 on both forms:

| write | result |
|---|---|
| `git push -u origin <branch>` (create, fast-forward) | works |
| `git push origin refs/tags/*` (annotated or lightweight) | 403 |
| `git push origin --delete <merged branch>` | 403 |

The egress proxy records no denial, this repository has no tag ruleset, no tag
protection rule and no branch protection (all checked), and no tool here
creates a tag ref — so it is a property of that credential.

**Git does not report the 403**, which is why the deletion case looked like a
network fault for two attempts: `git push --delete` prints `send-pack:
unexpected disconnect while reading sideband packet` and then `Everything
up-to-date`, the second of which reads as success. `GIT_CURL_VERBOSE=1` is
what shows the `HTTP/1.1 403 Forbidden` on the `POST .../git-receive-pack`.
Reach for it before concluding a push failed on the network.

**`.github/workflows/cut-release.yml` is the way round it**, and it creates
only the TAG: `release.yml`, `emos-release.yml` and `controller-release.yml`
still fire on the tag push exactly as they always have, so the path that
publishes a release is the one that has been publishing them rather than a
second copy that can drift. The tag it makes is **annotated**, built from the
`## <version>` section of `controller/CHANGELOG.md` or `device/CHANGELOG.md` —
so the notes exist before the release does, and a controller release keeps the
annotation its update notice reads. **A `## ` line inside a changelog is a
version heading and nothing else**; headings within an entry are `###` or
deeper. The first extractor ended a section at the next `## ` of any kind and
truncated v2.15.0-fx.1's notes at their own `## What's new` — a release body
two thirds shorter than the file it came from, with nothing failing, and a tag
annotation cannot be corrected afterwards.
`tests/test_changelog_headings.py` pins the convention and the extractor now
stops only at `## <digit>`; both, because either alone leaves the failure
silent. Every check that can fail (version shape, tag already exists, add-on
pin agrees, changelog section present) runs **before** anything is created,
because a tag cannot be moved once a workflow has acted on it.

**It needs `RELEASE_PAT`, and `GITHUB_TOKEN` cannot be substituted**: a ref
created with `GITHUB_TOKEN` does not start another workflow run, so the tag
would appear and the release workflow would never fire — a version tagged with
nothing published for it. A fine-grained PAT scoped to this repository with
Contents: read and write, and nothing else.

**Cutting a release does not need a human at the keyboard.** `cut-release.yml`
is `workflow_dispatch`, and a dispatch can be sent from a session through the
GitHub API (`workflow_id: cut-release.yml`, inputs `kind`/`version`/`ref`; the
`ref` must be a branch name or a full 40-character SHA) — which is the whole
of what could not be done directly, since the block is on pushing
`refs/tags/*` and nothing else. Do not go on handing someone a list of buttons
to click.

**A tag a guard refused is recovered with a NEW version number, and `gh run
rerun` is not it** — this paragraph said it was, and the rerun was tried and
failed identically. A tag-triggered workflow runs the file **at the tag's own
commit**, and a rerun replays that same file; the tag necessarily predates the
fix, so the fixed guard is never the one that runs. That is the opposite of
the `Controller Build (main)` race above, where a rerun IS the recovery
because nothing about the run was wrong. So a refused tag stays refused for
ever: renumber (`2.63.0-fx.1` → `2.63.1-fx.1`), move the changelog heading,
and say in the entry why the number is missing — an entry for a version that
was never published is worse than a gap, because the gap is what somebody
notices.

**The pin bump belongs in its own release PR, and merging it early breaks
every installed add-on until the tag is cut.** Supervisor reads
`controller/config.yaml`'s `version:` off the DEFAULT BRANCH and pulls
`image:version` directly, so the pin is live the instant it merges — while the
image cannot exist yet, because `controller-release.yml` re-tags what
`controller-build.yml` built FROM main. The commit necessarily comes first;
the only question is how long the gap lasts. Folding the bump into a feature
PR stretches it to however long passes before somebody remembers to cut, and
what a user sees for the whole of that window is

```
Error updating Revoice: An unknown error occurred with app
46aaf331_controller. Check Supervisor logs for details
```

which names nothing and points nowhere. Measured 2026-09-09, overnight, on
2.26.0-fx.1: CI green, code correct, the only symptom inside somebody's Home
Assistant. `controller-release.yml` already refuses a tag that disagrees with
the pin, but that guard faces the other way — it protects the release from a
stale pin, not users from a pin with no release. So: bump the pin in a
`release/controller-X.Y.Z` PR of its own, and cut the tag as soon as
`Controller Build (main)` goes green on the merge.

`.github/workflows/addon-pin.yml` is the backstop, hourly rather than on
push: a few minutes of disagreement is structural and correct, so a
push-triggered check would go red on every legitimate release and teach
everyone to ignore it. An hour later is not a release in progress, it is a
release somebody forgot. It HEADs the manifest — the exact question Supervisor
asks — and its failure names the dispatch to run. EA is a warning rather than
a failure there, because no `-ea` image has ever been published on this fork
and a check red about an old thing cannot report a new one.

**Without that secret, a release is cut by hand** through Releases → Draft a
new release → Create new tag on publish, which produces a **lightweight** tag.
That loses the annotation, so `controller/CHANGELOG.md` carries the notes and
the dashboard's controller-update notice shows the version with an empty
changelog. For **firmware** the release object then exists before `release.yml`
runs, so the workflow overwrites the body with the tag's contents (for a
lightweight tag: the commit message) — publish with an empty body, let the
`server` asset attach, then edit. And leave **Set as a pre-release unchecked**:
`em_api._fetch_latest_release` skips prereleases, so a ticked box is a release
the OTA poller cannot see.

`controller/docker-compose.yml` is the local dev/GPU build (`GPU=1` build arg
swaps in onnxruntime-gpu); `controller/docker-compose.deploy.yml` is the
user-facing compose that pulls the published image.

`device/tools/` contains standalone diagnostics (`capture_mics`, `bf_capture` +
analysis scripts) for mapping the 9-channel mic array; they build inside the
same compiler image. **`mdnsprobe` and `igmpprobe` are the exceptions and link
no libc at all** — raw ARM syscalls, a couple of KB each — because they have to
reach a device as base64 through the shell plane rather than over a cable, and
because linking nothing removes the bionic question instead of answering it.
`igmpprobe` is also the one that CHANGES something — it sends a multicast
membership report by hand — and it earned its place by DISPROVING the theory
it was built for: the reports do not repair a device whose own address filter
has dropped the group (`device/CLAUDE.md` → "The interface stops accepting
the group").

## Architecture

### Device → Controller protocol

**The wire contract is `docs/device-controller-interface.md`**; keep this a
summary. Each device opens three WebSockets: `/control` (JSON), `/data` (PCM,
`0x01` in, `0x02`/`0x03` out), `/shell/{device_id}` (opened on `shell_open`).
The controller is found by mDNS (`_emcontroller._tcp.local`).

### Device-link TLS + token auth

Plain on 8767, TLS on 8770. The cert's identity is the DNS SAN
`echomuse-controller`, never an IP. Certs are backdated and the device clamps
its clock to the build time (`BuildUnix`) — don't "normalise" either.

The device re-reads `/data/local/etc/echomuse/{ca.pem,token}` on every dial.
With a CA it dials **wss only** and never sends the token over plain; the only
exception is a pairing window.

`em_linkauth.decide`: a wrong token always rejects; a missing token is allowed
only until the device has presented it once (`devices.token_confirmed_at`). A
first token comes only from a human (wizard over USB, or an approval).
`/data` and `/shell` must follow the control connection. A token for an unknown
device is **ignored, not rejected**. Flip `REQUIRE_DEVICE_TLS=1` only when every
Link row is green `wss (TLS)`; re-pairing under it is USB only.

**Deleting a device closes its control plane** (`_delete_device`), after the
row is gone. `issue_credentials` writes to whoever holds the connection, so it
runs only behind an approval (`em_pairing`); a pairing device's token is
cleared before the auth decision, never bypassing it.

## Device config push

`config.ConfigMessage` (camelCase JSON) is sent on connect and on change.
Non-zero fields apply; zero/nil are ignored. No restart needed.

Every key, its section, default, type, whether the Echo applies it and which
modules read it: `docs/config-keys.md`, generated by
`controller/tools/config_map.py` and held current by
`tests/test_config_map.py`. Regenerate it in the same change as any key.

`wakeWordEnabled`, `consolePassword` and `consoleTimeoutMin` are **pointers** —
false, empty and zero are meaningful. A key marked *no* under Echo is still
pushed and ignored by the device; `controllerEndpoints` is fleet-only,
delivered as `controller.json` (the fleet sync removes only a file it wrote).
Output-chain keys apply only when both sides announce `output_chain`.
`responseLevel` is capped so gain × volume never exceeds unity.

## Build and test quickref

```bash
git submodule update --init          # GoTinyAlsa fork — see device/CLAUDE.md
cd device && ./compile.sh            # needs the revoice-compiler image
cd device && go test ./...
cd controller && python -m pytest tests/   # needs: pytest numpy scipy pyyaml
cd controller && python -m pytest scenarios/   # + aioesphomeapi; never in one run with tests/ (protobuf clash)
cd emos/init && cc -O2 -o /tmp/ringsim ringsim.c -lm && /tmp/ringsim --check
cd emos/init && cc -O2 -o /tmp/pwcheck pwcheck.c && /tmp/pwcheck
cd emos/init && cc -O2 -o /tmp/tmoutcheck tmoutcheck.c && /tmp/tmoutcheck
cd emos/init && cc -O2 -o /tmp/wpacheck wpacheck.c && /tmp/wpacheck
cd emos/init && cc -O2 -o /tmp/pathcheck pathcheck.c && /tmp/pathcheck
cd emos/init && cc -O2 -o /tmp/nodecheck nodecheck.c && /tmp/nodecheck
cd emos/init && cc -O2 -o /tmp/dnscheck dnscheck.c && /tmp/dnscheck
cd emos/init && cc -O2 -o /tmp/cmdlinecheck cmdlinecheck.c && /tmp/cmdlinecheck
cd emos/init && cc -O2 -o /tmp/serialcheck serialcheck.c && /tmp/serialcheck
cd emos/init && cc -O2 -o /tmp/trialcheck trialcheck.c && /tmp/trialcheck
cd emos/init && cc -O2 -o /tmp/devcheck devcheck.c && /tmp/devcheck
cd emos/init && cc -O2 -o /tmp/sshcheck sshcheck.c && /tmp/sshcheck
cd emos/init && cc -O2 -o /tmp/dhcpcheck dhcpcheck.c && /tmp/dhcpcheck
sh emos/device/em-wifi-check.sh
```

CI runs both suites, `go vet`, a headless-Chromium walk of every dashboard tab
(`uat/`), and `test_design_tokens.py` for CSS the browser drops silently.

**Any change to a user-facing page (README.md, docs/) gets a rendering check
before it merges** (Wil, 2026-12-06): `python3 docs/screens/gh_preview.py
<page>` renders it through GitHub's own Markdown API and screenshots it; look
at every slice. github.com sizes each table from its own content, so a page
that reads fine as source can render uneven. Pages follow
`docs/style-guide.md` (wording and GitHub layout), and
`tests/test_docs_layout.py` holds the styled pages (`STYLED`) to the rules a
script can check; add a page to `STYLED` once it has been through the guide.

**A source guard finds code through `tests/_sources.py`** (`MODULES`,
`find_def`, `code_only`), never by reading one file by name — else moved code
silently passes the guard.

**Three ratchets keep the module split**: `tests/test_layering.py` (only
em_controller imports em_api; `em_routes_*` only from em_api and each other;
base modules never reach upward), `tests/test_size_ratchet.py` (modules over
1,500 lines or functions over 150 may not grow; `controller/tools/size_ratchet.py
--update` after a shrink; a raise goes in the same change), and
`tests/coverage_floor.json` (never lowered; a new module needs a floor; a pure
move may re-split floors between the modules involved only if their combined
line coverage does not fall, with both figures in the commit).

**emOS's off-target tools ARE its suite**: each `#include`s `init.c` and drives
the real functions. Add one wherever a wrong answer is SILENT on hardware. CI
asserts the init is static — a dynamic PID 1 prints nothing at all.
