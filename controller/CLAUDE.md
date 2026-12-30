# CLAUDE.md — `controller/`

The Python asyncio controller, its Home Assistant add-on, and the dashboard.
Project-wide direction, compatibility rules, wire protocol and release scheme
are in the repo-root `CLAUDE.md`; firmware in `device/CLAUDE.md`. **Every
heading here has a same-named section in `docs/history/controller.md`** with
the incidents, measurements and backstory behind its rules — read it before
changing that area or reopening a decision.


## Migrating a fielded device to emOS keeps its row, and that is the whole point

**The wizard refused a device it already knew, and the FAQ told people to
delete it first.** Correct for a re-provision; wrong for a FireOS → emOS
crossover, and expensive in a way that is not obvious at the moment of
clicking.

`/data` survives a boot-partition write. The Revoice install, the link
credentials, `controller.json`, `state.json`, `console.pw`, the oww assets and
`wpa_supplicant.conf` all come across, and the serial — and therefore the
`device_id` — does not change. So the controller carries on talking to the same
row. Deleting it first throws away the per-device config for nothing **and
changes every Home Assistant entity id**, because HA keys entities on the
device's identity and a re-added device is a new one. That last consequence is
already documented under "My device changed its HA entity IDs" and was being
recommended by another page in the same docs set.

Three rules, pinned by `tests/emos_migration.test.mjs`:

- **Migration is emOS-only.** Re-provisioning FireOS over FireOS rewrites the
  partitions the device is running from, which is the destructive case the
  refusal exists for. `if (match && isEmos && migrating)` — all three.
- **The plain refusal stays.** The `else if (match)` branch is what stops an
  ordinary re-provision wiping through a registered device, and a guard that
  only checked for the migration branch would pass a file that had lost it.
- **Switching flows clears the intent.** A migration chosen in the emOS flow
  must not survive a switch to FireOS, or a stale click walks past the
  refusal.

The test is a SOURCE guard and strips comments before matching, for this
tree's recurring reason: the comments here quote the rule they explain, so a
guard that reads the raw file matches its own justification rather than the
code obeying it.

**What the migration does not need is a new registration path**, and looking
for one is the wrong instinct — `ensure_device_token` already returns the
existing token for a known device, the config is keyed by `device_id`, and the
device re-registers by itself. The only thing in the way was one refusal in
the browser.

## Reading a device without reaching it at all

**The add-on log carries every device's relayed log, and Home Assistant will
hand it over without a shell, without a token and without the ingress round
trip above.** That is a weaker capability than `exec` and it is available in
cases where `exec` is not — it needs only Home Assistant's own API:

    ha_get_logs(source="supervisor", slug="46aaf331_controller", search="...")

Everything a device writes with `log.Print` arrives there, prefixed
`[<serial>] [device]`, alongside the controller's own lines. A whole
investigation was run this way on 2026-09-21/22 — firmware versions,
capability lists, endpoint failures, binary transfers with their md5s, and the
resolver verdicts that ended #263 — from a session that could not open a shell
on the device at all.

Three things about it that are not obvious:

- **`search` is a substring filter over the whole line, and the answer is
  ordered newest first.** Filtering on the serial (`search="G090L..."`) is how
  a two-device fleet stays readable.
- **The relay drops lines under load.** A burst — an endpoint reconcile opens
  a dozen shell sessions — can swallow a line that was written. An absent line
  is therefore never evidence that something did not happen, which cost two
  wrong explanations on 2026-09-21 before the cause was found.
- **It reads the CONTROLLER's container log.** A restart of the add-on rotates
  it, so a measurement worth keeping is worth copying into an issue before
  restarting anything.

**A verdict that rides the REGISTER message is as old as the last
registration.** `resolver_status`, `spotify_status` and `airplay_status` are
sent when a device connects and not again. So after an install the dashboard
and the log both still show the state from BEFORE it — the device is not
wrong, it has not been asked since. Forcing a re-registration (restart the
add-on; the device reconnects in seconds) is what makes the current answer
visible, and forgetting it produced two confident misreadings on 2026-09-22.

## Reaching a device without a person at it

**A session can drive a fielded device end to end, and knowing that is the
difference between a diagnosis and a paragraph asking someone to try
something.** The path is three hops, all of them already there for other
reasons:

1. **Into the controller.** Where the controller runs as a Home Assistant
   add-on, Supervisor's ingress proxy reaches it. `POST /api/auth/ingress` is
   deliberately public and returns `{token, role}`: Supervisor strips any
   client-supplied `X-Remote-User-*` header and adds its own, so their
   presence IS the proof of an authenticated HA session. The token then rides
   as `Authorization: Bearer <token>`.
2. **Onto the device.** `POST /api/devices/{id}/exec` runs one shell command
   over the shell plane and returns its output. Admin only, logged with the
   user who ran it, and serialised per device by the same lock as the OTA.
3. **Anything that needs a binary.** Gzip, base64, `printf` it into a file
   over `exec`, decode on the device, and **compare md5 of the DECOMPRESSED
   file on both ends** — a single mistyped base64 character produces a file of
   exactly the right length. `device/tools/mdnsprobe` and
   `device/tools/dnsprobe` are built for this trip: no libc, a few KB.

Three things that cost a measurement each, all on 2026-09-21:

- **Pick the instrument by what it links, not by what it does.**
  `/system/bin/busybox` is statically linked with its own resolver and never
  touches bionic, so `busybox ping` says nothing about the device's real
  resolver — and `/system/bin/ping` is aarch64, so it does not answer for the
  32-bit endpoints either. Half a day went to a resolver bug that the first
  tool to hand could not see.
- **A command that can block takes the exec timeout with it**, and anything
  after it in the same command never runs. Whatever has to be undone —
  a moved socket, a stopped service — belongs in its own call.
- **`pkill -f <name>` matches the shell running the script**, because the
  name is in its command line too. It kills itself, and the run reads as a
  hang in whatever was being measured.

## Running the controller

`cd controller && cp .env.example .env` (set `SERVER_IP`), `pip install -r
requirements.txt`, `python em_controller.py` (Python 3.12); or
`docker-compose up --build`. Dependencies are edited in `requirements.in`;
`requirements.txt` is generated from it with hashes by the `pip-compile`
command in its header, never by hand (#1410). Dashboard `:8768`, devices `:8767`. Env:
`SERVER_IP` (advertised via mDNS), `OWW_MODEL`/`OWW_THRESHOLD`,
`DEVICE_APPROVAL` (`strict`/`auto`), `DEBUG` — read once at import, parsed as
`== "1"` (em_start writes `"0"` for false), also add-on option `debug`.

### Home Assistant add-on

`controller/config.yaml` + root `repository.yaml`. Supervisor clones the
default branch, so add-on files work only from `main`; test a branch with
`tools/make_dev_addon.sh` (local add-on, own slug, built on the HA host).

- **Add-on and container are both first-class; neither may gain or lose
  capability.** Every `.env` variable is an add-on option (`options`,
  `schema`, `translations/en.yaml`, `em_start.OPTION_ENV_VARS`) or listed with
  its reason in `test_deploy.FIXED_IN_THE_ADDON` (`DB_PATH`, `API_PORT`);
  `test_every_env_var_reaches_the_addon_or_states_why_not` checks both ways.
  `server_tls_port` cannot be 0 (an Echo holding a CA would be stranded).
  **One accepted deviation: OIDC sign-in (`OIDC_*`, #868) is container-only**
  (Wil, 2026-11-16): the add-on is ingress-only, so HA's login is its SSO.
  Recorded as `OIDC_ISSUER` in `FIXED_IN_THE_ADDON`; any other is a new decision.
- **`config.yaml`'s `version:` pins the pulled image**; `controller-release.yml`
  refuses a tag/pin mismatch.
- **Ingress**: `em_start.py` maps `/data/options.json` to env vars (the
  controller never knows about HA); `em_api` injects `<base href>` from
  `X-Ingress-Path`; every dashboard fetch uses `ingressPath()`.
  `_ingress_only_middleware` admits only `request.remote == 172.30.32.2` —
  the add-on's only network protection. `ha_ingress` gates nothing.
- **Ingress auth** (`POST /api/auth/ingress`, `em_ingressauth.decide`):
  `X-Remote-User-Id` counts only when `INGRESS_ONLY` **and** the peer is the
  gateway — on the container it is attacker-supplied. `test_deploy.py` pins
  the live arguments and that nothing else reads those headers. Users keyed
  on `users.ha_user_id`, never the name. First user admin, the rest read-only
  until `PATCH /api/users/{id}` (never demotes the last admin). **Roles are
  not mirrored from HA** (no admin flag is forwarded; asking needs
  `auth_api`, which includes `POST /auth/reset`) — revisit only under #171.
- **Recordings and transcripts are admin-only, server-side**
  (`_get_turn_audio`, `_redact_turns_for`). No Sign out for an ingress
  session (`em_auth_via`).
- **Channels** are separate add-ons: `controller/` GA, `controller-ea/`
  generated by `tools/sync_channels.py`, never edited
  (`tests/test_channels.py`). `controller-ea-v*` tags never move `:latest`.
  Channels share no storage: switching (or migrating a fleet into the add-on)
  means copying `/data`, at least all four `tls/` files, or every Echo with
  the old CA fails wss. Satellite ports differ via `EM_ESPHOME_PORT_BASE`
  (GA 16001, EA 16101, BLE +`BLE_PORT_OFFSET`), a floor at allocation, never
  a seed; HA keys entries on host+port.
- `version.parse` does not order prereleases; a fix must keep describe output
  equal to its tag.

### Voice backend

The controller impersonates ESPHome voice satellites (`em_esphome.py` over
`controller/esphome/`): one listener per device on 16001+, persisted, never
reused; created at startup and on demand (`_register_device_server`,
idempotent). Names `<label> Voice Assistant` / `<label> BT Proxy`;
`project_name` carries `ESPHOME_DEVICE_MODEL` after the dot.

- **`mac_address` is a stored identity** (`db.get_esphome_mac`, assign-once,
  v19; new = `02:EC` + 4 md5 bytes), resolved once and passed to
  `_make_device_mdns_info`. Never derive it per call — HA keys devices on it.
- **Entity names never repeat the label** (HA prefixes the device name);
  the media player's is empty.
- **`wake_word_phrase` must equal the advertised `wake_word`**
  (`em_oww_models.display_name`); `""` for a button turn.
- **Run events** (no run id exists; HA does not serialise runs, the satellite
  must): `RUN_END` with no `RUN_START` is terminal → `pipeline_refused` +
  `ack_anim`. `RUN_END` after `STT_END`, before `INTENT_END` is HA
  cancelling for `ask_question`/`announce` → `superseded`, no closing
  `AnnounceFinished`, no abort. `INTENT_END` with no `TTS_START`/`ERROR` →
  `silent_reply` + `done_anim`. `VoiceAssistantRequest(start=False)` is the
  abort; after one, `em_runbarrier` discards events until the next
  `RUN_START` (delivered, one turn only). **The turn's `finally` runs `if
  self._run_started and not self._run_finished: end_ha_run()`** —
  idempotent, never labelled a barge — or a stale `RUN_END` kills the next
  turn.
- **Barges**: both paths flush before the claim
  (`tests/test_barge_flush_order.py`), the turn loop waits on the claim
  (`BARGE_DECISION_TIMEOUT_S` 3s). `em_barge.decide` needs two consecutive
  frames over `bargeInThreshold` (0.25) — the two move together — or one
  frame at the wake threshold (the reply alone peaked 0.30 in 20 min). When a
  default moves for safety, decide explicitly about stored fleet values.
- **HA's VAD may never engage**, and its 15s cap looks like a real endpoint.
  `em_turnclock.ha_vad_stalled_verdict` ends such a turn keyed on the absence
  of `STT_VAD_START` (2.5s grace, 1.0s from the last speech frame); while
  engaged, HA owns end-of-turn. `vad_start_ms` `-1` = never engaged.
- **Announcements**: `VoiceAssistantAnnounceRequest` blocks HA; `play_media`
  `announce=true` does not. `AnnounceFinished` is sent when playback actually
  ends, from a `finally`, never early, never omitted (`em_announce`, one
  `_announce_play_cb`). Announcements show `meter_anim` unless a turn or
  ringing timer owns the ring.
- **Announce-then-listen** (`start_conversation=True`): advertise
  `START_CONVERSATION` per device, gated on `mic`; listen after
  `AnnounceFinished`; `ask_question` ends at `STT_END` → `_answer_only`,
  outcome `answered`. Label `CONVERSATION_TRIGGER`, `preroll_discard=0`.
  **A muted device runs the turn anyway** (HA waits forever otherwise; mute is
  the device's `mic_start` rejection + ADC mute). The reply wait is
  `EM_TTS_WAIT_TIMEOUT` (30s, max 120s; `em_scenes.SPIN_TTL` 135s covers it).
- `VOICE_PREROLL_DISCARD` (240ms) applies only to a stream the controller
  scored, never a session (`em_listen.tail_discard`).
- **`cancel_event` is cleared by anything that starts playing.**
- **Wake word on/off is `VoiceAssistantSetConfiguration`**, stored in
  `system_config` (`em_db.get_wake_word_enabled`), policy in `em_wakeword.py`;
  mute and picker never move each other. `wake_word_off` firmware gets
  `wakeWordEnabled`; older private firmware has off declined
  (`decline_off`). **Off is identical in both listening modes**:
  `wake_allowed` has no mode argument and gates wakes and barges;
  `follow_up_needs_turn_stream`; nothing streams while off (`stray_stream`).

### The ring as an HA light

`em_ring_light.py` + `LIGHT_KEY` expose each device's LED ring to Home
Assistant as an RGB light, gated on the `leds` capability.

**The entity owns the ring's RESTING state, not the ring.** Listening,
thinking, speaking, mute and the outcome cues all outrank it; what the light
decides is the colour shown when none of them is claiming it. So every path
that used to mean "clear the ring" now calls `leds_idle`, which paints the
resting colour or falls back to `leds_off` when rest is dark — turn end, the
spinner's `finally`, the timer alarm's `finally`, the arbitration loser, and
the connect-time paint that restores it across a reboot. A test pins that no
`leds_off(device)` call survives outside `leds_idle` itself; leaving one
behind means the light switches itself off whenever a turn happens to end.

**Outcome cues need a repaint, because they self-clear on the device.** The
cue anims carry a 1s TTL so nothing leaks if the controller dies mid-cue —
which retires the ring to DARK, correct while rest is dark and wrong once
rest is a colour. `_restore_idle_ring_after_cue` repaints after the TTL, and
only when there is something to repaint, so the common case still sends
nothing.

**On/off lives in the brightness, not in the colour.** `idleRing` is always
a `#RRGGBB`; `idleRingBrightness` 0 is off. The obvious encoding — a
sentinel in the colour field — was written first and is wrong: HA's light
card shows the last colour on a light that is off and offers it back on the
next tap, so the sentinel loses exactly the value the user picked, every
time they switch the ring off. The cost is that the pre-off brightness is
not remembered, which is what HA's own UI does anyway.

Both keys are **`STATE_KEYS`** — persisted device state like
`startupVolume`, never fleet-inherited ("every Echo in the house turns the
same colour when one of them is told to" is a bug, not a default) and
deliberately absent from the dashboard, because two controls owning one
value is how they drift.

`LightCommandRequest` is a **partial** update: every field rides its own
`has_*` flag, so "on", "blue" and "dimmer" are three messages each carrying
a fraction of the state. `em_ring_light.apply_command` owns the folding and
is where the tests are — this file is not importable by the suite, and the
failure mode is not a crash but a colour wheel that resets the dimmer, which
nobody reports because it reads as their own mistake.

**Notifications ride the same entity, as light EFFECTS.** A notification is
not a state — it plays, it ends, and the ring goes back to resting — which is
exactly the shape HA's `effect` already has, so it needs no second entity:
`light.turn_on` with `effect:` is one line in an automation and renders as a
dropdown on the card. `Notify` / `Alert` / `Sweep` are `led_anim` specs the
DEVICE renders on its own ticker, so they are advertised only where
`led_anim` is announced; each carries a TTL as a dead-man switch, and the
controller's wait before repainting equals that TTL so the ring is never
dark in a gap between the two.

**ONE effect field carries TWO lifetimes, and `persistent` is the only thing
separating them** (#66). Alongside the notifications the list offers resting
animations — `Rotate`, `Comet`, `Rainbow`, `Colour cycle`, `Blink`,
`Breathe`, `Gradient` — which are not played once but BECOME the rest until
changed. They share one list rather than splitting onto a `select` entity,
which was the alternative: cleaner in the data model, worse everywhere a
person stands, because nobody looks in a select for a light effect.

The two need **opposite** answers from the same code, which is why the flag
is per effect rather than inferred:
- **Reporting.** A persistent effect must report itself or HA's card forgets
  what is running the moment anything else pushes a state; a one-shot must
  report `None`, for the reason above. `em_ring_light.reported_effect` is the
  single place that decides, and a test forbids the state message answering
  for itself.
- **Lifetime.** A persistent effect ships `ttlSec: 0`, which fielded firmware
  already reads as "run until replaced" — every deadline in `animator.go` is
  behind `spec.TTLSec > 0`. So this needed **no device change and no new
  capability**, and no repaint timer, which would otherwise be a message to
  every device every few seconds for ever.
- **The dead-man it gives up is covered by something better.** The device's
  `OnDisconnected` handler calls `s.StopAnim()` and starts `pulseOrange`, so
  a controller that dies leaves a ring pulsing orange rather than stuck — 
  self-clearing AND more informative than dark. `test_a_persistent_effect_
  runs_until_replaced_and_is_still_dead_manned` asserts that against the
  firmware source, because the whole argument for `ttlSec: 0` rests on it.

**`leds_idle` is where the cost lands.** The rest is now sometimes an
animation, so the one place that paints rest has to RESTART it — after a
turn, a mute cue, the volume arc, an OTA. Every such path already funnels
through there, which is what makes an effect survive them without any of
them knowing; getting it wrong means the effect stops the first time
somebody speaks to the Echo and never comes back. It falls back to the solid
colour where `led_anim` is not announced, because an unannounced anim is
ignored silently and would leave a ring the user believes is running an
effect and that is simply dark.

**The dimmer governs a running effect, and 0 still means off.** A resting
animation is the resting state, so an effect that ignored the brightness
would be the one thing on the ring a user could not turn down; and an effect
still running on a light reporting itself off is the control-that-lies
failure this file names most often. `idleEffect` is a **STATE_KEY** beside
`idleRing`, stored as the NAME rather than the resolved spec — the spec is a
function of the colour and the brightness, and both change under it.

**The compatibility trap is `StartAnim`'s default branch, which CLEARS THE
RING on a pattern it does not know** — so an effect name shipped ahead of
the firmware turns the ring off rather than doing nothing. Every pattern
used here is one fielded firmware already renders, and a test scrapes
`animator.go`'s own `case` labels to keep it that way.

**An effect must not change the resting ring, and the handler returns before
the state folding to make sure of it.** HA sends `light.turn_on` with
`effect:`, so `state=on` rides in the same message — folded in the ordinary
way, every notification would also switch the resting ring on permanently,
and an automation that blinks the ring at sunset would leave it lit all
night. An `rgb_color` in that same message IS honoured, as the colour to
notify in, and still not stored. The state message always reports
`effect="None"`: the one-shot is already with the device and self-clears, and
reporting it as running leaves HA showing an effect selected long after the
ring went quiet.

**A notification stands down while a turn owns the ring**, checked before
playing and again after the wait. Painting over the listening ring tells the
user the device stopped listening when it did not, and the ring is the only
thing saying so.

### Muting from Home Assistant is one-way

`MUTE_SWITCH_KEY` exposes the microphone mute as a switch that **only
closes**. Turning it on mutes the device; turning it off does not unmute it —
the switch snaps back and the microphone stays shut.

That is the feature rather than a limitation. Unmuting is a physical act:
somebody muted this device by pressing the button on it, and the red LED
under that button is a promise. Handing the microphone back over the network
would let a mistaken automation, a shared Home Assistant login or a
compromised controller break that promise while the LED still makes it, in a
room where nobody touched anything. It is the same reasoning that already
makes mute device-sovereign — the controller cannot start the mic while
muted, and the ADC mute is enforced in hardware regardless.

**Enforced three times, and the outermost one cannot be forgotten.** The
`mute_set` control message carries **no boolean**: there is nothing on the
wire that could ask for an unmute. A `{"muted": bool}` field would have read
more naturally and moved the rule into a runtime branch, which a later
handler or a well-meaning refactor can drop with nothing failing. Behind it,
the device's `MuteOnly` never toggles, and the controller has no unmute
closure at all — `tests/test_mute_one_way.py` pins that the word does not
appear as anything callable in either module.

**The device is the authority on the state.** The button changes mute with no
controller involved, so the entity mirrors `mute_state` reports rather than
what HA last asked for; a push driven by the command would leave the entity
wrong after every button press. A refused `off` echoes the real state back,
so HA's toggle lands where the microphone actually is rather than showing a
position it never took — and logs a warning, because someone pressed it and a
control that silently does nothing is the failure this codebase names most
often.

**Gated on the `mute_set` capability.** Older firmware ignores unknown control
messages silently, so an ungated switch would report success and mute
nothing.

That guard file also carries the sixth instance of this tree's recurring
source-guard trap, one step further along than the previous five: it is not
enough to strip comments and docstrings, because the guard matched the
REFUSAL ITSELF — `log.warning("Unmute refused …")` is the code doing exactly
what the guard demands. A guard about what the code CAN DO must not read what
the code SAYS, so `_code_only` strips string literals too.

### HA entities beyond the voice satellite

Advertised **only when the device declares the capability**; keys are
**append-only**. `ListEntities` is one-shot: caps that arrive before the
server wait in `_pending_caps`; caps that change afterwards make
`set_device_capabilities` bounce HA — only on an actual change. Never assume
registration/server order (`tests/test_capabilities.py`).

- **Action Button** (`button_hold`): hold → `long`, timed on the device
  (`heldMs`). A tap fires `single` only under `buttonSingleTapEvent` (needs
  `button_hold`); `double`/`triple` need `buttonMultiTapMs` (the window is
  timed on arrival; the fix is a device-measured gap, #115). **Do not rewrite
  the coalescer.** **Mute blocks the voice turn, not the gesture**
  (`em_button.decide`); mute is enforced by `cmd/server.go`'s `mic_start`
  rejection — keep it there. The evdev reader filters to `EV_KEY`.
- **Ambient Light** (`ambient_light`): no sensor sends `missing_state`, not 0.
- **CPU / Hottest Zone Temperature** (`thermal`, keys 5/6): off the stats
  report's `cpuTempC`/`maxTempC`; diagnostic and disabled by default (the
  chip, not the room). "Hottest Zone", never "Max": it is now, not a peak.
  The push re-checks the capability, since older firmware sends the fields
  with no entity to receive them; a missing reading is `missing_state`.

## Schema migrations

**Irreversible: a migration rewrites the user's only database.**
`em_db.MIGRATIONS` is **append-only and forward-only** (`schema_version`
indexes it). v3 is an f-string over `DEFAULT_DEVICE_CONFIG`; leave it so.
Each migration is one transaction with its fixup; failure refuses startup.
A backup `<db>.pre-v<N>.bak` is taken first, **N being the version left** (v32 → v33 writes `pre-v32.bak`) and a failed backup refuses
(`EM_SKIP_DB_BACKUP=1`). **A newer database refuses to start.** The image sets
`DB_PATH=/app/data/echomuse.db`. mDNS binds SERVER_IP's interface only
(`em_hostip.bind_mdns`).

## Controller audio pipeline

1. **Wake word: two paths per Echo from its `listen_state`**
   (docs/listening.md). `em_private_listen.private_listen`: turns run as tasks, never awaited
   (`_private_barge`); end of speech closes the session; session audio is
   routed by `SessionRouter`, never `oww_paused`; controller-only measures are
   absent, not zero. `em_wake_listen._stream_listen`: openwakeword per device on
   `mic_queue`, **lag bounded by frame age, never queue size**
   (`em_listen.skip_backlog`).
   **Arbitration** (`em_arbiter`): hold `ARB_HOLD_S` 250ms from first heard,
   collect within `wakeArbitrationMs` (700), `pick()` the **loudest, no
   margin** (`em_wakelevel`); earliest-heard only when levels cannot be
   compared (missing, heard over own playback, differing gains). An Echo
   ringing a timer wins before either (#862). Do not return
   to SNR or first-detector-wins. **An Echo with no HA behind it stands down
   BEFORE the claim** (`can_serve_turn` before `em_wake_claim.claim_wake`, `test_deploy.py`)
   and still records the wake and plays the cue (`record_dropped_wake`);
   `em_arbiter` knows nothing of it.
2. **Voice turn**: drain → `voice_lock` → mic to HA → TTS → EQ → guard →
   limiter → `0x02` paced `VOICE_LEAD_S` 4.0s ahead, streamed, never
   accumulated. **TTS is requested as WAV and passed through with no
   decoder** (`em_wav`); else ffmpeg `-threads 1`. `contextlib.aclosing` at
   every level. Retry only before the first PCM.
3. **Media playback** (`em_player`): ffmpeg → same plane, `LEAD_S` 4.0s.
   Pause = `speaker_flush` + bookmark; resume `-ss` before `-i`,
   `SEEK_STALL_S` rejoins live; Music Assistant flows are `known_unseekable`.
   **Voice turns and announcements OWN the speaker** (`interrupt()`, taken
   unconditionally); user commands meanwhile are recorded, last write wins,
   override auto-resume, pushed via `push_intent`. **Never send HA a
   hardcoded `MediaPlayerState`**: `_media_state_msg()` reads
   `em_player.reported_state` (our own pause still reports `PLAYING`).
   **Music never sets `device.speaking`.** `SOURCE_STALL_MS` times only the
   read and counts under `SOURCE_BEHIND_S`; `DATA_RECONNECT_GRACE_S` is per
   stream, never per frame.
4. **Speaker**: mono 48kHz on the wire; ~5.5s device buffer, ~1s prime.

## Pacing: why the voice stream is held 4s ahead, not sent as fast as it can go

Unpaced sends fill the device's 5.5s channel, block its reader, starve pongs
and drop the link mid-reply. `VOICE_LEAD_S` = `em_player.LEAD_S` = 4.0,
guarded against `audioChanDepth` in the Go source
(`tests/test_voice_pacing.py`). Behind realtime = zero delay
(`em_pacing.lead_delay`); first period exempt; the wait races
`cancel_event`. **`send_ms` is socket-write time, never delivery.**

## The output chain: EQ → bass guard → limiter

`stock_sound` firmware adds the speaker voicing on the device (device/CLAUDE.md
→ "The speaker's voicing"); this chain serves the jack and older firmware.
Order is fixed: EQ (`em_eq`) → bass guard (`em_mbc`, dynamic below 115Hz) →
limiter (`em_limiter`), in float.

- **Updated in place, never rebuilt** (`StreamingEQ.update()`): instances
  persist; enable is a flag, never `None` (bypassed guard still runs the LR4
  allpass sum); crossover and look-ahead are not settable.
- Changes are heard `LEAD_S` later. A/B the guard at flat EQ; tune with
  `bassGuardEnabled`, not depth. `describe_chain` `n/a` = bypassed,
  `0.00dB` = idle.
- **On-device chain** (`output_chain` both ways): send `em_eq.Passthrough` at
  all three paths (`tests/test_output_chain_on_device.py`). **This Python is
  the reference**: `tests/test_outchain_vectors.py` fails until the Go vectors
  are regenerated — change the Go in the same PR.
- No hard clip, no gain trim fix; LR crossover, never subtractive; one
  instance per stream; limiter chunk seed `_gain_db + _slew`; threshold
  against 32767.

## Ducking: music and voice are separate planes on the device

On `audio_mix` firmware **a voice turn ducks music, never pauses it**
(`0x04`/`0x05`, mixed on the device — the controller cannot duck audio already
sent). Voice is never attenuated; the sum saturates; constant-slew ramp,
per-sample; `duckDb` −18dB. Stop/pause sends `music_flush`; a turn sends no
flush. With `MediaSession.ducked`, a deferred user pause must be applied at
release. The device's wake bar counts music; `VoiceAudible` alone sets
`barge`. `reported_state` remains for non-mixing firmware.

## Sendspin: the music plane's second producer never crosses the controller

Music Assistant talks to the Echo directly (`docs/audio-states.md` §6). The
controller handles config (`sendspinEnabled`/`sendspinUnpaired`;
`sendspinName` is the label, never stored), status (`Device.sendspin`), and
the pairing token (`GET /api/devices/{id}/sendspin/token`, admin) — **never
log, store or emit it** (`test_capabilities.py`). Ducking needs nothing new.
Volume lives on the device; the player runs only while the link is up.

## Timers, and owners are COUNTED not flagged

The alarm is a fourth speaker owner (`em_timers.py`, `*_timer_alarm`):
bursts gate on `speaker_busy`, dismissal sends `speaker_flush`,
`MAX_RING_S` 15 min (do not shorten).

- **#373 is owed and inverts today's code**: the alarm never waits — it rides
  the music plane on `audio_mix` (else takes `0x02`) and is ducked under a
  reply with its own depth; announcements wait for the burst in flight
  (bounded), never the whole ring.
- Playback completion is a FIFO of waiters; **`end_playback` in a
  `finally`**. A cancelled playback releases `speaking` in a shielded
  `finally`, or the device is deaf for good.
- **Wake word + any speech stops a ringing timer fleet-wide**
  (`DismissListen`, `_dismiss_by_speech`): the hold is a deadline
  (`timer_alarm_hold_t`), never a flag; Silero, two speech frames after the
  preroll; nothing reaches HA. **Never a word list. A wake alone never stops
  it** (unless Silero is missing).
- No `on_timer_event` log line = HA never sent the event (often its LLM).
- **Overlapping owners are counted**: `duck_depth` (mixing only) and
  `owner_depth` separate; wire only on 0↔1; `s.lead_s` follows
  `duck_depth`; only the first claim clears `pending`; keep both call sites
  balanced in `try`/`finally` (a leak = permanently quiet music).

## Key Python modules

`docs/controller-modules.md` maps the em_api and em_controller splits (old
name → new module/name). Modules covered in a section above are not repeated.

| File | Role and rules |
|------|------|
| `em_controller.py` | Entry point: WebSocket routing, `handle_control` (register, auth, teardown) with `CONTROL_HANDLERS`, mDNS, `main`. The only importer of em_api (`tests/test_layering.py`). **Runs as `__main__`: nothing imports it by name** (`tests/test_loop_lag_reader.py`) |
| em_controller's parts (2026-11) | `em_wire` (link constants that must match the Echo), `em_device` (`Device`), `em_turn` (one voice turn), `em_wake_listen` (wake listener, stream loop), `em_private_listen` (docs/listening.md, controller side), `em_wake_claim`, `em_wake_model`, `em_barge_watcher`, `em_playback`, `em_alarm`, `em_leds`, `em_link_gate`, `em_planes` (/data, /shell), `em_control_handlers` (`on_<type>`), `em_button_events`. Pure decisions stay in their own modules (`em_barge`, `em_arbiter`, `em_linkauth`, `em_button`, `em_wakeword`) |
| `em_api.py`, `em_routes_*.py` | `create_app` registers each route module's `register(app)`; shared below them: `em_http`, `em_events`, `em_shell`, `em_device_view`, `em_device_config`, `em_ota`, `em_emos_ota`, `em_oww_sync`, `em_reconcile`, `em_payloads`, `em_releases`, `em_process_stats` |
| `em_state.py` | Process-wide live state; import it, not em_controller |
| `em_boards.py` | Board → HA model. **Biscuit's model string never changes**; unknown → `Echo (<id>)` |
| `em_oww_assets.py` | Wake word asset plan. Pure; transports `em_oww_sync`, wizard |
| `em_shadow.py` | Device crossings vs controller detections |
| `em_listen.py` | `resolve` — the only source for privacy statements; `SessionRouter` |
| `em_opus.py` | Turn audio sent as Opus (`0x09`) back to the raw frame it stands for, at the socket |
| `em_config_sections.py` | Section scoping, `STATE_KEYS`, `FLEET_KEYS` |
| `em_recordings.py` | Utterance WAVs; ownership-checked `resolve` |
| `em_turnclock.py` | **No-speech measured from the first real audio frame**, not turn start; `FIRST_AUDIO_GRACE` |
| `em_speechgate.py` | Holds turn audio until Silero hears speech; all triggers and modes; fails open. Scored the sensitive way only when the Echo was silent (`Device.speech_scoring`): it passes whispers, and music residue; the first `WAKE_TAIL_FRAMES` of an Echo-opened session are held but cannot open it, and the next few need `TAIL_THRESHOLD` |
| `em_wakelevel.py` | Wake level; same definition as `device/internal/client/wakelevel.go`, shared vector |
| `em_endpoints.py` | `controller.json`; fleet sync removes only `managed_by` files, the wizard any |
| `em_wifi.py` | SSID/PSK rules mirroring `ssid.go` and `_ssidProblem`/`_pskProblem` |
| `em_tcp.py` | Thin-stream TCP, `TCP_INFO` loss, Link grade |
| `em_health.py` | eMMC wear, boot reason (v28). MediaTek reboots through the watchdog, so a watchdog reason with a clean saved kernel log is a clean restart (`device_boots.prev_clean`, v33); a log never read stays a warning |
| `em_dbwriter.py` | **No coroutine calls `db.*`** (`tests/test_db_off_loop.py`): `submit` writes, `run_in_executor` reads |
| `em_shellplane.py` | Whose shell connection the Echo just opened (`route`): the terminal's only when the pending request IS its own future, never because a terminal entry exists (a transfer beside one was proxied to it and failed with `'NoneType' object has no attribute 'send'`, field 2026-10-13). A transfer refuses while a terminal is open; a terminal whose Echo never dials gives up after `TERMINAL_DIAL_TIMEOUT_S` (`tests/test_shell_terminal.py`) |
| `em_tasks.py` | **No discarded `create_task`; `Event.wait()` tasks torn down in a `finally`** (`tests/test_tasks.py`) |
| `em_output_mute.py` | HA mute = volume 0 + remembered level; 0 never persisted as `startupVolume` |
| `em_ble_proxy.py` | BLE proxy device per Echo; `reconcile()` idempotent, per-device lock, logs never raises. **Connections never on a plaintext port**: `key is not None` alone decides encryption, `em_ble_gatt` handlers and ACTIVE_CONNECTIONS (`tests/test_ble_proxy_rules.py`); key only via one admin GET |
| `em_ble_gatt.py` | GATT bridge, to HA's rules (value handle; no error on write-without-response; one `connected=false`); events queue behind results |
| `esphome/` | Protocol; `noise.py` for BLE connections only. After touching either, run `tools/noise_client_check.py` and `tools/gatt_client_check.py` |

## Streaming the device does itself

`sendspinEnabled` (Config → Streaming) turns on the device's own Sendspin
client (`device/internal/sendspin`): the Echo joins a Music Assistant group
directly, Music Assistant → device, with no controller hop at all.

**It makes the device a SECOND producer of its own music plane**, and that is
the fact everything else here follows from. Until now the controller's `0x04`
frames were the only thing that could reach `PumpMusic`, so "music is playing"
and "the controller is playing music" were the same statement. They are not
any more.

- **Home Assistant wins, and the device enforces it** (`internal/musicplane`).
  A `play_media`, a spoken "play some jazz", anything routed through HA takes
  the plane, and the Sendspin session is ENDED rather than merely starved — a
  server still streaming to a client that went quiet keeps a speaker listed in
  the group and silent. Nothing rejoins when HA's music finishes.
- **Gated on the `sendspin` capability**, like every other setting whose
  feature the firmware may not have.
- **Default off.** It puts a second client on the network advertising itself
  to any Sendspin server that will have it, and it changes what the controller
  can assume about its own speaker. Neither should happen to somebody who did
  not ask.
- **⚠ `em_player`'s entity does not know about it.** With Sendspin on the
  device can be playing music the controller never sent, and the HA
  `media_player` would report idle over audible audio — the "control that
  lies" failure this file names most often (#53, twice). Closing it needs the
  device to report its Sendspin playback state; until then the note in
  `em_db.DEFAULT_DEVICE_CONFIG` is what carries the warning.

### Spotify Connect

`spotifyEnabled` / `spotifyName` run librespot on the device, so the Echo
appears in the Spotify app as a speaker and plays from it with nothing of ours
in the audio path.

**TWO GATES, NOT ONE, and collapsing them is the mistake to avoid.** The
`spotify` capability says the FIRMWARE can run an endpoint; `spotifyStatus`
(from `spotify_status` on the register message) says whether the librespot
binary is actually on the device. They fail for different reasons and want
different things said: "your firmware is too old" against "a file was never
pushed" — and a third state, `None`, means we have not heard from this device
and must not be reported as either.

`spotifyName` is pushed rather than left to the device because the controller
knows the LABEL and the device knows only its serial, and
`G090LF1180570SPJ` is not a speaker anybody picks out of a list. Changing it
restarts the endpoint, because the name is a librespot command-line argument
read once — without the restart, renaming would save, report success and
change nothing until the next reboot.

**librespot has no Android builds and has to be built.** The recipe is
`device/librespot/`, on top of the firmware's own compiler image so it links
against the same libc at the same API level as the binary it runs beside.
First run 2026-09-06: it built unmodified — 8.6MB, ELF32/ARM, needing only
libdl/libm/libc. Getting it onto a device is the section below.

**It emits 44.1kHz and there is no way to ask for anything else.** The design
originally passed `--sample-rate 48000`; no released librespot has that option
and neither does `dev`, and it refuses to start on an unknown one. The device
resamples instead, at 4-8% of a core while Spotify plays — the same cost
AirPlay carries, for the same reason.

### AirPlay

`airplayEnabled` / `airplayName` run shairport-sync on the device, with the
same two-gate arrangement as Spotify (`airplay` capability + `airplayStatus`).

**⚠ It is CLASSIC AirPlay, and the sub-label in the dashboard says so** rather
than letting somebody discover it. The reasons given here were three blockers
that all turned out to be wrong on 2026-09-11 (#79): Avahi is not required
(configure.ac ties AirPlay 2 to no mDNS backend — the gap is ~100 lines in
`mdns_tinysvcmdns.c`, which declares `ap2name` and `secondary_txt_records`
unused), nqptp does not use hardware timestamping and says so in its README,
and the stated floor is a Pi 2 / Pi Zero 2 W, which a 1.3GHz quad-A53 meets.
What is real is `shm_open` being absent from bionic, an ffmpeg cross-build,
five more libraries, and 512MB shared with Android. Classic still ships first
for a sequencing reason: it has not yet been proven to run on a Dot (#16).

The device side is version-agnostic: both put PCM on stdout. The sample rate
is **not** the difference it was recorded as — AirPlay 2's Buffered Audio is
AAC-LC at 44.1kHz, not 48kHz, so `internal/resample` stays in the path either
way. When an AirPlay 2 build lands it is a config value and a binary, not a
rewrite.

**The binary exists as of 2026-09-06, and getting there needed a compat
shim.** `device/shairport/` had never been executed. Five corrections got
`configure` through — two missing required libraries, bionic having neither
librt nor libpthread, a popt header that lies about `glob()`, and two
mis-spelled `--with` flags, one of which failed silently. Then two real
platform gaps, both answered in `device/shairport/compat/`:

- **bionic has no pthread cancellation at any API level.** It does have
  `pthread_cleanup_push`/`pop`, which is what made this a shim rather than a
  rewrite: `pthread_cancel` becomes a real-time signal whose handler calls
  `pthread_exit`, unwinding the handler stack that already works. The signal
  is also what returns a thread parked in `read()`/`poll()`, which is every
  cancel target shairport has. **`pthread_setcancelstate` is implemented for
  real** — a stub returning 0 would let the shim tear a thread down inside
  the critical section the caller was protecting.
- **`getifaddrs` is API 24 and we build at 22**, so it is implemented over
  netlink. Not over `SIOCGIFCONF`, which is shorter and cannot report a MAC —
  and `common.c` derives the **AirPlay device ID** from the MAC in the
  `AF_PACKET` entries, so that version would have handed out an all-zero ID.

The shim is injected with `-include` at MAKE time, never at configure time:
it pulls in `<time.h>`, autoconf probes libc functions by declaring them
itself as `char clock_gettime();`, and the conflict fails every check —
reported as `librt needed`, which points at something entirely fine.

**One fault would only have appeared on the device.** automake linked with
`clang++` (configure runs `AC_PROG_CXX`) although every object comes from a
`.c` file, and the NDK C++ driver pulls in `libc++_shared.so` — absent from
FireOS 5. Builds clean, strips clean, dies at exec. `CXXLD` is overridden and
the build now fails if that NEEDED entry returns.

Result: 516KB, ELF32/ARM, needing only libm/libdl/libc. **Whether it RUNS is
unproven** — that is the device's `airplayStatus` to answer, and the shim's
signal-based cancellation is the first suspect if a thread ever dies holding
a lock.

Its own config section (`streaming`) rather than a line in `playback`:
playback is about how audio sounds once it arrives and this is about where it
comes from, and a device overriding one has no reason to override the other.

### Installing the two binaries (`em_endpoint_bins.py`)

Both endpoints were announced, toggled and unusable until #16, because the
programs they run were built nowhere and there was no way to put one on a
device. `adb push` over USB was the only route — a cable on the Dot for every
install and every update, which is the friction OTA exists to remove.

**The store is fleet-level, the install is per device.** A binary is uploaded
once into `endpoint_bins/` beside the SQLite DB (inside the data volume, the
same treatment `oww_models/` gets) and pushed to each device from there.
Per-device upload would send the same ~9MB up the dashboard once per Dot and
would leave no way to answer "is this Echo running the binary I built?".

`POST /api/endpoint_binaries/{kind}` uploads, `POST
/api/devices/{id}/endpoint_binaries/{kind}` installs, both admin-only —
anything that can put a program on a device is.

**The transport is `_stream_file_to_device` unchanged, with
`require_verify=True`.** That is the firmware path, and it is exactly right
here: bytes land in `{dest}.part` and are renamed only once the md5 matches,
so a failed install leaves the previous binary — the one the endpoint is
currently falling back on — untouched. These are executables, and a corrupt
one fails at exec with an error naming nothing.

**Nothing is stopped first, deliberately.** Replacing the file is a rename
over a directory entry, so a running endpoint keeps the inode it is executing;
the new binary is picked up next time the supervisor starts it. Killing a
playing endpoint to update a file nobody has asked to switch to yet is the
more surprising behaviour.

**The status is RE-READ off the device afterwards, never assumed.** The
install stats `dest` over the same shell plane (`stat_command` / `parse_stat`,
mirroring the firmware's own `Report()`) and assigns the answer onto
`live.spotify_status` / `airplay_status` — which is what turns the Config
toggle from disabled to usable with no reconnect. Two rules there, both
learned elsewhere in this file:

- **An unreadable stat leaves the previous status alone.** A verified transfer
  followed by silence from the shell is a link problem, and recording "not
  installed" would undo a successful install in the dashboard. The endpoint
  reports `status: null` and the UI says it could not confirm.
- **The live Device is re-fetched after the transfer**, because the
  connection can drop mid-push and assigning onto a replaced object writes
  where nothing reads.

### And it fills itself (`em_endpoint_release.py`)

Uploading by hand is still one person at a keyboard per rebuild, which is the
complaint that started this, twice: *"das will ich als OTA und nicht mit einer
Datei die ich händisch updaten muss"*. So the store fetches from the published
`endpoints-v*` release and a device installs on connect, as the fourth
`reconcile_on_connect` payload (`_sync_endpoint_bins`).

- **Gated on the DEVICE'S OWN TOGGLE, never on a release existing.** Pushing
  ~9MB to every Dot because somebody cut a release spends a link measured at
  5-7% packet loss on a program nobody asked to run; turning `spotifyEnabled`
  on IS the ask, and it is the only signal carrying intent for THIS device
  rather than for the store.
- **The controller replaces only what the controller wrote.** Provenance
  (`.provenance.json` beside the binaries) records the tag and the md5 of each
  fetch; a stored md5 that is not the one recorded belongs to whoever uploaded
  it — a patched librespot being tested is the case — and overwriting that on
  a timer is help nobody asks for twice. Absent provenance reads the same way.
- **A release asset is checked exactly as an upload is.** `elf_problem` runs on
  the downloaded bytes too. A workflow can be edited, and a host build that
  reached a release would otherwise install itself on the whole fleet, which is
  strictly worse than one somebody had to click.
- **md5 decides, and size is the fallback — the reverse of what this said
  until 2026-09-19.** It said size was the only agreement the two ends can
  reach, because the firmware stats the file rather than hashing it. True of
  `airplayStatus` on the register message, and never true of the INSTALL,
  which runs over the shell plane — where an md5 tool has been available all
  along and the OTA transfer has used one to verify every push since it began
  verifying them. `stat_command` asks for both now.
  **The cost of the old rule is measured, not feared.** endpoints-v1.11.0 was
  cut to repair nqptp and shairport-sync-ap2, which could not resolve
  `localhost` and exited once a minute on a real device (#218) — and both came
  out at **exactly** the size their predecessors had, 38080 and 3067440, with
  different md5s: a ~100-byte function landed inside padding the linker was
  emitting anyway. Under the size rule the release that existed to repair a
  device would have been declined on every connect, silently, with the panel
  reporting the endpoint up to date. Two builds of one program differing by a
  small function come out the same size far more often than intuition suggests.
  Where the device produces no digest, the size comparison is what is left,
  unchanged and for its original reason: the alternative is re-pushing every
  binary on every connect for ever. The digest is checked for SHAPE rather than
  merely for being non-empty — a shell answering the md5 attempt with an error
  message would otherwise have that message stored as a hash, and two devices
  failing the same way would then compare EQUAL, which is a mismatch reported
  as a match. It is pure and in `em_endpoint_bins` for
  `refuse_install`'s reason: the suite cannot import `em_api`, and this decides
  whether 9MB crosses that link on every connect.
- **A shell that said nothing is not a missing binary.** `parse_stat` returns
  None when the marker never came back, which moments after a connect usually
  means the shell plane is not up yet — `reconcile_oww_assets`'s rule, and
  pushing on it is a guess rather than a repair.
- **A failed store refresh is never a failed install.** The store keeps what it
  had, which is very often already right; nothing here ever deletes.
- **The transfer is SERIALISED under `_ota_lock`, one kind at a time.** It is
  the same work in the same cost class as a firmware OTA — ~9MB of base64 over
  the shell plane, CPU-bound in this process — and three concurrent OTAs were
  measured stalling the event loop for 11.1s, which is the loop that sends
  speaker periods and LED frames. The automatic path makes that MORE likely
  rather than less: a controller restart reconnects the whole fleet at once, so
  every device reaches this inside the same second. Per kind rather than per
  device, so a hand-clicked firmware update can interleave between the two
  binaries instead of waiting for both, and bounded by `ENDPOINT_MAX_HOLD_S`
  for `OTA_MAX_HOLD_S`'s reason — `await ws.send(line)` in the base64 loop is
  the one step not itself `wait_for`-bounded, so a device that stops reading
  would hold the queue rather than only stalling itself.

**The ELF header is checked at upload and the version is not.** The likely
mistake is a host build — `cargo build --release` without the target, or the
x86 binary `./configure` produces when it finds the host compiler — a
plausible file with a plausible name that no device can exec, from a build
that succeeded. `elf_problem` names which mistake it is. It cannot go further:
these are upstream programs with no version string of ours in them, so md5 is
the only identity either end can agree on, and `matches_store` is three-valued
because the device stats the file rather than hashing it — a size match is
suggestive, never proof, and `None` means "cannot tell" rather than "no".

## Fleet vs device scoping (schema v8)

Every key belongs to one of six sections in `em_config_sections.py`;
`get_effective_device_config` = fleet overlaid with the device's overridden
sections (`use_global_config` is derived, never authoritative). Guarded by
`tests/test_config_sections.py`: the partition is total (new key → a section,
same change); `dashboard.jsx`'s `CONFIG_SECTIONS` mirrors it (JSON, no
comments); `STATE_KEYS` are never scoped. **`DEVICE_KEYS` (`sshEnabled`,
`sshAuthorizedKeys`) are never fleet-inherited**: a device without its own
value gets `DEVICE_KEY_DEFAULTS` (off), the fleet POST strips them, and
`POST /api/devices/{id}/ssh` is their only writer. Reverting discards values. Writes
push the **effective** config via `apply_live_config`, never the body. A fleet
edit is ignored by a device overriding that section — such a control must say
so. **Controller-consumed keys are mirrored in `handle_control` AND
`apply_live_config`** (`tests/test_config_mirrors.py`). **Every key has a
type in `em_config_types.KINDS`** (one bad value drops the device's whole
push): POSTs refuse `bad_config_value`; pushes filter (`drop_invalid`,
`well_typed`); `tests/test_config_types.py`.

## Persistent activity stats

One `turns` row per turn. **Cost: one insert per turn, one upsert per
30s/2s, nothing per audio frame.** Absent measurements are NULL, never 0.

- `vad_start_ms` `-1` = HA's VAD never engaged; NULL = predates the column.
- Delivery (v7) `playback_stats` attach to `device.last_turn_id`, consumed on
  use. Rollups `wake_counters`, `device_metrics`; `turn_history` hydrates from
  `turns`. **`send_ms` is never delivery.**
- RTT (v9/v10): seq-stamped pings, one monotonic clock; **new RTT fields need
  `drain_rtt` and `record_device_stats`** (`test_db_instrumentation.py`);
  rates not counts; MTK RF counters are structurally zero — never surface
  them. Excursions are TCP retransmission; both ends run thin-stream TCP;
  `WS_PING_TIMEOUT_S` 30. Link loss (v26, `drain_tcp`, `tcpUpRetrans`):
  per-connection deltas, NULLABLE; the Link tile grades loss, not RSSI.
- **Recordings** (v12, `saveUtterances`, default OFF): tapped **below the
  denoiser**; `KEEP_PER_DEVICE` 10, so read only through
  `em_recordings.resolve`; fetched via `API.blob`.
- **Wake samples** (v29, `wakeClipCapture`): pre-roll only while enabled and
  only from a streaming Echo — never `0x07` session audio; reset on session
  close and `owwOnDevice` change. Admin-only, 50 per device, never written
  continuously, never auto-fed to training.

## The emOS console password

`consolePassword` gates emOS's USB console. **A nod to security, not Fort
Knox** — do not harden it. **Provisioning deletes the record**; the full
effective config is pushed on every connect, so it returns. `em_console_pw`
hashes before storage (`<iterations>:<salt>:<hash>`), matching init
(`emos/init/pwcheck.c`). Reads return the `__unchanged__` sentinel; empty
removes, via an explicit button. **An unparseable record means no
password**, both ends. Disabled only when every device POSITIVELY reported
Android (`fleet_base_os`). Redacted by key (`redact_config`) and shape
(`_PW_RECORD`).

## Support bundles (`em_support.py`)

`GET /api/support/bundle` (admin), `docs/support-bundle.md`. **An allowlist,
always.** `tests/test_support.py` checks secrets appear nowhere in the
serialised bundle. No speech and no opt-in (`build()` has no `transcripts`);
labels pseudonymised; no SSID/BSSID/IP; account names (from the user table,
longest first) → role; sizes, never paths; serials included.
`log_levels` are read from the loggers. CPU over 1m/5m/1h, a half-empty
window omitted. An allowlisted key nothing produces is caught by
`test_metric_fields_match_what_the_reader_returns`. Log lines sanitised
(quotes before URLs), transcript lines dropped whole. `controller_log_tail`
(`LogRing`, 2000, no `aiohttp.access`) and `device_log_tail` (`thin_noise`).

## OTA update system

**Irreversible territory: firmware lands in the rollback slot and is booted.
Each check below stands between a bad transfer and a device crash-looping
onto nothing.**

A/B slots: `/data/local/bin/server` → `server_a`/`server_b`;
`start_server.sh` flips after 3 fast exits (<15s). Pushed over `/shell`. The
supervisor logs to `/data/local/etc/echomuse/supervisor.log`
(`em_api.SUPERVISOR_LOG`), collected on the next connect. emOS kernel crashes:
`em_crashlog` reads `last_kmsg.prev`; clean only on `reboot: Restarting
system`/`Power down`; marker after a complete read; SSIDs dropped.

- **Updates are serialised controller-wide** (`em_ota.queue`, both entry
  points, plus `em_oww_sync.sync`): fetch inside the lock, release in a
  `finally`, failures do not stop the queue, `MAX_HOLD_S` 300s, `update_queued`
  reported apart.
- **The shell lock is released only by its owner** (`em_shell.owners`).
- **Probe the destination directory first** — a backstop, not a gate.
- **Android-only payloads gate on `Device.android_userspace`** (False only on
  a positive `base_os: emos`) at all three call sites (`on_connect`,
  `_post_debloat` → `not_android`, `_run_update_locked`), asserted per site.
  `sync_start_script` is not gated.
- **md5 decides success**: write `{dest}.part`, rename on match; a failed
  verify never reaches `ln -sf`. **Never delete the destination before
  sending.** `TransferResult` names the stage; a silent shell is a link
  fault. No `cut`; firmware `require_verify=True`. Free space via
  `parse_free_mb`; unreadable = carry on.
- **Release assets must be signed** once `em_release_sig.KEYS` holds a key:
  `em_releases.download` (all four install paths) verifies `<asset>.sig`
  (Ed25519 over tag + name + sha256) on download AND cache hit, and refuses
  otherwise (`why_failed` gives the reason). Empty KEYS = not enforced. User
  uploads are exempt. Signing is `tools/sign_release.py`, off GitHub and off
  this box; the key PR also turns release workflows to drafts (immutable
  releases forbid adding a `.sig` after publishing).
- **The running version is refused** on a single update (`already_running`),
  skipped in a fleet one (`extract_binary_version`); `force` must stay; the
  upload token is popped only on commit.
- Firmware cache (`em_firmware.py`): md5 decides a hit; a cache failure is
  never an update failure; never `Path.with_suffix` on tag names.
- Payloads live only in `controller/device_payloads/`, each with an update
  path (`test_deploy.py`). `sync_debloat` checks the `pm hide` list with
  `grep -qx`; `POST /api/devices/{id}/debloat` is required.
- `com.amazon.whad` is `PERSISTENT`: `pm disable` is ignored, `am force-stop`
  is a no-op, and `pm hide` leaves it running until the next reboot.
- **All payloads reconcile on connect** (`em_reconcile.on_connect`):
  sequential, each step caught alone, debounced 15 min with the stamp claimed
  first and given back on an unfinished run (`_after_failure`, `RETRY_S`);
  probes carry `em_shell.OK_MARK`. **Every device carries the full wake word
  asset set; the reconcile never changes the mode** (AST tests). **The Echo's
  `degraded` report naming a wake word file overrides the debounce**
  (`em_reconcile.on_degraded`, `is_asset_fault`; left to an on_connect in
  flight, one per `RETRY_S`), and a repair delivering a `SCORER_NAMES` file
  is followed by the config — the Echo retries a failed scorer only on a push
  (#1355).
- **Every verified rename is flushed** (`em_shell.FLUSH`, before and after
  the `mv`): md5 reads the page cache, and a reboot inside writeback left a
  new libonnxruntime.so at 0 bytes (#1355). Always exits 0.

## emOS update (`em_emos_update.py`, #573)

**Irreversible: this rewrites the boot partition over the network. An image
that fails before init, or a power cut in the ~1s write, needs TWRP and a
cable.**

The running image is read off `mmcblk0p10`, its kernel, load addresses and
cmdline kept byte for byte, the ramdisk rebuilt from the release's init, and
written back (`POST /api/devices/{id}/emos_update`, on `em_ota.queue`). Same
path for amonet 1 and 2. `run_update(io)` is tested against a real shell
(`tests/test_emos_update_flow.py`); `_EmosIO` decides nothing; tools probed
by running them; `dd conv=notrunc`. Gates in order: confirmed boot
(`boot.state` 0); `reference_problems`; `boot-good.img` md5 equals the running
image; `init_supports_trial` (asked of the binary); `built_problems`;
read-back after `drop_caches`, undone from `boot-good.img` on mismatch.

- **Trial mark** `/data/emos/update.pending`: written before the flash,
  removed on re-registration; init rolls back after three unconfirmed boots
  (`WATCH_S`). A controller down through that window costs a good update — by
  design.
- Confirmation is stateless (`status_on_connect`); `settle_on_connect`
  reports `/data/emos/rollback.last`; redial vs restart by kernel uptime.
- GA skips `emos-v*-ea.N` by flag and name (`choose_release`); order by
  `version_key`, never list order.
- Radar shares biscuit's 32-bit init; `keep_initramfs` is checked by
  structure, never kernel hash.

### The ring turns while an update runs (#38)

From the room, an update in progress and a device that has died again are the
same dark ring, and on 2026-09-10 somebody spent an afternoon unable to tell
them apart. `update_anim` (`em_scenes`) turns the ring during the transfer,
pushed by `_leds_updating` and handed back by `_leds_update_done`.

Four things are load-bearing:

- **`rotate` with ONE colour paints a static ring.** It walks a palette around
  the twelve LEDs, so a single-colour scene — the default among them — renders
  every LED identically on every frame. That is indistinguishable from an idle
  device, which is the precise ambiguity this exists to remove, and it fails
  silently. Single-colour scenes therefore use the head-and-trail `spin`, the
  same branch `spin_anim` already takes. Pinned by test in both directions.
- **Slower than the spinner, and the test says so.** The spinner covers think
  time measured in seconds and must read as activity; a transfer takes a
  minute or more, and that cadence over that long reads as agitation in the
  one place a user is already anxious.
- **The clear is in a `finally`.** The paths that skip the happy path are the
  failure ones, and a device left turning after a failed update inverts the
  question the ring answers. The 180s TTL is a dead-man for a controller that
  dies mid-update, never a substitute — 180s of spinning after a failure is
  still wrong. Sized above `_stream_binary_to_slot`'s own 120s ceiling, or it
  would clear while the transfer was still running.
- **It hands the ring BACK, not off.** The HA ring light owns the resting
  colour, so `_leds_update_done` repaints it; blanking would turn a light HA
  believes is on into a dark ring on every update.

**It cannot survive the restart, and the notes must not promise it does.** The
firmware rendering the ticker is the firmware being replaced, so at
`kill $PPID` the ring freezes on its last frame until the new binary paints
something. Frozen reads as mid-update rather than off, which is still the
better of the two, but it is not an animation.

### Installing a binary restarts the endpoint running the old one

**A rename replaces a directory entry, not the inode a process is executing.**
So installing over a running endpoint reported success, matched md5, and left
the old code running indefinitely — and the only symptom was that the thing
you installed it for still did not work, which is indistinguishable from the
new binary being broken. Noted as "known, not fixed" in #24, then met again
the day the metadata-capable shairport-sync shipped.

**The comment that justified doing nothing was written about a PLAYING
stream, and it is right about that case.** Killing a receiver somebody is
listening to, to update a file nobody has asked to switch to yet, IS the more
surprising behaviour. It is wrong about the common case, where the endpoint is
idle and doing nothing silently wastes the install. Watch for this shape: a
true sentence about the rare case, load-bearing for the common one.

Telling them apart needs to know who owns the music plane, and that is the
controller's knowledge — no frame of an endpoint's audio passes through here,
which is exactly why `audio_source` exists. So `em_endpoint_restart.decide` is
the judgement and the device gets only the verb.

- **`endpoint_restart` is a capability**, announced rather than assumed. An
  unknown control message is ignored SILENTLY at both ends, so a controller
  that assumed it would report "restarted, the new binary is live" about a
  process still executing the old inode — the exact failure the message exists
  to end, with a reassuring sentence on top.
- **The device answers what it ACTUALLY did**, and that is what gets reported.
  The decision says what should happen; the reply says what did. They come
  apart when an endpoint stops between the health report and the message
  arriving — rare, and precisely where a confident sentence would be wrong.
- **No answer is not "no".** A device that went quiet has not told us the old
  binary is still running, so `restarted` is None there and the note says so
  rather than inventing the missing half.
- **A different source playing does not protect this one.** Spotify playing
  says nothing about whether anyone is listening to AirPlay; reading "something
  is playing" as "leave everything alone" would make the install a no-op
  whenever the Echo happened to be in use at all.

### Firmware auto-update, and why the window IS the feature (#21)

Home Assistant updates the add-on by itself; firmware had no equivalent, so a
fleet stayed behind until somebody remembered. `auto_update_loop` closes that,
and every decision it makes lives in **`em_autoupdate.py`, which is pure** —
the cost of a wrong answer is a reboot in somebody's evening, and that is
worth enumerating rather than reading out of an `if` chain inside a coroutine.

**"Install whenever a release appears" would have been a worse product than
nothing.** An OTA here is not a background download: the device reboots, and
on the way it can roll back. Anyone standing in the kitchen at the time
experiences that as the assistant being dead. The window is what turns a
chore into a scheduled maintenance minute instead of an ambush, so it is
required rather than optional — `enabled` with no window installs nothing.

Six things it gets right that are easy to get wrong:

- **An unparseable window is REFUSED at the PATCH, not stored.**
  `parse_window` returns None for anything it cannot read, and None disables
  the feature — so a stored-but-unreadable window is a switch reading "on"
  over a feature doing nothing, which is the worst available outcome because
  the operator believes their fleet is updating itself. Empty is still
  allowed and still means off; that is how it is turned off without clearing
  the switch.
- **A window whose ends are equal is refused too.** "No time at all" and
  "every time" are both defensible readings, and that is exactly the problem:
  whichever one this picked, the other is somebody's fleet rebooting at a
  moment they thought they had excluded.
- **Half-open at the end, and it may cross midnight.** 03:00–05:00 includes
  03:00 and excludes 05:00. Overnight is what most people mean by a
  maintenance window, so the wrap is handled in the comparison rather than
  rejected at parse time.
- **Cannot report is not silent.** A device whose firmware predates
  `audio_state` has not told us it is idle. Rather than refusing all older
  firmware — useless for exactly the fleet most behind, and the way out of old
  firmware is an update — the question narrows: if no local endpoint is
  switched on there is nothing an unknown could hide, and it proceeds. If one
  is, it waits for a device that can say. A device that IS capable but has not
  reported yet gets the same treatment, because the capability says it can
  say, not that it has.
- **One device per tick, through `_run_update` and `_ota_lock`.** Three
  concurrent OTAs stalled the event loop for 11.1 seconds (measured
  2026-09-02), and that loop is what sends speaker periods and LED frames — so
  a device answering somebody pays for a device being updated. Unattended, at
  03:00, across a fleet, that is the failure nobody is awake to see.
- **A failure halts the rest until the window closes.** The first device that
  does not come back is evidence about the BINARY, not about that device.
  `_auto_update_halted` is surfaced on `/api/system/status` and in the panel,
  because a stop visible only in a log is a stop nobody finds until they
  wonder why nothing updated. It clears when the window closes: a halt is one
  night's evidence, not a permanent verdict.

**The window is local time, and the container's TZ decides what that means.**
`time.localtime()` reads the container clock, which is UTC unless something
set `TZ` — so an unset TZ silently turns "03:00-05:00" into 3am UTC, the
middle of the evening in half the world. Supervisor sets it under the add-on;
`docker-compose.deploy.yml` and `.env.example` carry it for the standalone
container. It is also not left to trust: `/api/system/status` reports
`local_time` and the panel prints it beside the field, because a window is
only as good as agreement about what time it is.

It bypasses nothing. `_post_device_update`'s own refusals still apply; the
duplicate check in `decide` exists so the common case does not spend a request
to be told no. Every start, finish and halt is a log event on the device
itself — an update that happened while nobody watched has to be findable
afterwards, or the first sign of it is a version number nobody recognises.

### A byte-for-byte match is proof, not a heuristic (endpoint adoption)

**The provenance rule protects the wrong set.** `needs_fetch` refuses to
overwrite a binary the controller cannot prove it wrote, so that a patched
build somebody is testing survives the next poll. Correct — but it cannot
tell that build apart from a file downloaded off the releases page and
uploaded through the dashboard, because the record that would distinguish
them is the record that is missing. Every store filled before provenance
existed, and every store filled by hand since, was therefore frozen: the
published build never arrived, and the panel said only "uploaded by hand".

`digest_index(releases)` closes it. GitHub reports each asset's sha256 as its
`digest`, and `em_endpoint_bins.stored()` now records the store's sha256 on
the same pass that computes its md5 — so "is this file one a release
published?" is answerable with no download at all. A match is not evidence
about the file; identical bytes ARE that build.

Four properties worth keeping:

- **Every release is indexed, not just the newest.** The case that matters is
  a store holding an OLDER published build — which is precisely what needs
  updating, and is invisible if only the selected release is compared. Live
  example: a fleet holding `endpoints-v1.0.0`'s shairport-sync while
  `v1.1.0` was published.
- **Absence never matches.** No `digest` on the asset (older releases, other
  hosts), no `sha256` in the store (a scan by an older controller), or no
  release list at all — each resolves to "cannot tell", which is the existing
  behaviour exactly. Adoption is additive: without evidence nothing changes.
- **Provenance still wins where it exists.** A recorded write is a stronger
  statement than a hash match and keeps deciding, so an adopted answer is
  only ever reached where the old code said `unmanaged`.
- **The panel says which.** `adopted: True` renders as "recognised as
  <tag>'s build" rather than "uploaded by hand" — somebody who really did
  upload that file deserves to know why it is now going to be replaced.

The cost, stated plainly: a deliberately held OLDER PUBLISHED build is now
updated. A build compiled locally is not, because it matches nothing. Pinning
a published version is a separate feature and does not exist.

### The releases page size is a visibility rule, not a performance knob

**Three selectors read ONE releases list** — firmware `v*`, `emos-v*`,
`endpoints-v*` — and for a long time they shared `per_page=10`. That makes the
release CADENCE of one namespace decide whether another can be seen at all.

Measured on the live controller 2026-09-11: ten firmware releases had
accumulated in front of `endpoints-v1.1.0`, putting it at position 12 of a
10-item page. `/api/endpoint_binaries` answered `"release": null` about a
release that existed, was two days old and carried both assets. Nothing failed,
nothing logged, and the visible consequence was two steps removed from the
cause — the "Use the published build" button never rendered, so the store kept
`endpoints-v1.0.0`'s shairport-sync, so the AirPlay volume feature shipped in
firmware 2.26.0-fx.1 could not work on any device.

`_github_releases(repo, what)` is now the only place a releases URL is built:
`RELEASES_PER_PAGE = 100` with `MAX_RELEASE_PAGES = 3` behind it, stopping at
the first short page so the normal case is one request. Bounded rather than
unbounded because a repository with thousands of releases must not turn one
poll into a hundred requests.

**It returns None for a FAILED poll and a list for a real empty answer**, and
the difference is load-bearing: the endpoint fetcher returns its previous
cached answer on failure, because a network blip is not evidence that a release
was withdrawn. Collapsing the two puts every fleet one bad DNS lookup away from
"nothing is published".

`tests/test_release_paging.py` pins the page size, the bound, the
single-URL-construction rule, and — as the regression's own record — that
`em_endpoint_release.select` finds the endpoints release at position 12 of the
full list while a 10-item slice hides it. The selector was never wrong; the
page was short.

**One `DEFAULT_GITHUB_REPO`, because there were three and they disagreed.** The
firmware poll defaulted to this fork while the endpoint and emOS polls defaulted
to `wilbowes/EchoMuse`, which publishes no `endpoints-v*` at all — so a fresh
install with nothing configured answered "nothing is published" for ever,
correctly, about a different repository.

## The build resolves no identifier, so a deleted helper ships silently

`esbuild --bundle=false --jsx=transform` rewrites JSX and nothing else. It
never resolves a name, so a helper whose definition is gone compiles exactly
as cleanly as one that is still there, and the failure waits in the browser
on the one click that reaches the dead call.

**The redesign commit 2806f5c deleted the 145-line `_ADB` block** — the whole
ADB-over-WebUSB client — and left its three call sites and its comment header
standing. CI stayed green, the page loaded, the dashboard worked, and the one
thing that broke was the provisioning wizard's Connect step:
`_ADB.Client.requestDevice()` threw a `TypeError` **before** the USB picker
could open, so the browser showed no dialog at all.

That last detail is the diagnostic one. An empty picker and no picker are
different faults: Chrome opens a picker with nothing in it when no device
matches the filter, so **no dialog means `requestDevice` was never called**.
Reported from hardware as "Chrome asks nothing" with a working cable, a
working `adbd` (`sys.usb.state = mtp,adb`) and an https origin — which is
indistinguishable from a cable fault until somebody opens the console, and
three cables were tried first.

`tests/dashboard_definitions.test.mjs` is the guard, and it is about the
SHAPE rather than about `_ADB`: any `_Name` **called** (`_Name.` or `_Name(`)
must be defined in the same file, so the next deletion is caught without
anybody having predicted which name it will be. Three things it gets right
that the first version did not:

- **Strings are NOT stripped, only comments.** Pairing quotes in JSX is not
  something a regex can do — one apostrophe in prose swallows everything up to
  the next quote — and a stripper that gets it wrong reports on whatever the
  damage left behind. The reference shape is narrow enough that a string
  cannot fake it: `target="_blank"` is a mention, not a call.
- **Class methods count as definitions.** `async _pump() {` carries no
  declaration keyword, and its own definition line matches the reference
  shape — so without a second pattern a method only ever called on `this`
  reports as missing from the file that defines it.
- **One name must be FOUND, not merely not-missing.** A regex that stopped
  matching would report success on an empty set, so the guard also asserts
  `_ADB` is both defined and used. A net that catches nothing looks identical
  to a net over nothing.

## Provisioning wizard (`dashboard.jsx`, `_WIZARD_STEPS`)

**Irreversible territory: boot partitions on hardware nobody is watching.
Every rule here was broken once, silently.**

- The failure panel shows the reason (`_stepFailureReason`) and offers only
  what can help (`ensureF1r30s` + `_F1R30S_SHA256` before `runPatchBoot`;
  escrow restore only with `emosRef`/`restored`).
- The finishing reboot belongs to the last step. **No step reports success
  having done nothing.** `_pmNotReady` matches both shapes; `_pmVerdict`
  stops only on rejection.
- `waitForFramework` polls `sys.boot_completed` and `pm path android`, 10 min,
  throws. **Expect 163s** for a post-unlock first boot; a slow boot is not a
  hang, and pulling the cable powers the Dot off and boots Android.
- **A lost device makes a step hang**: the USB `disconnect` listener and an
  epoch counter end it — never a `shell` timeout. `_STEP_MODE` is enforced at
  every step (in Android `other-boot` is the unlock payload).
- OOBE muting (`keyevent 25`) is best effort. `SmartHomeWifid`: name from
  `init.svc.*`, `stop`, then kill.

### Radar (#1017, 2026-10-23)

Recognised from `/system` (`_echoBoard`, `echo_board.test.mjs`), refused on
FireOS, board sent with the build; **read off the device, never the page**.
`donorVerdict` skips biscuit's bootloader fingerprint. Restoring to stock:
finish on `_b`.

### Donut (2026-11-10, first run on hardware 2026-11-15)

As radar: `AEODN`/`donut_puffin` from `/system`, emOS only, no LK fingerprint
(kaeru). Its 32-bit FireOS 6 runs on a **64-bit** kernel, so the gate wants
arm64 for it, and its WiFi files are the SDIO modules
(`_emosSystemFiles().donut`), not MT6620's tools. Its FireOS has **no
`e2fsck`**: emOS carries its own (#1182). TWRP's format of /data sets max
mount count 10, so e2fsck runs a full check every tenth boot (0.07 s).

**The emOS flow has no wake word asset step** (#1183): the on-connect
reconcile delivers them and the Echo reports `degraded` until they land.
Steps are addressed by id (`_E`), never position. `AdbClient.close()` is
bounded (3 s); an unbounded close hung step 1 on the donut's TWRP.

### The emOS flow, and what a run against real hardware found

Every check must be able to fail:

- Test that a thing RUNS (`su -c "id -u"`), not that a file exists.
- **A probe that cannot run never reads as a pass** — sentinels (`_CLEARCHK`,
  `_MBCHK`, `_DBCHK`); run a probe in the shell it will use.
- Verify the bytes written, not the containing block.
- Recovery is a ramdisk: steps 4–5 call `prepareTwrpForInstall`.
- Only the banner tells TWRP from Android; read `build.prop` from
  `system_<slot>` (`readFireosBuild`).
- **amonet v2.0.0 is refused on evidence, never absence** (`_unlockVerdict`):
  `_amonetLk` on `lk_a` by GPT name (`8816885824790500` amonet 1,
  `88168858407b0500` v2.0.0), TWRP ≥ 3.7 except `-bboeN`, Android 6+. An
  `_x` alias on a v2 device is #598 — refuse.
- **Before the first read that feeds a write, anything unreadable refuses**
  (`donorVerdict`, `donor_gate.test.mjs`): unlock, recovery, layout, the
  system slots the image or its way back needs, and every stock kernel must
  agree on one FireOS generation; unknown LKs refused; `_emosSystemFiles`
  non-empty.
- Serial completion markers are assembled on the device; a failed step
  releases the port.
- Uploads: `_bootImageLength`, then 512KB pieces (`em_chunked`), memory only.
- Leave a `wpa_supplicant.conf` skeleton, never overwrite one. Clear
  `console.pw` at install; ask of anything on `/data` whose it is.
- The packer checks the reference's md5, not its image id.
- `/api/devices` is a bare array. **Success is REGISTERING** (`firmware_ver`);
  nothing may depend on the wizard being closed.

**Stock is preserved; emOS always goes in `boot_a`** (#544).
`classifyBootSlots`/`chooseBootSlots` (`tests/slot_choice.test.mjs`): A+B
stock → overwrite A; A only → copy to B through `_writeBootPartition`, touch
A only if verified; B only → build from B, write A; neither, or no B →
refuse. Escrow reads `plan.donorDev`. Ours-vs-stock by `emos.system=` or the
full `ramoops.mem_address=0x44400000`. BCB set to A (`_activateBootSlot`).
`emos.system=` from TWRP's by-name map, never BCB or suffix. v1 gated out.
The restore shares `_writeBootPartition`.

### The one partition the wizard writes

Patch Boot Image is the only write; never preloader, LK, amonet payload or
TWRP. **TWRP and Android map names differently** (TWRP `boot_a`=p10; Android
`boot_a`=p17), so `classifyBootTarget` matches suffixes and reads every alias.
`dd` stderr logged; `ANDROID!` checked before patching; cmdline read back;
failures leave the device in TWRP.

### Diagnostics when a step fails (`em_support.build_provision_diagnostics`)

Raw probes go to `/api/provision/diagnostics` and are **redacted on the
controller, never in the browser**; allowlisted by probe and key, JS list
pinned to Python (`tests/test_support.py`). emOS steps use `_EMOS_PROBES`
(`net_log`, `_probe_net_log`).

## The Updates tab shows emOS, because nothing else could

**A user looking for a new emOS found silence, and silence read as "nothing
to do."** The firmware check matches `v*` tags with a `server` asset; emOS is
deliberately `emos-v*` so the OTA poller can never select it (see the root
CLAUDE.md on versioning). That separation is right and stays — but it meant
the one place somebody looks for an update structurally could not mention the
half that was behind. Measured 2026-09-20: a device sat on `emos-v0.5.0-fx.1`
five days after `0.6.0-fx.1` shipped the DNS proxy, so no bionic-linked
program on it could resolve a hostname and Spotify Connect restarted every
minute.

`GET /api/devices/{id}/emos` answers it, and the panel below the firmware one
shows it. Four things are load-bearing:

- **The version is asked when the tab opens AND carried on the register
  message, and the second half arrived later.** This bullet read "not carried
  on the register message" until 2026-09-21, and the reasoning behind it was
  sound: `base_os` rides register because `reconcile_on_connect` needs it the
  instant a device connects, this had ONE consumer and it was a tab somebody
  opened, and probing costs no firmware release so the whole fielded fleet got
  the panel at once.

  **It stopped being true when a second consumer appeared.** A ~26s shell
  probe per device is affordable for a tab and impossible for a list, so the
  emOS version could not appear anywhere a person would notice it — a fleet
  with three devices behind read as a fleet with nothing waiting, which is the
  same silence this whole section exists to end, one level up (#255). It now
  also rides register as `emos_ver` and is stored (schema v23); the tab still
  probes, because it is the page somebody opens when they are about to write a
  partition and a release cut two minutes ago should be visible there.

  **The general shape is worth more than the fix: "ask where the consumer
  needs the answer" is a rule about the CONSUMERS, so it expires when one is
  added.** Nothing here would have said so — the old bullet named the single
  consumer as part of its justification, which is what made the staleness
  findable at all, and is worth copying wherever a decision rests on how many
  callers something has.
- **"Cannot tell" is a third state and never collapses into "up to date".**
  An offline device, a shell that did not answer, a GitHub poll that failed:
  each leaves `comparable` false. Reporting the reassuring answer for a
  measurement nobody took is exactly how the device above stayed behind.
- **`em_netflash.strip_tag` is not cosmetic.** `version.parse` answers None
  for `emos-v0.6.0-fx.1` and a clean tuple for `0.6.0-fx.1`, so comparing the
  stamped strings does not fail loudly — it reports "cannot tell" for every
  device for ever, and the panel goes quiet instead of wrong.
- **The button is offered unless the device is PROVABLY current**, rather than
  only when it is known to be behind. Gating on "known behind" would strand
  the device whose stamp cannot be read, which is the one case least able to
  help itself.

### And one indicator over four things that update apart (`em_updates.py`)

**Four things version independently and a user had to check four places for
them**, reported in those words: emOS, firmware, the streaming endpoints and
the controller, updated by an OTA, a partition write, a file push and the
user's own `docker compose pull`. Two were prominent and two were not, and the
split was not a judgement about importance — it followed what the controller
knew cheaply. Which is why the emOS version, the one behind a 26s probe, was
the one nobody could see.

`em_updates` folds the per-device tracks into one answer and `/api/devices`
carries it as `updates`. Four rules:

- **THREE answers per track, never a boolean.** `available`, `current`,
  `unknown` — and aggregating is precisely where the third one gets lost,
  because a count of "devices with updates" reports every unreadable device as
  a device with nothing waiting. So `fleet_summary` returns the availables and
  the unknowns as separate numbers, and they never overlap: a device with one
  of each is counted once, as needing an update, or the two would add to more
  than the fleet.
- **The comparison is server-side, and that is the change rather than an
  implementation detail.** `dashboard.jsx` used to derive `needsUpdate` itself
  from a string inequality on the firmware version, so the row, the fleet
  summary and the device's own Updates tab were three rules free to disagree
  about one device. `em_netflash.update_status` is a fourth reader of the same
  question and `tests/test_updates.py` pins that the two agree rather than
  assuming it.
- **Tracks are NAMED, not counted.** An OTA and a partition write are not
  interchangeable, so "2 updates" tells the reader nothing they can act on.
  The badge's title names them and `updateTracks` in `strings.js` translates
  them.
- **The controller and the endpoint store are deliberately NOT per-device
  tracks.** There is one controller and one store, so folding them in would
  make "3 devices have updates" mean something different depending on which
  tracks happened to be counted. The controller keeps its own advisory banner,
  which is the right shape and must stay advisory (`tests/test_deploy.py`).

**A per-device endpoint track is the piece that is missing**, and it is
missing for a measurable reason rather than an oversight: `spotify.Report()`
and `airplay.Report()` carry the binary's SIZE and no digest, so "is this
device's librespot the published build" has only a weak answer. The store's
own state is known exactly (`em_endpoint_release.published_state`); the
device's copy is not. An md5 computed once at endpoint start would close it —
see #255.

**Whether a reflash may be offered is decided once, server-side.**
`em_netflash.preview` is the head of `preflight` — literally, `preflight`
calls it — so the button and the flash cannot disagree about eligibility.
`preview` answers everything readable without the boot image; `preflight`
adds the header and kernel-architecture checks, which is why the endpoint
returns `eligible` and not `willSucceed`. The panel renders the server's
`reasonText` verbatim rather than re-deriving a reason, the same posture as
the debloat button.

### The only path that READS a file off a device, and where its limit was met

**The reflash refused at offset 0 twice on a healthy device, and called it
corruption.** `_pull_range_from_device` asked for 1MB at a time, kept the
encoded chunk in a shell variable and digested it with
`printf %s "$__R" | base64 -d | md5sum`. 1MB of binary is 1.37MB of base64,
which is past `MAX_ARG_STRLEN` (128KB) for any `printf` that is a binary
rather than a shell builtin: the digest step died, `md5sum` weighed an empty
pipe, and the mismatch was reported as bytes that arrived wrong. Measured
2026-09-20 on a live emOS Echo — the bytes were intact both times, and
nothing was written to a boot partition.

Everything else in this controller PUSHES, and a push decodes on the device,
so this limit exists on exactly one code path and the first thing ever to
run it was a network reflash against hardware.

- **The digest is a second `dd` of the same range**, not a re-hash of the
  base64 just built. Two reads of a block device nothing is writing return
  the same bytes, and what the digest has to prove here is that what arrived
  decodes to what the partition holds. What it gives up — a file changing
  between the two reads — is why this stays what its docstring already called
  it: a boot-partition reader, not a general file fetch.
- **The chunk no longer passes through a shell variable at all.** It streams
  between two sentinel lines. The general rule is that a variable is not a
  way around an argument limit; it only moves where the limit is met — and
  `echo` being a builtin everywhere while `printf` need not be is what let
  the two halves of one command disagree in silence, the same command
  reporting a complete chunk and a digest of nothing.
- **An empty digest is named rather than called corruption.** A device that
  answers with the md5 of no bytes has not weighed the chunk, so the bytes
  are unverified rather than wrong — and the difference is which half the
  next person looks at.

**The header read is what made it look like a device fault.** 64 bytes go
through the same pipeline and always worked, so every cheap probe agreed the
partition was readable and only the expensive one failed. A size-dependent
failure passes every small test, which is why `tests/test_shellpull.py`
drives the real function at a megabyte rather than at a sentence.

### And then the write did not write, in thirteen milliseconds

**The second attempt read the partition fine, built the image, staged it, and
reported that the boot partition did not hold what was sent.** It did not:
nothing had been written at all. Measured 2026-09-20 from the shell-session
timestamps — the write command opened a session at 22:07:01.922 and closed it
at 22:07:01.935. Thirteen milliseconds for 6.9MB.

**A bare `dd` is Amazon's toolbox binary out of `/system`, which emOS
mounts.** The tool is present, the name resolves, and its NetBSD `dd` rejects
`conv=fsync` — a GNU/busybox extension — outright. The read-back then took
369ms, which is exactly what reading 6.9MB off eMMC and digesting it costs, so
that half was working and honestly reported a partition that had not changed.
`flash_cmd`, `restore_cmd` and `read_back_cmd` all go through `busybox` now,
and a test pins all three rather than the one that was measured.

Three things came out of it that outlive the flag:

- **The device said what was wrong and nobody read it.** `flash_cmd` ends
  `2>&1` precisely so dd's account reaches us, and the call site discarded the
  return value. `em_netflash.wrote_bytes` parses the byte count out of it, and
  a count that is absent, zero or short each mean something different: absent
  is "dd did not say", which is NOT zero and must still be verified, because a
  write we cannot account for may have happened.
- **`_shell_run` ends a command after five seconds of SILENCE, whatever
  timeout it was given.** Right for everything else here — those commands
  answer at once or not at all — and wrong for `dd`, which speaks only when it
  is finished. Left alone it would have returned an empty string mid-write on
  the first flash that actually ran, and the caller would have read that as a
  command that did nothing. The partition writes pass `idle=` now; the default
  is untouched.
- **A failed verification now puts the previous image back.** This is the one
  repair emOS cannot make for itself: its rollback restores `boot-good.img`
  after three unconfirmed boots, from the init INSIDE the image that was just
  overwritten — so a partition holding half of something never reaches the
  code that would undo it. At that moment the device is still up, still
  reachable and still holding the good image, and that window closes at the
  next power cut. `read_back_verdict` is three-way for the same reason the
  chunk digest is: `different` means the write is the suspect, `unreadable`
  means nothing measured the partition — and while that is not evidence of a
  bad write, it is not permission to leave an unverified boot partition
  either, so the known-bootable image goes back and the message says which of
  the two failed.

### Why an endpoint is not working, asked in one round trip (`em_devicediag.py`)

**Four causes, one symptom, and nothing here could tell them apart.** On
2026-09-20 a device took emOS 0.6.0-fx.1 — a release whose entire content is a
DNS proxy for bionic — and librespot went on exiting once a minute with
`could not initialize spirc: Service unavailable { client error (Connect) }`,
which is the failure that release ends. Either the image is not the one we
think it is, or the proxy is running and something else is wrong; the two want
opposite next steps, and the only person who could open a shell was asleep.

The panel now asks the device, on the round trip the emOS version already
costs. Every probe is chosen to SEPARATE two explanations rather than to
confirm one:

- **`/dev/socket/dnsproxyd` present, and a name resolved through BIONIC.**
  Those two answers together are the discriminator: no socket means emOS is
  not answering the resolver at all (an init below 0.6.0-fx.1, or one that
  could not bind), while a socket plus a failed lookup is a proxy that is
  running and not working.
- **The probe is `/system/bin/ping`, and that is the one place in this tree
  where Amazon's binary is deliberately preferred to busybox.** busybox here
  is static and carries its own resolver reading `/etc/resolv.conf` — a file
  emOS writes and no endpoint's libc has ever opened — so `busybox nslookup`
  answers for a resolver nothing uses. The repo already knew this: it is
  written down in `device/CLAUDE.md` under librespot, where it cost a wrong
  conclusion once.
- **Resolution is proven by the ADDRESS, not by a reply.** `PING host (1.2.3.4)`
  has resolved even if every packet is lost, and a router that drops ICMP
  would otherwise read as the fault being hunted.
- **`/run/net.log`, the init's own account, rides along.** `dnsproxyd: could
  not bind` is written there and nowhere else, and nothing in this controller
  had ever read that file — from outside, a socket that was never created is
  indistinguishable from an init too old to create one.
- **Listening ports and the installed receivers**, so "names resolve and
  nothing is listening" is a different sentence from "nothing resolves".

**The device's answer is folded together with what the CONTROLLER asked for**
(`with_intent`), and every endpoint verdict is gated on that endpoint being
switched on. A device serving classic AirPlay because nobody asked for AirPlay
2 is not a fault, and a diagnosis that accuses it is one people learn to
ignore — the same reasoning as `endpointHealthLine` staying silent for
firmware that cannot report.

Two limits worth stating: it hangs off the emOS endpoint, so a FireOS device
does not get it (that endpoint returns before any shell runs — `base_refusal`),
and it measures the DEVICE, not the service. A resolver that works and a
Spotify account that is refused look the same from here; the difference is in
librespot's own stderr, which `internal/logrelay` already carries.

## A blipped device is link-down, not absent

A control-plane drop leaves the device **in `_devices`** with
`link_down_since` set, for the length of `CONTROL_RECONNECT_GRACE_S`
(#315/#354). Popping it at close was the older behaviour, and it made two
different claims read identically for those five seconds — *this device
cannot be reached right now* and *there is no such device* — in the one
window where the difference is the whole point, because #315 deliberately
keeps the satellite registered with HA, the BLE proxy listening and the
media session alive throughout. The device is emphatically there; it is
merely unreachable.

**The hazard the fix introduces is the mirror image, and it is the one to
watch.** Nearly every lookup in this tree means "the device I am about to
send something to", and handing those a device with a closed socket turns a
four-second blip into a request that reports success and does nothing. So
the registry is never read directly:

- `em_controller.get_device()` refuses a link-down device;
  `get_device_any()` is the escape hatch for the callers that are
  *reporting* the state rather than acting on it, and for the teardown that
  ends the grace.
- `em_api._live()` / `_live_items()` are the same rule for the API's own
  handlers, all of which are about to push config, firmware or a shell
  command. `tests/test_link_down.py` pins that **no other direct read
  exists** — a new handler reaching for `_devices.get` compiles, passes every
  other test, and reintroduces the bug.
- Counts mean *reachable*, not *present*: `/api/system/status` "connected"
  and the wake arbiter's solo-fleet shortcut both changed meaning the day
  link-down devices began being held, and neither would have failed a test.

**The pop moves to the end of the grace**, guarded on identity so a
replacement that registered during the sleep is not popped out from under
itself, and it happens *before* the service releases so no lookup can be
handed a device whose services are mid-teardown.

`_standalone_play` refuses while the link is down and returns **False**. It
used to return True: the frames were dropped by `send_data`'s own budget and
the closure reported success anyway, which told Home Assistant — blocking on
that reply and holding the entity in RESPONDING — that an announcement had
played to a device nobody could reach. The reply is the one thing an
announcement reports.

`/api/devices` carries `linkDown` so the state is expressible at all. Every
other field still reads offline, which is honest while the socket is shut,
but "offline" alone cannot separate a device that went away from one whose
link blipped four seconds ago and is already coming back.

## Dashboard device state

**Setting `speaking` and pushing it are one operation** (`_set_speaking`).
`False` comes from the device's `playback_stats`; `True` is an estimate.
Speaking clears `thinking`; the push catches `BaseException`. **Every
end-of-speech route calls `_enter_thinking`** (idempotent, one
`_on_thinking` call site, not on no-speech —
`tests/test_thinking_transition.py`).

## Device labels (`em_labels.py`)

`check_label`: ≤32 code points trimmed; no Cc, Cs, or letterless labels; Cf
allowed. **Duplicates refused** by `label_key` (NFKC + casefold + collapsed
whitespace). Stored labels never rewritten.

## Dashboard styling and theming

- **Every chrome colour is a token**, same set in both themes
  (`tests/test_design_tokens.py`; an undefined `var()` renders as nothing).
  Literal on purpose: the Echo drawings, LED swatches, xterm theme,
  `deviceState().dot`. Size, font, radius and spacing are tokens too
  (`tests/test_design_scale.py`); prove "no change" by computed-style diff.
- Clickable = keyboard-reachable (`<button>` or `asButton(...)`); a backdrop
  that closes a dialog stays a plain `div`, with Escape as its keyboard path.
  Inputs are `em-inset em-input`, labelled by `<label>`/`aria-label`.
- **Never concatenate hex alpha onto a colour**; use `color-mix`.
- Theme set by an inline `<head>` script (`localStorage` `em-theme`). Dark is
  the same warm hue, not an inversion. Shared chrome lives in `.em-*` classes.
- **WCAG 2.2 AA, proven by `tests/test_contrast.py`**; move a failing colour
  to the smallest passing value. Dark surfaces redefine the text tokens
  (`em-on-dark`); state names use `deviceState().lcd`; never dim text with
  `opacity`.
- **The dark-surface rule redefines `--text`, so anything in one that is
  NOT dark must bring its own ink.** `.em-lcd, .em-inset, .em-console,
  .em-ctrl-update, .em-on-dark` hand out the dark theme's text tokens
  whatever the page theme is, and a child that paints its own light
  background then reads near-white on near-white — `--pill-text` exists
  because a plain `.em-pill` in an inset did exactly that, invisible in the
  light theme and shipped. The same trap caught ordinary text: **`.em-inset`
  is a dark FIELD, not a list row.** A row with a name in it is `.em-panel`.
- **An inset's face is `--field-bg`, the SAME value in both themes** — the
  console's, because what sits in an inset is already LCD text (the
  device-state tile writes its name in `state.lcd`, the deploy log's empty
  line is `--lcd-dim`). It was `var(--surface)`, which follows the theme,
  and the intent was written down three times against it: the rule above
  names `.em-inset` among the surfaces that are dark in BOTH themes,
  `.em-input` sets `color-scheme: dark` with no theme condition, and
  `--field-line` is a mid grey in both. So every text input on the
  dashboard rendered at **1.13:1** in the light theme — a typed value read
  as an empty box — while the dark theme was correct and every contrast
  test was green (#452). **Where a file states an intent and one line
  contradicts it, the line is the bug; do not reopen the decision.**
  `--field-bg` is now among the surfaces `test_text_tokens_meet_4_5_on_
  dark_surfaces` measures against, which is the hole: it checked the
  dark-rule tokens against the LCD faces and not against the face the
  inset actually paints.
- **A token table passing is not the page passing.** Both faults above were
  measured from the rendered page in headless Chromium, with the whole suite
  green: the contrast tests model the theme blocks and could not see an
  override applied by an ancestor. Read computed styles off the real
  dashboard before calling a surface done.
- Audit with axe-core in Chromium against the published image (flatten
  gradients, disable transitions, scope to `.em-modal`).
- Slider for values tuned by ear; NumberField where the number is known,
  stripping non-digits as typed, never rounding.

### Nothing the browser can switch off may gate an action

**`window.confirm` is suppressible, and a suppressed one returns FALSE** —
which the caller cannot tell from a Cancel. The browser offers "prevent this
page from creating additional dialogs" after the page's previous dialog, so
one `alert()` disables every later confirmation. The emOS update button died
exactly that way: enabled, accent-coloured, and on a click no dialog, no log
line and no request — the controller's log for that window holds no
`emos_update` POST at all (#456).

- **Ask in the page** (`askConfirm` → `DialogHost`), never natively. The one
  documented exception is `_ask`'s fallback for a caller with no host
  mounted, where a native dialog beats a promise nobody resolves.
- **And never `alert()` either** (`showNotice`), or the next error re-arms
  the suppression for whatever native dialog a later change adds back.
  Fixing only the confirms leaves the trap loaded.
- `tests/dashboard_dialogs.test.mjs` holds both, and that every `askConfirm`
  is awaited — an un-awaited one returns a Promise, which is truthy, so
  `if (!askConfirm(...))` runs the irreversible action unconditionally.

**A failure the page cannot describe is the same fault one layer down.**
`await r.json()` throws on a body that is not JSON — an ingress 502, a
gateway timeout — and a SyntaxError carries no `error` field, so every
handler fell through to its own fallback string. That is how a bare "Release
check failed" reached somebody while the controller's own answer named the
cause. One reader (`_apiBody`) for every API response, and a status is
always available, so the reason is never a guess.

### A stamp written only on success cannot bound a retry rate

`last_update_check` is written when a GitHub poll SUCCEEDS, and
`cached_firmware` read it to decide whether to refresh. So a run of refusals
froze the stamp, the cache was permanently overdue, and every
`/api/system/status` — which an open dashboard polls — spent a request the
moment `em_ghthrottle`'s gate opened. **Being rate-limited is what produced
the requests that kept it rate-limited**, measured end to end in the add-on
log as a poll every two minutes for hours (#455).

`em_releases._due` now needs both: the stored stamp older than the interval,
AND no ATTEMPT inside it (`_last_attempt_mono`, stamped BEFORE the request,
because one that raises is still an attempt). The general form is worth more
than the fix: **a success-only stamp measures outcomes, and a retry budget
is about attempts.** Look for it wherever a "last X" drives a "should I X
again".

Related: a 403 is not a failure to REACH GitHub. `em_releases.throttle_hold`
exposes the gate so the answer can say which it is and when the next check
can run — the old wording sent people to look at their router.
