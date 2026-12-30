# CLAUDE.md — `device/`

The Go binary that runs on the Echo Dot. Project-wide direction, the
device/controller compatibility rules, the wire protocol and the release
scheme are in the repo-root `CLAUDE.md`; the controller half is in
`controller/CLAUDE.md`.

The why behind these rules — incidents, measurements, worked examples — is in
`docs/history/device.md` under the same headings. Read the matching section
there before changing that area.

## Building the device binary

FireOS 5 (API 22) needs the custom compiler image; plain Go cross-compilation won't work.

```bash
git submodule update --init                       # GoTinyAlsa: the wilbowes fork, NOT upstream Binozo
cd device && docker build -t echomuse-compiler compiler/
./compile.sh                                      # → build/server
go test ./...                                     # host, pure-Go logic only
```

- **GoTinyAlsa stays on the fork** for `GetAudioStreamChunked` (fork #4,
  #1139), which upstream does not have. Any other base must block signals
  around `pcm_write` in WriteFrames (#711; upstream since 2026-10-03), else a
  signal-interrupted write silently drops the rest of the buffer (clicks). **Merge fork PRs
  with a merge commit, never squash**: the pinned commit must stay reachable
  from the fork's master.
- **The compiler base (`compiler/Dockerfile`, NDK 21.4.7075529) is pinned by
  DIGEST and must stay so**; its Go is swapped for 1.27.5 by checksum (the
  base's own is 1.24.0): `release.yml` rebuilds it on every tag,
  and a drifted compiler shows first as a binary the hardware refuses to run,
  unrecoverable from the dashboard. **Moving the pin needs a real device in the
  loop** — CI never exercises this image.
- `compile.sh` embeds the version via `-ldflags "-X .../client.Version=..."`;
  dirty trees get `YYYYMMDD-HHMM-dev`. Controller tests: root `CLAUDE.md`.
- **Release**: a `v*` tag runs `release.yml`. **Tag with `git tag -a
  --cleanup=verbatim`** — the annotation is the release body the dashboard shows
  beside an update, and the default cleanup deletes every `#` line. Write it for
  someone deciding whether to push firmware to a device they depend on.

## Device audio pipeline

Music rides `0x04`/`0x05` into its own buffer and is mixed against voice at the
ALSA write (ducking: `controller/CLAUDE.md` → "Ducking"). Each mic buffer:

```
raw frame (the board's MicArray: biscuit 9ch S24_3LE, Dot 3 4ch S32_LE) → beamformer (a mic selector) + fixed mic gain (micGainDb, applied to 24-bit samples) → mono S16_LE → [AEC] → [AGC] → [VAD gate] → /data WebSocket
```

- **Batches are 160ms (2560 samples)**, read a 512-frame period at a time
  (`GetAudioStreamChunked`) and only once the ring holds `AvailMin` (two
  periods): the reader stays a period BEHIND the hardware pointer (#1238).
  Reading at the pointer returned audio the DMA had not yet written, with no
  error. Anything assuming 512-sample buffers must handle multiples (see
  `aec.Process`).
- **The always-on wake stream (`mic_start` without `lock_mic`) is ungated and
  AGC-free**, sent continuously in 80ms frames. VAD gate and AGC apply only to
  `lock_mic` turns, with a fresh `ResetAGC()` per stream.
- **Beamformer** (`internal/beamformer/`): picks the perimeter mic with the
  highest onset energy ratio at turn start and locks. `extractChannel` applies
  `micGainDb` (+24dB) BEFORE truncation to S16 (speech is ~−70dBFS);
  `vadThreshold` stays in pre-gain units. **It is a selector — do not propose
  delay-and-sum** (72mm aperture; derivation in SETUP.md). Superdirective is
  reopened (Wil, 2026-10-14), judged on wake word and commands at normal voice
  in household noise; only noisy-room captures can rank beams, and until they
  do the selector stays.
  The ring's pointer is separate (`pointer.go`): arrival times over the 3.5s
  before the lock, less the room before the wake. Boards with a measured
  `RadiusMm` only (biscuit); no pointer over playback or on a button turn.
- **AEC** (`internal/aec/`, vendored SpeexDSP-1.2.1), whole mic path incl. the
  wake stream; **on by default** (`aecEnabled`, since #144, 2026-08-13: barge-in needs it).
  - **Its FFT is pffft** (`src/pffft/`, byte-identical by `vendor.sh`,
    sha256-pinned; NEON via `#cgo arm CFLAGS: -mfpu=neon`) behind speex's
    interface in our `src/fftwrap_pffft.c`; speex's own files are unchanged.
    `TestPffftMatchesKissInSpeexsPacking` holds it to kiss in speex's packing.
  - **Hardware reference (#385)**: ch8 is an in-frame loopback of our playback
    (+33 samples, inverted, pre-DAC); no ring, `aecDelayMs` or governor.
    Promoted only when BIT-EXACT ZERO while silent AND carrying audio while
    playing (`noteEchoRef`) — never on energy alone, which would cancel against
    a real mic. One-way. `EM_AEC_HW_REF=off|on` overrides (env var: a board
    property).
  - **One filter per microphone (#814)**: `aec.ProcessMicsWithRef` runs all
    seven every period, idle ones resting after 320ms of silent reference
    (`quietHold`); one saved file, `aec_echo_path.v3.bin`, all or nothing.
    **Frame 1280 (80ms) / tail 80ms**: one block per filter, speex's cheapest
    shape. v2 stays on /data for the other A/B slot; never delete it.
    Hardware reference only. `ProcessWithRef` is for `tools/aec_replay` and
    tests only.
  - **De-aliased (#975) — never "simplify" back to raw ch8**, which aliases
    content above 8kHz and passes every test that plays nothing up there.
    `dealias.go` matches ch8 into our 48kHz output and low-passes that; no match
    → raw ch8. Search runs on a copy outside the speaker lock, backs off after
    three misses, allocates nothing once locked. Armed, mics extract 6dB under
    `micGainDb` and get it back after (`aecHeadroom`).
  - **No volume scalar on the reference** (volume is in software before both
    taps; a scalar applies it twice). **Unity gain on reference extraction**,
    pinned by test (gain clips it and teaches a distorted path). Never raise the
    DAC above unity (127): the loopback stops matching a clipping DAC.
  - **Software tap** (no loopback): `aecDelayMs` **keep 0** (higher is
    non-causal). Capture stalls lose whole batches; the occupancy governor trims
    the backlog **without resetting the filter**.
  - **Loopback on its own PCM (donut, #1140)**: `internal/echoref` measures the
    echo delay from the audio (decimated cross-correlation ~1/s while playing),
    returns the reference `Lead` 4ms AHEAD of the echo, moves only on two
    agreeing searches, drops the lock after 3 misses. Fed from the capture
    loop every batch, so it is locked before a turn (the canceller runs only
    during a stream). **Used only while locked, both ways; never latched** —
    a hardware path with no reference passes audio uncancelled. `aecRefSource:
    sw` forces the software tap. **Test the lead against first principles,
    never the code's own derivation** (an inverted lead passed its own test).
  - **That loopback is read a period at a time** (`GetAudioStreamChunked`,
    #1139), 768-frame periods, `AvailMin` two periods behind the pointer
    (#1238): a whole-ring or at-the-pointer read gets stale audio from
    MediaTek's memif with no error. With both PCMs read this way, mics and
    loopback share one clock (0 ppm) and the aligner should not move.
  - `[aec] far:` logs only while `aecEnabled`; read `mean` beside `rms`
    (`mean≈±rms` is a DC offset, not audio).
- **Reply taps** (`client/taps.go`, #1240/#1241): while a reply plays,
  `MicArray.ReplyTaps` other mics, spaced evenly from the last lock and never
  the wake stream's own, each get a wake scorer at the barge bar; a crossing is
  the stream's. Evenly, because the lock is not trustworthy (it wandered across
  three directions for one still talker, 15LE 2026-11-20). Each costs a scorer.
- **Barge-in** (controller `em_barge_watcher.barge_watcher`): device `speaker_flush` drains and
  discards until EOS. `bargeInThreshold` (0.25 by default) sits below `owwThreshold`
  by design (echo depresses speech-over-TTS scores). **A barge must abort HA's
  run before starting the interrupting turn** (`controller/CLAUDE.md`).
- **AGC** (`internal/processor/`): lock_mic only, release frozen in silence.
  Noise suppression is controller-side (`em_ns.py`, `nsAsr`).
- **VAD** (lock_mic only) on pre-NS/AGC audio: opens after `VAD_SPEECH_MS`,
  closes after `VAD_SILENCE_MS`, then an end-of-speech sentinel.

### The speaker's voicing (stock sound, #229, 2026-10)

- **Firmware announcing `stock_sound` always voices its speaker; no key turns
  it off.** The voicing is board data (`board.Speaker.Voicing`,
  `pkg/board/voicing.go`) measured on that board's driver; a board without one
  plays the plain chain and does not announce `stock_sound`.
- Order, on device with no plug: volume → user EQ → correction → bass guard +
  three upper compressor bands → limiter (`speaker.refreshStock`). **The law is
  on only with a voicing** (`stockLawOn`; a nil voicing panics). With a plug in
  or a controller processing the audio, the plain chain and law stay.
- Law `StockVolumeDb` (0.5dB/level + `CeilingDb`, applied in float before the
  chain); the button tone follows it (`CueVolumeGain`, capped at unity).
  Correction keeps its 80Hz high-pass and 65Hz notch; `VoiceFilter` is replies
  only. Upper bands need a smoothed attack and a hold (instant = grit).
- **The bass guard is held on** whatever `bassGuardEnabled` says, and the
  dashboard hides it for `stock_sound`. EQ presets are relative to the voicing;
  changing a preset's values strands its users at "Custom".
- Python (`em_eq`, `em_mbc`, `em_volume`) is the reference; Go is bit-exact to
  `outchain/testdata` — regenerate with `gen_vectors.py` after changing either.
  Stock's files and captures stay off the repo (Amazon's).

## Building the listening layer: how we work (Wil, 2026-11-20)

The capture fix (#1238) showed that a week of compensating stages was built
on a fault two layers down. These rules carry that lesson up through cancel,
beam, scoring and session. They bind new work in `internal/aec`, `echoref`,
`beamformer`, `client` (data/taps), `wakeword` and `bindings/mic|speaker`.

- **Measure at the source before building a compensator.** A timing,
  drift or level symptom gets a reading at the layer that produces it
  (hardware timestamps via `pcm_get_htimestamp`, the `[mic] clock` ledger,
  raw capture) before any aligner, follower, governor or threshold is added
  or tuned above it. A compensator needs a named cause it compensates for,
  written beside it.
- **One truth per signal.** One clock, one reference, one direction estimate;
  a second estimate of the same thing is a bug report, not a feature.
- **Every stage has an observable at its boundary** (skew, `att` dB, barge
  window peak, scorer max, drops), cheap enough to stay on in release, and a
  replay path (`tools/aec_replay`, raw tap) that runs the real code on a
  recorded capture.
- **A port or rewrite proves parity with the real implementation** on real
  captures (native melspec vs ORT bit-identical; echonull vs numpy), not with
  its own derivation.
- **Judge listening by attempts on a fixed protocol**, never by catches or by
  announcements cut. A result learnt and tested on one unit, room and talker
  is labelled as such until it holds on a second.
- **Do not depend on a stage that has not proven itself; design so it can be
  wrong.** Today that is the beam lock: taps spread evenly instead of
  trusting it, and nothing that gates privacy or a turn reads it.
- **CPU is a budget per board, stated before the feature.** Any new scorer,
  filter or stage is measured on the weakest board it targets (server % of a
  core idle and during a reply, the fixed-announcement A/B), and the number
  goes in the PR. Something running per channel or per scorer must share what
  can be shared (ORT sessions now; features next).
- **Stages, not branches.** The target shape is capture → cancel →
  per-channel features → scorers → session, each its own type with its own
  test seam. New work plugs in at a stage; it does not add another path
  behind `pipeMu` in `client/data.go` or another hook in `cmd/server.go`,
  both past the 1,500 lines the controller's size ratchet allows (no ratchet
  covers Go yet).
- **Bench code stays out of production paths**: `*_bench.go` behind a build
  tag and a nil-by-default hook var (`ScorerTap`). A bench tree is one
  experiment off current main; findings go to `docs/history` the day they
  land, and a tree with no ledger row is deleted, not carried.

## Key Go packages

| Package | Role |
|---------|------|
| `cmd/server.go`; `internal/client/` | Entry point; `/control` and `/data` clients |
| `internal/server/`; `internal/config/` | Mute/volume/LED state; runtime config (env defaults, controller push wins) |
| `internal/bindings/` | Hardware drivers; each opens what `pkg/board` resolved, never a number |
| `pkg/board/` | Board identity (idme `device_type_id`), parts BY NAME, `Resolve`, emOS thermal tuning. `guard_test.go` fails on hardware numbers anywhere else |
| `internal/wakeword/` | Pure-Go openWakeWord feature pipeline behind `Inferer`; golden fixture `testdata/` (`gen_fixture.py`) |
| `internal/wakeword/ort/` | ONNX Runtime, **dlopen'd, never linked**, so a device without it boots. `DefaultOptions` (1 thread, XNNPACK, no spinning) is measured — more threads raise CPU |
| `internal/wakeword/melnative/` | The melspectrogram on pffft (NEON), replacing ORT's for that one model: 29× cheaper on C95. Held to the golden fixture on the host and, at every load, to the installed model (`Checked`); disagreement keeps ORT and says why in the scorer's info. Shares `aec/src/pffft` under renamed symbols (`pffft_rename.h`): without it the link fails on duplicates |
| `internal/wakeword/shadow/` | On-device scoring; `Push` never blocks |
| `internal/wakeword/fixture/` | One tolerance policy for the host test and `tools/oww_probe`; tolerances relative to the tensor's scale |
| `internal/listen/` | Private-listening gate and `Resolve`; pure, clock-injected |
| `internal/bindings/als/` | Ambient light by name, TSL2540 (i2c `als_lux`) or TSL2584 (IIO `illuminance0_input`) per batch, tried in order (`board.LightSensors`), never a loose `tsl` match. **Never read `calibrated_lux`** (kernel corruption; test-guarded); `illuminance0_input` only with an idme `alscal` `ams_0_0` baseline, else `unsafe`. Never `unbind` it (hangs). **Poll 5s, not 1s** (dark reads flood ram_console, the only crash log). `Lux()` is nil, never 0. `Report()` → `ambient_light_status`, whole bus enumerated before matching |
| `internal/bindings/jack/` | `/sys/class/switch/h2w`, polled; `Watch` dispatches its STARTING state too (a boot has no edge) |
| `internal/outchain/` | EQ → bass guard → limiter on the mix at the ALSA write, bit-exact to `testdata/gen_vectors.py`. Inactive until the ack carries `output_chain` (never runs twice). No `%` per sample: 32-bit ARM Go has no divide |
| `internal/opus/` | libopus 1.5.2, vendored byte-identical by `vendor.sh` (sha256-pinned); one wrapper `.c` per source, NEON files `_arm.c`. Fixed point. The encoder (`encoder.go`) is for turn audio, `internal/client/turnopus.go`; `turnscore.go` scores each frame before it, with `em_speechgate`'s two ways and constants |
| `internal/sendspin/` | Sendspin player (#89): pull scheduler (`SetMusicSource`), consulted only while `0x04` is empty. **Sends only the spec's forms: MA 2.10.7+ (aiosendspin 10.x on); 9.1.1 unsupported since 2026-12-13** (§6.4 of `docs/audio-states.md`); `tools/sendspin_interop/run.sh` runs 14.0.0 and 10.2.1 by default as STRICT servers and fails on any "non-compliant client" — re-run it before trusting an MA upgrade. **The audio chunk header is always the spec's 13 bytes; never guess its length from the payload** (#1377: the old Opus guess read `send_ahead`'s top byte and broke every chunk sent ≥16.78s ahead; `scenario_opus_far_ahead` covers it). Asks for stereo Opus, then mono FLAC, and decodes to mono; the Opus decoder is reset on `stream/clear` and closed with its stream. `internal/firewall` opens 8928 before `Start` and closes it on every stop (emOS drops inbound). `OutputClock` gates readings over 3ms off prediction |
| `internal/wifi/` | WiFi change with rollback; reload is `svc wifi disable/enable` ONLY. **SSIDs are 0–32 BYTES** (`ssid.go`): `ssid_hex`, byte compare, quoted or hex. Never in a shell command |
| `internal/wifisetup/` | New WiFi from a phone for an Echo that lost its own (Improv over BLE; frames in `internal/improv/`, GATT server in `bluetooth/attserver.go`). Offered for 10 min when the action button is held 7 s and no controller answers (the pairing hold; on a network it asks to pair too). **The controller, not the network, is the test**: an Echo sent to the wrong network must be able to leave it, only on an Echo that once had one, **never unasked**; a second, short press then lets the phone in. `wifi.Join` keeps what it joined without a controller, unlike `wifi.Change`. Takes the Bluetooth chip from the proxy (`bleOwner`). Check with `tools/ble_probe/improv_bumble.py` |
| `internal/bluetooth/` | HCI passive scan over `/dev/stpbt` (Bluedroid `pm disable`d first, Android only); `emit.go` filters; the factory address is loaded every session (below) |
| `internal/echoref/` | Aligns a loopback that is its own PCM with the mics (donut); `tools/echoref_replay` replays raw captures through it |
| `pkg/led/`, `pkg/mic/`, `pkg/speaker/`, `pkg/buttons/` | Hardware interfaces |

## Boards: hardware is found by name (#541, 2026-10-04)

**`docs/boards.md` → "Board facts" is the canonical spec** (LED and microphone
angles, spacing, streams). Read it before asking Wil or calling a hardware fact
unchecked; a new fact goes there and in `hardware.go` in the same change. The
rest of it is the porter's guide; these must stay true. Parts are named
in `pkg/board/hardware.go`, found once by `board.Resolve`, opened via
`board.CurrentLayout()`. Registered: biscuit, radar (Echo gen 2 — never "Dot
3"), donut (Echo Dot 3rd gen).

- **Only biscuit has a numeric FALLBACK; a new board never gets one.** It is
  logged and sent once per start as a `[board]` warning (`Layout.Problems`).
- **An unidentified device gets biscuit's layout incl. gpio444**, so ADD a
  board before running firmware on it (on the Dot 3 that pin is an audio clock).
- **Ambiguous is refused, never first-match. Inputs match by NAME, never by key
  capability. The Bluetooth node is stated, never probed.**
- **Board differences are data in `Hardware`, never a branch in a driver**
  (`TestNothingBranchesOnBoardIdentity`). Fixture:
  `pkg/board/testdata/biscuit-fireos5/`.
- **`server board`** prints the layout and changes nothing — run it from a temp
  path beside the live server before installing a build that changes this.
- **Radar** = biscuit + its own speaker data: `AmpMute` (`MFP Gpio Mute`,
  asserted by the driver at every open/close); `Filter`, read at start-up from
  the unit's own `audio_device.xml`, never compiled in (zeros = silence;
  values are Amazon's); `Setup` (`DRC Control` Disabled); `BassGuard`
  70Hz/−25dB.
- **Start-up is amp, DAC, then mute released once RUNNING** (~1.25s ramp);
  `Ignore Ramp Up` clicks.
- **Capture is a `MicArray`**: channels, format, edge mics in steering order
  with angle, centre or −1, loopback or −1. Mics are channels 0..NumMics−1
  (test-held); `beamformer.New(array)`, `aec.New(nMics)`; no centre → wake on
  the first edge mic.
- **Donut** (4ch S32_LE, no centre mic): **`Loopback` (`DL1_AWB_Record`) must be
  open AND delivering before the mics open**, or the TAS2770 loses its clock
  until reboot; the binding waits for audio, retries 4s, and a stated loopback
  the kernel lacks means NO mics. `MicMutes` = ADC_A, ADC_B. `RingLED0` 225
  biscuit / 195 donut (`ringLEDFor`). idme `miccal` not applied. The loopback
  is the AEC reference once `echoref` locks. Bluetooth is `btmtksdio.ko`,
  loaded by emOS init after the WiFi modules; its `read()` returns 0 when
  empty, so `HCIPollRead` (board data) reads through `poll(2)`.
- Still biscuit's inside drivers: amp switch, DAC unity, jack tables, `stop
  <service>` names.

## Private listening (the default since 2026-09-21)

Spec: `docs/listening.md`. Under `owwOnDevice=on`, with a controller announcing
`listen_session` and a scorer loaded, the device is `local`: **nothing is
sent** until a crossing opens a `listen.Gate` session, which sends `0x07` frames
from where the wake word ended (`internal/wakeend`; `listen.WakeLead`, 260ms
before the crossing, without templates) until `listen_close` or a device limit. `listen.Resolve` decides the state; `syncListenState` reports
`listen_state` on every config push and connect.

- **The limits are the device's**: no `listen_ack` in 3s, 30s max, mute,
  `StopMic`, data-link drop. No controller failure may leave an Echo streaming.
- **Missing scorer is `degraded`, never `stream`.** The button still works.
- **One timestamp per frame**, given to both `PushBytesAt` and `Gate.Push`;
  crossings carry CAPTURE time.
- **The lead is counted in FRAMES back from the crossing frame**, not time;
  the pre-lead part of the first frame is silenced on a copy (shared buffer).
- **Wake end (#1173)**: `wakeend.Finder.Lead` runs on the scorer goroutine
  over `Gate.Recent` (a copy), outside the gate's lock, then `OpenLead`.
  Templates are an ONNX `metadata_props` entry (`echomuse.wakeend.v1`, base64
  `.wakeend`) in the classifier: the forge stamps its models, the controller
  stamps stock ones (`em_wakeend`). Reloaded when the classifier file changes
  (`shadow.Built`). Judge changes by Whisper's clean-start window, never by
  distance to a marked end; `testdata/wakeend_ref.py` is the reference.
- A crossing inside an open session is words — `Gate.Open` refuses.
- **`mic_stop` ends only a lock_mic turn**, never local listening or a session
  (sessions end by id via `listen_close`). `mic_start` with lock_mic REPLACES
  the wake stream.
- **The barge bar applies to music too** (`speakerPlaying`), needs two
  consecutive frames, and is **dated from the FIRST**.
- **The Echo cuts its own reply at a barge crossing** (`listen.CutReplyOnBarge`)
  only while `replyStillHeard`. Do not drop reply audio from the session.
- Without `listen_session` the state is `stream` in every mode.

## On-device wake word (shadow mode)

- `owwOnDevice` = `off`/`shadow`/`on`; **an unknown value is `off` at BOTH
  ends**, never guessed.
- **`on` needs `oww_trigger`, separate from `oww_shadow`**; without it
  `em_shadow.effective_mode` degrades `on` to `shadow`, never to `on`.

### `on` — the device decides, the controller keeps watching

- Device sends `oww_wake` (score, threshold cleared, age — never a timestamp)
  → `Device.pending_wake`, acted on at the next mic frame where turn setup
  lives. `em_shadow.decide_wake_source` is the pure decision.
- **The controller keeps scoring without triggering** and records agreement
  (`turns.ctrl_wake_score`/`ctrl_wake_delta_ms`). Barge-in stays controller-side.
- **`last_wake_mono` is the CROSSING instant, never arrival.**
- **Mute is checked on the device** (`onWakeCrossing`); the crossing is still
  reported. A pending wake expires after `MAX_PENDING_WAKE_S` (4s).
- Label `wakeword-dev(score)` keeps the `wakeword` prefix readers match.
- **Arbitration compares capture times**: `capturedMono` and ping `mono` mapped
  via `em_listen.DeviceClock`, never arrival − age − RTT/2; controller-scored
  wakes via `CaptureClock`. A claim within the winner's window cedes; the
  winner holds window + 3s; a grant is never revoked.

**Shadow mode scores and reports, never acts**, on the byte-identical 80ms
frames sent to the wire.

- **Inference never on the mic goroutine**; `Push` hands off and the scorer
  **drops and counts** frames when behind.
- **Nothing per frame**: crossings immediately, the rest on the ~30s stats tick
  with `maxInferMs`/`maxGapMs` — **maxima, not averages**, `atomic.Int64`, gap
  measured in `enqueue`, and the first frame records NO gap.
- **No WALL-CLOCK timestamps from the device**: ages, or the MONOTONIC clock.
- **Thresholds must match**: `SetBargeThreshold` applies the lower bar while
  `PcmSpeaker.VoiceAudible(wakeword.ScoreSpan)` (not `IsStreaming`); over
  music alone it never raises it. **During a reply (`SetReplyAudible`) with
  `owwThreshold` at or under `bargeInThreshold`, a crossing is two consecutive
  frames at `bargeInThreshold` with no one-frame rule** (`shadow.barsLocked`,
  `em_barge.decide` the same; #1281): fewer false wakes beats an easier barge.
  `turns.wake_threshold` is the EFFECTIVE threshold; the rollup has agreed /
  missed / **not_comparable**.
- Correlation (`em_shadow.ShadowTracker`) at turn-persist time: nearest crossing
  within `MATCH_WINDOW_S` (2.0s) wins and is **consumed**. `turns.dev_shadow`
  = was it scoring; `wake_counters.dev_*` = crossings with no turn.
- Assets at `shadow.DefaultDir` (`/data/local/share/echomuse/oww`,
  `EM_OWW_DIR`), **never in the firmware** (would double the OTA). Absence is
  ordinary, logged once. `device/tools/oww_probe` checks parity and CPU.
  **Enable on one device at a time** (~23% of a core with
  `embedding_stream.onnx`, which falls back to the stock embedding).
- **Re-read the scorer PER FRAME, never cache it for a stream**, and `Close()`
  signals `quit`, never closes `ch` — either alone leaves a device deaf or
  panicking.
- **Bouncing the HA connection (`update_oww_model`) flaps EVERY entity** and
  fires state-triggered automations on the event entity (user fix `not_from:
  [unavailable, unknown]`). Think before adding a bounce.
- **Install-before-switch, never a fallback**: `em_oww_sync.hold_back_model`
  holds `owwModel` back until the classifier is on the device;
  `_install_then_switch` pushes the real config after. Never stand a device
  down to controller scoring meanwhile (silent override; streaming on private
  firmware). Only locally-scoring devices are held; old AND new mode are
  consulted; the install runs in the background; tests pin ordering,
  capability gate and failed-install-returns.
- **A missing model never changes the mode**, offline case included:
  `effective_mode` takes no readiness, and a test pins that the reconcile never
  assigns the mode.
- **Every device carries all four stock classifiers**
  (`em_oww_assets.STOCK_MODELS`, test-pinned both ways to `dashboard.jsx`
  `WW_MODELS`; `timer`/`weather` are intents, excluded). `desired_assets`
  (`include_stock` True) serves both transports. **`CLASSIFIER_SLOTS` budgets
  leftover CUSTOM classifiers only**; stock is never evictable.
- **Reconcile-on-connect** (`em_oww_sync.reconcile` via
  `em_reconcile.on_connect`): failure to LOOK is not absence; repair, never
  switch; full set whatever the mode (`reconcile_action`); quiet when nothing
  to do; **an install is followed by the config** (`push_config`); presence by
  **md5, not filename**. `missing_selected_classifier` = deaf (warn, repair,
  re-push); `missing_assets` = incomplete (repair quietly at info).

### Asset distribution (`em_oww_assets.py`)

`em_oww_assets` plans (pure); `em_api` executes over the shell plane (the
on-connect reconcile, the only delivery for emOS since #1183) or, in the
FireOS flow while it exists, the wizard over USB/ADB.

- ARM runtime **vendored in the controller image**, pinned by AAR sha256
  (`onnxruntime-android` 1.19.2); models from openwakeword or `oww_models/`.
- **md5 is the only success**: push to `.part`, rename on match.
- **Four classifier slots, LRU by device mtime**; the selected model is pinned;
  only positively recognised classifiers are deleted.
- Free space checked against what needs sending, via `parse_free_mb`, never an
  awk field (busybox wraps).
- **`TransferResult` is truthy, not a list** — never assign it over an
  accumulator. Pinned by test.
- `DEVICE_DIR`, model names and the stem rule are test-pinned to the firmware.
- **`silero_vad.onnx`** (speech gate, `internal/client/speechgate.go`) is OUR
  typed-tensor copy (`controller/tools/silero_typed.py`, Dockerfile `silero`
  stage, sha256-pinned), never openwakeword's, which SIGBUSes ORT on armv7 and
  **presents as a hang** — look for `BUS_ADRALN` in `logcat`. Optional, never
  evictable, RMS gate without it.

## The external audio jack

- **`Init()` runs `stop media` and waits on the speaker substream before
  opening** (mediaserver holds it with a headset in; ALSA's open blocks
  forever). Opens anyway on timeout, logging the holder. **Never make `stop
  media` permanent** — mediaserver keeps the HAL, DSP and I2S clock alive; we
  win the race once per start. Hang tell: no `PcmSpeaker initialised`.
- **The speaker is card 0 device 23, the mic 24**; `pcm0p` is Android's.
- **`SetJackRouting` applies BOTH positions and stays idempotent**: amp
  switch, `HP Driver Gain Volume` (ctl 62, accdet drops it to 0), and
  `Audio_DacMux_Setting` On with a plug (in the 30s reconcile). `Right Channel
  Only` and `Ignore Ramp Up` deliberately not copied. Android's `AudioOut_2`
  also reconfigures codec state on insert.
- **Routing is PHYSICAL** (jack contacts): build no mux/destination layer.
  Level is ours.
- **Unresolved (#117, #141): a plug degrades the whole audio subsystem.** Read
  #117 and JOURNAL 2026-08-12 first; codec, SoC and mixer state are IDENTICAL
  audible vs silent — **do not look there again**. Open: whether
  `Ext_Speaker_Amp_Switch` gates the internal driver; a **positive**
  `skew` is lost audio, a negative one repeated audio (#1238); healthy is 0.
- **No stereo**: the device duplicates L=R; the downmix is the controller's.
- `tinymix` and the codec regmap (`/sys/kernel/debug/regmap/2-0018/registers`)
  exist. **Never `tinyplay` while the server runs** (wedges the device).
- **MIXER CONTROL IDS ARE NOT STABLE ACROSS KERNELS — resolve by NAME, and let
  an absent name be loud.** All writes go through `internal/bindings/mixer`
  (`mixer_get_ctl_by_name`); `guard_test.go` fails on
  `exec.Command("tinymix"`; `start_server.sh` uses names
  (`controller/tests/test_mixer_names.py`). **Call only functions both
  devices' `libtinyalsa.so` export** (check with `llvm-nm -D`) — a missing
  symbol is a crash-loop and A/B rollback. `device/tools/mixer_probe` reads
  names through the same path. The mic ADCs have no regmap: prove capture by
  signal.

## The BLE proxy, and what it costs the device running it

Passive HCI scan forwarded to the controller as a second ESPHome device (recon
and cadence: `controller/CLAUDE.md`). **Scanning costs its own Echo's WiFi.**

### The LE scan costs the WiFi link, and the scan YIELDS for it (2026-09-23)

- Settled, do not repeat: the chip ignores scan interval/window (320/30 is just
  `esp32_ble_tracker`'s default); cost is proportional to scan time; vendor
  init, power save and 2.4GHz don't help — **do not rebuild the kernel for
  power save**. `coex_wmt_ant_mode=1` is right.
- **`Scanner.Yield`**, polled every 100ms in `cmd/server.go` (never edge-set),
  stops the scan for a button turn, a listening session, a voice reply arriving
  (`PcmSpeaker.VoiceArriving`, self-ending 2s after the last period) and any
  shell session. `/dev/stpbt` stays open; the silence watchdog is disarmed
  while yielded. A controller-scoring always-on stream is not a turn.
- **Music gets bursts (`bluetooth.MusicDuty`) sized from the buffer, never the
  clock** — a learned reserve; the music wins. Sendspin declares
  `bluetooth.MusicHeadroom` while the proxy is on. Tests: never dry, no gap past
  8s. Log `[ble] no scan for 8s of music` is the one to read.
- **Adverts go on `/data` as `0x06` only when the ack announced
  `ble_adverts_data`**, else the control message, which the controller keeps
  accepting forever.
- In `DataClient.SendBleAdverts`: **an unsendable batch is DROPPED**, never sent
  on the control plane; **nothing is sent during a BOUNDED TURN — the turn, not
  `micActive`** (`advertsYieldToTurn`). The plane is chosen **per batch**.

### Each Echo's own Bluetooth address (#1136, 2026-11-07)

The chip boots with an NVRAM default every Dot 2 shares. After the reset that
opens each session, idme `bt_mac_addr` goes to the chip by MediaTek `0xFC1A`
(btmtk's set_bdaddr) and is read back; a mismatch is logged. **Sent every
session: the chip does not keep it.** A missing, malformed, all-zero, all-ones
or group-bit address is never sent. Proven on C95 and 41C8 under emOS; not run
on radar or FireOS.

### The emission gate (`emit.go`) — derived from what HA reads, not from taste

Target ~one advert per device per second. Forward on: a new payload from a
**known** address; RSSI ±3dB (≤1 per 250ms); 1s of nothing for that payload;
global 30s ceiling. **A first sighting is NOT an arrival** (addresses rotate);
an early flush **resets the ticker**. Never `filter_duplicates=1` at the chip
(it throws away the RSSI Bermuda reads).

### The HCI transport resets, unresolved as of 2026-09-01

A mic stall comes first and WiFi fails BEFORE our `/dev/stpbt` reopen, so
`em_ble_proxy`'s "reopening re-initialises the radio" warning is a hypothesis
— fix that wording. **Gate memory pressure is RULED OUT.** The gate correlates
with no known mechanism; do not call it the cause.

## CPU topology, thermals and why `cpuPct` lies

- Quad-core A53; HPS (`/proc/hps/`) parks idle cores, so one CPU in
  `/proc/cpuinfo` is a power state. **`num_base_perf_serv` (floor) is raised to
  2 every start (`applyCoreFloor`)**. **Never write `cpu1/online`** — HPS
  silently re-parks it.
- **emOS board tuning**: `server platform-init` (once per boot,
  `start_server.sh`, emOS only) applies stock's thermal/hotplug values. Board
  identified POSITIVELY by idme `device_type_id`; every zone and cooler resolved
  before ANY write, else none; every value read back; unknown board keeps kernel
  defaults. The script greps for `EM_PLATFORM_INIT_V1` first (an old binary
  would start a second server). `thermal_budget` levels: written 0-based, read
  1-based.
- **`cpuPct` is a share of ONLINE capacity** — read it with `coresOnline`.
  `thermalCoreLimit` below `coresTotal` is the earliest throttling signal;
  `maxTempC` is the hottest of all zones.

## The device's log has to be readable from somewhere else

**Until 2026-09-10 the only lines that ever left this box were the `[mem]`
heap summaries.** Everything else went to stdout, which `start_server.sh` puts
in `/tmp/server.log` — RAM-backed, on hardware with no remote access of its
own. So `[airplay] shairport-sync exited: exit status 1`, repeating every
minute for two hours, was visible to nobody but somebody willing to open a
root shell on their own device. That single gap is what made the endpoint
orphan below cost five shell sessions and two wrong diagnoses, and it is worth
more than either fix.

`internal/logrelay` wraps the process's log destination (`log.SetOutput`) so
every line still reaches stdout and a SELECTION also reaches the controller,
which writes warnings into its own logger — the add-on log, the container's
stdout and the support bundle's `controller_log_tail`. Both halves are
required: the device sending with the controller only storing puts the line in
a database nobody watches, and the controller logging with the device not
sending relays nothing.

Four rules, and the first is the one that would hurt:

- **The forward is ASYNCHRONOUS and must stay so.** `SendLog` takes `connMu`
  on the control client, and `Write` can be reached from code already holding
  it — `writeJSON` logs its own failures. A direct call deadlocks the control
  plane the first time a send fails. `Write` only enqueues, never blocks, and
  drops when the queue is full: the same rule `shadow.Scorer.Push` follows for
  the mic goroutine, for the same reason.
- **It is RATIONED, because the control plane is the liveness channel.** RTT
  is measured on it and the keepalive pong rides it; bulk traffic there is
  #404, where BLE advertisements produced 3615 idle RTT excursions in 24h
  against a neighbour's 2. Six lines a minute, and the dropped count rides the
  next line through rather than costing a message of its own.
- **Match OUTCOMES, not components.** The classifier looks for `failed`,
  `exited`, `could not`, `timeout` and so on, so a subsystem written next year
  is relayed the day it breaks without anyone remembering to add it.

  **That only works if the list speaks the language the code actually uses**,
  and it did not: `context.DeadlineExceeded` formats as `context deadline
  exceeded` and contains no `timeout`, so the most common way a Go program says
  it timed out was the one phrasing this list could not hear. Measured on a live
  device 2026-09-12 — `[sendspin] session ended: context deadline exceeded`
  repeating every two minutes for hours, reaching the controller not once. The
  same silence as the endpoint orphan this package was built for, with a
  different payload. `deadline exceeded` is in the list now; `context canceled`
  deliberately is not, because a cancellation is an ordinary shutdown and
  widening to `context` would put every clean stop on the liveness channel. The
  lifecycle exceptions are deliberate and few — `PcmSpeaker initialised` is
  relayed because its ABSENCE is the tell for a device whose PCM Android will
  not release, and an absence is only legible when the presence is normally
  there to compare against.
- **The pass-through happens first and cannot fail.** This is the process's
  log destination; a relay able to swallow a line would be worse than no relay.

`[mem]`, `[aec]` and `[mic] clock` are excluded by name: the first has its own
relay and is 89% of the `device_logs` table, and the others run ~1/s during
playback.

### And the relay cannot cover the fault where it is needed most

**The relay runs over the controller connection, so it says nothing about a
device that has no controller connection** — which is the one condition where
somebody is standing in front of a dead Echo with no way to ask it anything.
The device's shell is proxied BY THE CONTROLLER too, so in that fault there is
no channel at all: not the log, not a shell, not the dashboard. Every recovery
is a power cycle, and `/tmp` is RAM-backed, so the act of recovering destroys
the evidence.

That is not hypothetical. Four such restarts on 2026-09-10 ended in a power
cycle after 8 to 30 minutes each, and every one took its own explanation with
it. Told to run a command on the device first, the answer was the obvious one:
*"wie soll ich das machen. Ich gebe die Befehle über den Controller"*.

**So the firmware also writes to `/data/local/etc/revoice/supervisor.log`**
(`internal/bootlog`), the file `start_server.sh` has written its own decisions
to since 2026-08-01 and which the controller fetches after a failed update
(`em_api.SUPERVISOR_LOG`, `_collect_supervisor_log`). One file, not a second
one, so the supervisor's account and the firmware's read as one story in order
rather than two somebody has to interleave by hand — and firmware lines are
tagged `firmware:` so it is clear which wrote what.

Four things are load-bearing:

- **`up=` is SECONDS SINCE BOOT, read from `/proc/uptime`, because that is
  what the supervisor writes.** Timing from process start would be cheaper and
  would put two different zeros in the same column — an OTA restart is exactly
  when they diverge, and exactly when the file is read. The wall clock rides
  alongside as a hint and must not be trusted for ordering: an Echo boots
  reading 2010 and is corrected by the controller it cannot find.
- **Reports are ESCALATING, never periodic** (`bootlog.Escalator`: 1, 5, 15,
  30 minutes, then half-hourly). This is eMMC that cannot be replaced, and
  every fault recorded here is open-ended by nature — with a plug in the jack
  Android never gives the speaker back. A per-attempt line would spend a flash
  write every few seconds for as long as the fault lasts. The first milestone
  sits past every ordinary restart (the successful reconnect measured that day
  took 1m57s), so **a healthy device writes nothing at all** beyond its one
  startup line. Milestones already behind are spent rather than queued, or a
  caller returning from a long block pays out the backlog as a burst.
- **The trim happens BEFORE the append, and the bounds are the supervisor's
  own numbers** — pinned against `start_server.sh` by
  `tests/test_deploy.py`, along with the path. Two programs trim one file, so
  a firmware keeping more than the supervisor does merely has the extra
  deleted at the next boot: a bound that reads as deliberate and is really the
  smaller of the two.
- **Every failure is swallowed.** This is diagnostics for a fault that has
  already happened. A caller obliged to handle an error is a caller that might
  decide not to log.

What gets written, and why each is a fault nothing else can see:

| Line | The fault it is the only record of |
|------|-----------------------------------|
| `<version> starting` | The supervisor logs `start pid=… slot=server_a` — which symlink was followed, never what is IN it. This is what dates an OTA that appeared to work. |
| `no controller for …` (`internal/discovery`) | mDNS browsing and finding nothing. Carries `wlan0=<addr>` or `wlan0=no address`, which is the field separating "this device has no network" from "this device is on the network and the controller is not answering" — two faults with completely different next steps, and the ambiguity that could not be resolved after the fact. |
| `no controller session for …` (`internal/client`) | **The half a search-scoped record misses.** A device that finds the controller every round and never registers — pending approval, a token refused, a TLS listener it cannot complete against — spends no time inside `FindServer` at all. From outside it is the same Echo pulsing orange for twenty minutes. Measured against a registration counter, not against the callbacks, so "connected and later dropped" is distinct from "never got off the ground". |
| `no speaker for …` (`internal/bindings/speaker`) | The ALSA open never succeeding. `main()` is no longer gated on the speaker, so this costs only the audio now — which makes it QUIETER, not smaller: the device registers, answers its buttons and lights its ring while playing nothing. |

Each fault also writes ONE all-clear when it clears, and **only if something
was reported first** — an all-clear for a fault nobody heard about is a flash
write for nothing. `Escalator.Reset` puts the cadence back afterwards, or a
device flapping all night would be recorded once and then be as invisible as
it was before any of this existed.

## The controller's address is remembered, because a restart cannot rediscover it

`lastServer` was an in-memory field, so it existed for the life of ONE
process. A reboot repopulates it the slow way and nobody notices; an in-place
restart — every OTA, every supervisor restart — begins with nothing and has no
path to the controller except mDNS.

**That is the whole of "the Echo disappears after every update and comes back
after a power cycle."** Measured 2026-09-10 on the first boot of
v2.24.0-fx.1, in the persistent log that shipped the same day:

```
16:34:39  start pid=3101 slot=server_a
16:34:39  firmware: v2.24.0-fx.1 starting
16:35:58  firmware: no controller for 1m15s — 4 browse rounds, wlan0=192.168.178.140
16:40:18  firmware: no controller for 5m35s — 8 browse rounds, wlan0=192.168.178.140
16:45:00  boot slot=server_a        ← uptime resets: a REBOOT, connected in seconds
```

The binary started immediately, no fast exit, no rollback. The device held a
valid address the entire time. Only DISCOVERY was broken, and the same
restart-then-reboot pair appears **six times** in that one day's log — every
one of them a person deciding to pull the plug.

`discovery.SaveEndpoint`/`LoadEndpoint` persist the endpoint to
`/data/local/etc/revoice/controller.json`, beside the TLS credentials and
`state.json`, which OTA slot flips do not touch. `Run` seeds `lastServer` from
it when the field is empty, so the fast path exists in a process that has
never registered.

Four things not to undo:

- **It is a HINT and the probe is the judge.** `Run` proves the address with a
  3s TCP connect before using it and browses when that fails, so a controller
  that has moved costs three seconds and is then found the old way. This adds
  no way to be *wrong*, only a way to be fast.
- **Written only when it CHANGES.** The call site is every successful connect
  and this fleet reconnects often; unconditional would be a flash write per
  reconnect on eMMC that cannot be replaced. Same rule as
  `WriteConsolePassword`.
- **The TLS port is stored with it.** Without it, a device holding a CA
  re-browses to discover `tls_port`, which is the mDNS round trip this exists
  to avoid.
- **This does not fix mDNS**, it removes mDNS from the path a restart depends
  on. Why the browse stops being answered after an in-place restart is still
  open — `ip link set p2p0 down` at every start, and Android's multicast
  filtering, are the two candidates that have not been ruled out. The log now
  distinguishes them without anybody being present: `remembered <addr> did not
  answer` while the device holds an IP is a UNICAST failure and the fault is
  the network; `no remembered controller — mDNS only`, or a remembered address
  that answers, points at multicast. Those want opposite fixes and read
  identically until 2026-09-10.

### And ONE failed probe used to retire that fast path for the whole outage

**The cache above is only as good as how often it is consulted, and it was
consulted once.** `control.go` probed the remembered address, and on failure
called `discovery.FindServer` — which browses and does nothing else until
multicast answers, backing off to 60s, with no return. So a single 3s probe
decided the whole recovery, and **the one moment that probe is guaranteed to
fail is a CONTROLLER restart**: its listener is down for the length of a
container restart and back seconds later. The failure that cost the most was
also the most recoverable one.

Measured on the live fleet 2026-09-11, four times in one day, each beginning
within a minute of an add-on restart:

| outage | browse rounds |
|---|---|
| 4m16s | 7 |
| 33m26s | 32 |
| 38m5s | 36 |
| 36m56s | 35 |

plus one `no controller session` gap of **2h17m9s**. Throughout the last of
them the device held its address, its firmware never restarted (both endpoints
reported `uptimeS: 8340` across it, so the process and its Spotify and AirPlay
receivers were alive the whole time), the controller was listening — proved
against the live add-on, an HTTP GET to the device WebSocket port answering
`426 Upgrade Required` from `websockets/17.1` — and once reconnected the ping
to it measured **1.189/1.619/1.885 ms at 0% loss**.

**Confirmed in the field on 2026-09-12, and the number is the whole point.**
A device on v2.30.0-fx.1 took an in-place OTA restart — a fresh process, no
in-memory `lastServer`, exactly the case that used to cost half an hour — and
reconnected in **5.9 seconds** (`Disconnected` 02:06:03 UTC, `Connected …
version=v2.30.0-fx.1` 02:06:09), with both endpoints enabled 160ms after
that. Against 33m26s, 38m5s and 36m56s on the same device and the same
network a day earlier. Note it needed BOTH halves of this to work: the
endpoint cache to have an address to try, and the legacy-path fallback in
`internal/devicepaths` to find it, since the rename had moved
`controller.json` out from under it.

`FindServerWith` re-tests the remembered address before every browse round.
Three things are load-bearing:

- **Before the browse, not after.** When both would work the cheap test should
  win, and a browse round costs the full 10s mDNS timeout.
- **`probeRecheckTimeout` is 1s, against the first probe's 3s.** That one
  decides whether to skip mDNS entirely and is worth waiting on; this one only
  has to notice the controller came back, against a LAN round trip measured in
  milliseconds. Wrong costs one more browse round, not a missed reconnect.
- **The guard is on the CALL SITE as well as the behaviour.** Reverting
  `control.go` to `discovery.FindServer` leaves every other test green while
  restoring the entire fault, so `TestTheReconnectLoopRetestsTheRemembered
  Address` reads the source — comments stripped first, or it matches the
  paragraph explaining the rule rather than the code obeying it, which is this
  tree's recurring source-guard trap.

### The outage that was neither, and the instrument added for it

**PR #89 above would not have shortened the 22-hour outage of 2026-09-11**,
and saying so is the point of this section — the fix is right and its
diagnosis did not cover this case.

Measured while it was happening and immediately after the power cycle that
ended it:

| observation | source |
|---|---|
| Spotify Connect **not** seen while 7 other hosts answered | controller mDNS scan, during |
| AirPlay **not** seen while 2 other hosts answered | controller mDNS scan, during |
| `remembered 192.168.178.174:8767 did not answer` | device supervisor log |
| both endpoints visible, `target=revoice-g090l91180250an1.local.` | controller mDNS scan, after reboot |
| `wlan0=192.168.178.140` throughout | device supervisor log |

**The mDNS half of that table is NOT evidence about the network, and reading
it as such was the mistake of the night.** Corrected hours later on the same
device: **Spotify Connect and AirPlay are DISABLED by default and are started
only by the controller's config push** (`SPOTIFY_ENABLED`/`AIRPLAY_ENABLED`
default false; `applySpotifyConfig` runs at startup against those defaults
and again on every push). So a device with no controller session runs neither
endpoint and advertises nothing — their absence from a scan is a CONSEQUENCE
of the lost session and never independent evidence about the radio. The one
AirPlay answer seen mid-outage was the orphaned `shairport-sync` from before
the restart, still holding port 5000, which is exactly the case
`internal/orphan` exists for.

What survives from that table is the unicast line, and it is enough: a
remembered address that does not answer while the device holds an IP is a
real failure to reach the controller, and PR #89's re-probe cannot shorten an
outage where nothing answers.

**The general trap, and the part worth keeping: a signal that is DOWNSTREAM
of the thing you are diagnosing cannot corroborate it.** Endpoint visibility
is downstream of the controller session, so "the endpoints went quiet too"
reads as a second, independent symptom and is the same symptom seen twice.
The network-visibility check is meaningful only while the device is
CONNECTED — and `em_api._get_device_mdns_scan` deliberately answers for an
offline device, which makes it easy to ask the question at exactly the moment
the answer is worthless.

**The Echo's mDNS invisibility and its controller dropouts are therefore the
same event** — not because one causes the other through the network, but
because the endpoints are started by the session. Still useful: there is no
separate endpoint-announcement fault hiding behind every outage, and any "it
was not in the picker" observation taken while the device was disconnected is
worth nothing (#77).

`wifi.Describe` still rides the `no controller` lines, and is worth more now
rather than less — it answers "was the radio associated" directly rather than
by inference, which is the whole reason the inference above was available to
get wrong. **Nothing acts on it**: the repair for a zombie association is to
drop the WiFi of a device whose only management path is that WiFi, which is
not something to do on a guess. Instrument first.

**And the record of it was being read half at a time.** `supervisor.log` has
TWO writers — `start_server.sh`, which the controller pushes, and
`internal/bootlog`, which arrives by OTA — so they cross the rename on their
own schedules, and a current controller against firmware below v2.28.0-fx.1
puts them in `/data/local/etc/revoice` and `/data/local/etc/echomuse`
respectively. `em_devicepaths.first_readable_command` stopped at the first,
so the fetch returned the supervisor's two lines and reported success while
the firmware's account of the whole outage sat unread in the other directory.
It reads every path now. The general shape: **"try each location until one
works" is correct for a file with ONE writer and silently wrong for a file
with two**, because the second writer's absence looks identical to the file
simply not being there.

**The two failures above are now separable, and only one of them is fixed.**
The 2026-09-10 log in #51 is NOT this case: that device ran `v2.24.0-fx.1`,
which predates the endpoint cache, so it was genuinely mDNS-only. Tonight's
had a remembered address and lost it to one probe. Why a browse then goes
unanswered for 30-40 minutes is still open — and note the same device
received 34,052 mDNS packets from 37 distinct hosts in another window that
day, so multicast receive is not permanently dead, it comes and goes.

## The endpoints are children, and a restart does not take them with it

**This is what "AirPlay disappears after every update and comes back after a
power cycle" actually was**, reported for days, with two mDNS theories in
between that were both wrong. The announcement was never the problem: the
process was never up to make one.

`main()` exits and its children are reparented to init. librespot and
shairport-sync keep running, still holding the ports their protocols are
defined on — shairport listens on TCP 5000 for RTSP — so the new instance
cannot bind and exits immediately. The supervisor then retries for ever.
Measured on a device 2026-09-10, after an OTA from v2.19.0 to v2.21.0-fx.1:

```
1154 /data/local/bin/shairport-sync -a EchoDot  -o stdout    (alive, port 5000)
14:44:29 [airplay] shairport-sync exited: exit status 1       (and every minute after)
```

Three facts made it certain rather than likely, and each is worth knowing as a
technique:

- **`/tmp` is RAM-backed, so the log's own age dates the boot.** It still held
  lines from the previous hour, which proves the device had not rebooted —
  only the process had restarted. That single observation separates "OTA
  restart" from "power cycle" with no other instrumentation.
- **The surviving command line carried no `-c`**, a flag the firmware only
  began passing in the version that was supposedly running. A process older
  than its own parent is an orphan.
- **Port 5000 was listening while our supervisor was looping.** Both at once is
  only possible if the listener is not ours.

`internal/orphan` takes the ports over at **Start**, and that is the
load-bearing half. Stopping the children on the way down is also done (the
SIGTERM handler in `cmd/server.go`) and is NOT sufficient: it cannot run after
`kill -9`, after a panic, or on the supervisor's own restart path, and it does
nothing for a device already looping — which on a fielded fleet is every device
that has ever been updated. Same posture the firmware already takes with
Android's `mediaserver` and `mixer`: ask whoever holds the resource to let go,
every start, so one bad exit cannot strand the feature permanently.

Two details not to simplify:

- **Match argv[0] EXACTLY, never a substring.** `/proc/<pid>/cmdline` is
  NUL-separated and the first field is the executable as invoked. A `busybox
  grep` for the path, a shell about to run it, our own log line — all contain
  the path and none holds the port. A substring match kills the user's shell.
- **`/proc`, not `pkill`.** `pkill` is not on FireOS and busybox's applet set
  varies by SKU, so shelling out would be a check that silently cannot run.

Sendspin is deliberately not covered: it runs in-process, so there is no child
to orphan.

## Installed is not running (`internal/endpoint`)

`spotify_status`/`airplay_status` ride the register message and answer whether
the BINARY is on the device — present, a file, executable, its size. That is a
static property of the boot, correctly placed, and it answers "why is this
off" when the answer is a missing file.

**It cannot answer the question that actually gets asked.** On 2026-09-10 a
device had shairport-sync installed, executable, the right size, reporting
`ok: true` — and appeared in no AirPlay picker for two hours, because an
orphaned copy from before the last OTA still held TCP 5000 and every new
instance exited immediately. Every panel said the endpoint was fine.

`Client.Health()` on both endpoints returns `endpoint.Health`, and the three
fields each rule out a different thing:

- **`Enabled`** — the supervisor is up, i.e. somebody turned this on.
  `Running()` has always meant exactly this and is easily mistaken for the
  next one.
- **`Alive`** — a process exists right now. `Enabled && !Alive`, sampled
  repeatedly, is the fault above.
- **`Restarts`** — counted from the moment the endpoint was ENABLED, not from
  boot, so a deliberate toggle does not read as a fault. Steady is healthy;
  climbing is the signature, and it separates "briefly between sessions" from
  "failing every minute for two hours" without needing a second sample.

`LastExit` carries the reason, because `exit status 1` (a port it cannot bind)
against `signal: killed` (a preemption we asked for) is the whole difference.

Three rules:

- **It rides the STATS tick, never the register message.** Whether a process
  is alive is true at 14:44 and false at 14:45; reported once at registration
  it would be wrong for however long the device stayed connected, which here
  is days. Same rule that moved `base_os` in the other direction — ask where
  the consumer needs the answer.
- **`endpoint_health` is a capability, and a fourth one where three existed.**
  All three endpoints shipped before this, so there is firmware in the field
  that runs them and cannot say how they are doing. A capability to DO
  something is never evidence of a capability to REPORT it.
- **Only ENABLED endpoints appear.** A disabled one has no health to describe,
  and an entry saying so renders as a thing that is down rather than a thing
  nobody asked for. Both disabled sends nothing at all, which `omitempty`
  turns into an absent key — the same absence as old firmware, and correctly
  so: neither has anything to say.

The dashboard's half is `endpointHealthLine` (`dashboard.jsx`, tested by
`controller/tests/endpoint_health.test.mjs`), and its job is mostly to STAY
SILENT: firmware that cannot report, and firmware that has not sent its first
tick yet, must not render as "not running". Accusing a working Echo for the
first thirty seconds of every reconnect is how this becomes the line everyone
learns to ignore.

## Two upstream syncs met the same question, and only one of them composed

The 2026-09-14 sync brought twelve upstream commits, and two of them had
independently answered a question this fork had already answered. **They did
not resolve the same way, and the difference is worth keeping.**

**Controller discovery COMPOSED, because upstream had left the slot open.**
Upstream built static endpoints (#166) and wrote in its own comment that the
persisted last-known tier was "a separate, not-yet-built piece" — which is
exactly what this fork had built. Better still, upstream's non-static branch
already carried the `lastKnownServer()` + `probeTCP` fast path. So the merge
was three grafts onto upstream's loop rather than a rewrite: seeding
`c.lastServer` from disk at startup (nothing else fills it, and losing that
once put every updated device back on mDNS-only), the offline record on
`/data`, and `FindServerWith`'s re-probe so one failed probe does not retire
the unicast path for a whole outage.

**One graft changed for the better in the merge, and that is the part to
copy.** The fork's all-clear fired on a registration-count delta; upstream's
`connect` now returns `healthy`, set at the read loop's exit — the one place a
connection that LASTED can be told from one accepted and dropped. The merged
version rides `healthy`, because an outage report that a flap cancels is worse
than none: it says the problem went away. **When a sync offers a better signal
for something the fork already does, take the signal, not just the feature.**

**emOS WiFi did NOT compose, and was declined on its own argument.** Both
sides taught the reload about emOS. Upstream kills the supplicant and lets
init's 5s supervision ticker restart it against the new conf; this fork's
`reload.go` uses `wpa_cli disconnect` and deliberately leaves the process
running, because — in its own words — killing the supplicant on a device whose
only management path is that radio removes the means of putting it back. That
is not two additions at one spot, it is two opposed answers, and the fork's
carries a documented safety argument that upstream's does not address.

So `wifi.go` stayed the fork's, and upstream's `wifi_test.go` went with it: it
tests `androidConf`/`emosConf`/`baseOS`, which are that version's structure.
**What was given up is real and should be re-decided rather than re-discovered**
— upstream also omits the WPS/P2P block on emOS, which this fork still emits.

**The general rule both cases produce:** ask whether the two sides answered the
same QUESTION, not whether they touched the same lines. Upstream naming its own
missing tier is what made the first one a graft; the fork's comment arguing
against upstream's mechanism by name is what made the second one a decision
somebody has to take.

### And the WiFi decision was re-taken the other way on 2026-12-29

**The sync of 2026-12-29 brought upstream's retire-and-respawn reload again,
and this time it is the one kept** — on evidence that was already in this
repository when the first decision was made and that nobody had looked for.

The fork's objection was that killing the supplicant on a device whose only
management path is that radio removes the means of putting it back. It does
not: **init is the supervisor, not the control socket.** `net_main` in
`emos/init/init.c` respawns wpa_supplicant within one 5s turn whenever it is
gone, and `wifi_undo` — init's own three-minute rollback — already SIGTERMs it
to put the previous conf back. And `emos/device/em-wifi`, the emOS WiFi tool
this project ships, has done exactly upstream's thing all along: set the
deinit flag, `killall wpa_supplicant`, wait for an address. Two mechanisms for
one job, disagreeing, was the real hazard.

Upstream's also carries a fix the `wpa_cli disconnect` path never needed and
could not have: the MT8163 driver reports WoWLAN as enabled, so hostap skips
the deauth at deinit and leaves the old link and its PTK in the firmware, and
the NEXT supplicant has its PTK refused for minutes.

`reload.go` is now the two bodies and the ORDER each needs —
`reloadAndroid` writes with the radio down, `reloadEmOS` writes BEFORE it
retires, because init reads the conf as it finds it — with the steps injected
so both orders are pinned by test on a host with no radio.

**The part worth keeping is how the re-decision was forced.** Nothing read the
old entry and disagreed with it: the merge took upstream's `reloadConf`,
`pickSupplicant` and `reloadWith` lost their only caller, and `staticcheck`'s
U1000 reported six unused symbols in one file. A dead function is what a
silently reversed decision looks like from the outside — **so an unused-code
finding in a file this documentation argues about is a decision to re-take,
not a tidy-up.**

## A discard armed for a stream that never ends is silent, permanent, and looks healthy

**The music plane has four flushers and three of them are local producers that
never send an end-of-stream.** `audioStream.flush()` arms `discarding` so the
remainder of a flushed stream is swallowed rather than played, and **nothing
but `endStream()` clears it**. librespot and shairport-sync write to a pipe and
simply stop; Sendspin's seek continues the same stream. None of them sends one,
ever.

Measured on hardware 2026-09-13, reported as "AirPlay volume does nothing and
there is no sound":

```
Spotify plays, its track ends -> FlushMusic -> discarding = true
AirPlay claims the plane, writes periods -> pump swallows every one
  -> returns (false, nil), which is SUCCESS
```

and it holds until librespot's PROCESS exits, because that is the one path
that reaches `EndMusicStream`.

**Why it survived four separate investigations of the same symptom:** every
signal a person would check reads healthy, because the one thing that went
wrong reports itself as a normal outcome.

| checked | read |
|---|---|
| plane owner | `airplay`, and the claim never lapsed — so audio WAS flowing |
| `[airplay] PumpMusic:` | nothing, because a discarded period is success |
| shairport-sync | 8.6% CPU, decoding continuously |
| AirPlay volume events | arriving, and moving the codec — a different path |
| speaker PCM | RUNNING, `hw_ptr` advancing at 48kHz in real time |
| `[aec] far:` | **absent**, and that was the only tell |

The AEC's far-end line is gated on `rms > 100`, so its silence was the one
measurement that distinguished "audio flowing" from "audio audible". **Nothing
reports the level of what the music plane actually carries**, which is why the
diagnosis took a dozen probes instead of one log read (#167).

**The fix is two things, and the second is the one that generalises:**

- `dropQueue()` alongside `flush()`, for a producer with no end-of-stream — and
  it CLEARS the flag rather than merely not setting it, so a device already
  stuck repairs itself. That matters because a device in this state cannot be
  talked out of it from the network: the fault is in the path the audio takes.
- **The music plane's handover calls it.** Whatever the previous owner armed
  was armed for ITS remainder, and the incoming audio is by definition not
  that. The per-caller corrections make the current code right; this makes the
  whole class of mistake unreachable no matter which call a future author
  picks.

`flush()` keeps its discard, and a test pins that: the controller does send an
end-of-stream, and the remainder already in its socket still has to be
swallowed. Fixing this by deleting the discard would reintroduce the bug
`flush` was written for.

## A descriptor opened in C crosses every exec, and both ALSA devices did

**librespot held the speaker.** Measured 2026-09-13: the firmware, librespot
and shairport-sync each had `fd 3 -> /dev/snd/pcmC0D23p` and
`fd 13 -> /dev/snd/pcmC0D24c` — same numbers, same devices.

**librespot is what makes this a proof rather than a suspicion.** It is built
`--no-default-features`, which drops every audio backend but the pipe and with
it alsa-sys; it has no code that can open a PCM. The descriptors can only have
come across the fork.

The cause is the language boundary, not a mistake at any call site: the PCM is
opened by tinyalsa's `pcm_open`, which is C's `open(fn, O_RDWR)`. **Go sets
`O_CLOEXEC` on everything it opens itself, C does not, and nothing in Go's exec
closes a descriptor it did not create.** So every one of the ~20 exec sites in
this firmware — tinymix, wpa_cli, iptables, `sh`, both endpoints — inherited
the card.

**Why that is worth fixing before it breaks anything.** This file already names
what a second holder sets up: two things opening the speaker is the #80 case, a
blocking open with no timeout and eighteen minutes of a stranded device. A
leaked descriptor is a holder nothing accounts for — closing the speaker here
does not release the substream while a child still has it, so the next open can
find it busy from a direction `waitForFreePcm` cannot see. And the children
holding it are daemons by design.

**The fix marks the descriptor, not the exec** (`internal/sndcloexec`), and that
choice is the general rule: fixing the exec means fixing twenty sites and every
one added later, while marking the descriptor where it is opened covers all of
them and cannot be forgotten by a future caller. It is the only version that
stays true.

**Two details the call sites needed and a third the tests did:**

- The speaker marks after EVERY open, not only the first, because that path
  also runs on a reopen. A child already running cannot pick up a new
  descriptor — inheritance happens at fork — so a later sweep is enough.
- The mic marks on its FIRST PERIOD rather than next to `GetAudioStream`,
  because the open happens inside that call on its own goroutine. A period in
  hand is the only proof the descriptor exists.
- The sweep reads `/proc/self/fd`, so it is testable off-target against a
  directory of symlinks whose targets need not exist — which matters, because
  the host CI runs on has no `/dev/snd` at all and the cgo half of this tree
  cannot even be compiled there.

## A source that cannot show it will keep playing may take an idle plane, never a busy one

**A feature that could not work took down the one that was working.** Measured
on hardware 2026-09-13, four log lines one second apart:

```
13:11:57 [librespot] Loading <COMEBACCC> with Spotify URI <...>
13:11:57 [librespot] ERROR spirc] Invalid state { the provided context has no tracks }
13:11:58 [airplay]   ending the session: preempted
13:11:58 [music]     plane owner: spotify
13:11:58 [airplay]   shairport-sync exited: signal: killed
13:12:03 [speaker]   music stream complete — returning to silence
```

A Spotify DJ context resolved empty (see the section below). librespot started
the fallback track anyway, that audio claimed the music plane, and the claim
evicted a **live** AirPlay session — which for AirPlay means killing
shairport-sync, so the phone's session is over and `musicplane`'s no-rejoin
rule means nothing brings it back. Five seconds later Spotify stopped too. The
user's report was the correct one: *Spotify zwingt auch AirPlay in die Knie.*

**Every step of that was working as designed, which is the interesting part.**
Preempting AirPlay when the user starts Spotify is right. Ending the session
rather than just muting it is right. No rejoin is right. What was missing was
that the arbiter had exactly one way to ask — `Claim`, which evicts — so a
source about to die for five seconds asked with the same authority as one
about to play an album.

`Owner.ClaimIfFree` is the second way to ask, and the rule it expresses is the
general one in the heading. **Only the caller can know which it is** — the
arbiter cannot tell a fallback track from a chosen one, and neither can the
PCM — so it is offered alongside `Claim` rather than replacing it.

`internal/spotify` decides that from librespot's stderr, because that is the
only place it is knowable: no status socket, exit code 1 for every fault, and
the audio itself carries no hint. **The ordering is the whole design and is
what a test has to pin**: librespot announces the fallback with `Loading <...>`
*before* it discovers the context is empty, so a flag cleared by `Loading` and
set by the error ends up SET for the claim one second later — while a real
track, announced by its own `Loading` after the failure, clears it in time for
the claim it needs. That is also why no timeout is needed: the flag can only
ever withhold an eviction, never playback, so a flag stuck on cannot silence
anything.

**The general trap this came out of:** a capability that is a strict
*narrowing* of an existing one looks like it needs no interface change and
therefore gets expressed as a special case at one call site. It was worth the
fourth verb on `Plane`, `PlaneOwner` and `Scoped`, because "may I have this
without taking it from anybody" is a question every producer will eventually
need to ask, and a version of it hidden inside `internal/spotify` would have
been re-invented differently by the next one.

## Spotify DJ cannot play, and a log nobody can read is how that stayed a mystery

**Measured on hardware 2026-09-13**, across a 45-minute session: all seven
fatal Spotify context errors were the SAME context — `context_description:
"DJ"`, `spotify:playlist:37i9dQZF1EYkqdzj48dyYq`. Not one ordinary playlist,
album or track failed; they played before and after each failure, and librespot
never crashed or was restarted.

The dump says why in three lines out of sixty:

```
pages: [ ContextPage { page_url: None, next_page_url: None, tracks: [] } ]
metadata: { "lexicon_context_url": "hm://lexicon-session-provider/..." }
```

One page, no tracks, and no `page_url` to fetch any from. DJ's tracks come from
the lexicon session provider that the response itself names, and the string
`lexicon` appears nowhere in librespot's connect module (checked against
v0.8.0). So librespot resolves the ordinary `context://` path, gets an empty
context, and `update_context` rejects it before it ever looks at `page_url`:

```rust
if context.pages.iter().all(|p| p.tracks.is_empty()) {
    error!("context didn't have any tracks: {context:#?}");
    Err(StateError::ContextHasNoTracks)?;
```

**No pin fixes it** — it is a protocol librespot does not speak, not a version
behind. It is fixed here instead, in `device/librespot/patches/`: `0001`
follows `lexicon_context_url` when every page is trackless, which is the whole
of what DJ needed to play at all. `internal/spotify/logfilter.go` stays,
because the dump is what a NEW unimplemented provider will look like.

**Three things about that filter are deliberate, and each is the general form
of something that cost time here:**

- **It keys on `lexicon_context_url`, not on `"DJ"` and not on the playlist
  id.** The condition is "this context's tracks live behind a session provider
  librespot does not implement"; DJ is the one instance that has been measured.
  A display string can be localised and a playlist id can be minted again.
- **The summary carries the COUNT of what it dropped.** A suppressed dump that
  says how big it was cannot be misread as a log with nothing in it, which is
  the only way suppression is honest.
- **A dump body is an INDENTED line, not merely one that is not a log line.**
  env_logger always starts with `[`, and Rust's `{:#?}` always indents — so a
  panic, whose first line is neither, still comes through.

**And the diagnostic lesson is the one that generalises past Spotify:** three
models of this failure were written and all three were wrong, because each was
built from a snapshot of a log taken after the fact. What settled it was
grepping the WHOLE log for every occurrence of the error together with the
context each one named — seven failures, one context. A single occurrence
cannot distinguish "this context is broken" from "this feature is flaky", and
"flaky" is the answer that gets written down when nobody counts.

## The DJ speaks, and the speech is a file the client has to make itself

**A DJ line is not audio in the play context.** Each narrated track carries
`narration.intro.ssml` (and sometimes `narration.outro.ssml`) plus the
parameters to render it — `voice`, `tts_provider`, `sample_rate`, `loudness`,
`true_peak` — and nothing that points at a file. The client synthesises the
speech: `POST /client-tts/v1/fulfill` with a `TtsRequest`, answered **303 with
an empty body** and the audio url in `Location`. `0002` does that call, `0003`
plays what comes back.

**The answer is MP3 even though the request asks for PCM.** Measured on
hardware 2026-09-14: `audio_format = PCM` going out, a url reading
`/v2/generate/sonantic_large/pcm/44100/dj-final-de/…` coming back, and `FF FB`
— an MPEG-1 Layer III frame header — in the first two bytes of the body. The
field describes what was asked for, not what was sent; **read the bytes.**
Decoding it costs nothing, because symphonia is already in `playback`'s
dependencies with its `mp3` feature on.

**Four rules the playback follows, all of them from devgianlu/go-librespot**,
which is the only other implementation of this and had settled each one:

- **Sequential, never mixed.** The official client reports
  `ms_narration_overlapping = 0`.
- **A failing line costs only itself.** `NarratedDecoder` returns an error only
  from the track; a clip that will not decode is dropped with a warning. Losing
  the music because the DJ could not be synthesised would be a worse device
  than one that does not talk.
- **The position stays the track's while a clip plays.** A clip's own timeline
  would send a progress bar back to zero and then jump.
- **Absent loudness is reported, not defaulted.** Taking a missing value as `0`
  means normalising against 0 LUFS, which attenuates the clip to nothing — a
  silent DJ that looks like a working one.

**The clip is MONO, and the track decoder is right to refuse it.** Measured on
hardware 2026-09-14: the German DJ's lines come back as single-channel MP3, so
`SymphoniaDecoder` answers `Unsupported number of channels: 0b…0001` and the
line is dropped — the device plays the music and never speaks, which is exactly
what a working "a failing narration costs only itself" looks like from the
outside and exactly why that rule needed a second pair of eyes. Narration
therefore has its OWN decoder (`narration::ClipDecoder`), differing from the
track's in one way: it accepts one channel and duplicates it into both. The
track decoder is left strict, because upmixing a mono TRACK would hide a real
fault. Same 44100Hz limit on both, since nothing here resamples.

**`supports_dj` is a claim the official app reads, and it was false.** With it
false the Spotify app puts up *"In der Betaversion ist die Stimme des DJs auf
diesem Lautsprecher nicht verfügbar"* — on the same device whose log, in that
same session, shows the narration arriving and being decoded. So the banner was
ours. Upstream sets it false and is right to; this build sets it true because
it implements the thing. **The flag is the claim and the code is the proof, and
neither may move without the other** — a capability declared ahead of its
implementation is the `oww_shadow`/`oww_trigger` mistake in another costume,
and one withheld behind a working implementation is a feature the service
silently declines to send.

**A seek must put playback back on the TRACK, in both directions.** Forwards
that is the documented rule — a listener who scrubs wants the music, not the
rest of the sentence. Backwards is the half that bites: librespot repeats a
track by keeping the finished decoder and seeking it to 0, so a wrapper that
only rewinds an intro stays parked past its last part and answers the repeat
with **silence**. Caught by reading the diff rather than by a test, and pinned
by one since. The general form: a wrapper that tracks a position of its own has
to answer a seek from every position it can be in, not from the one the feature
was designed around.

**Two things are ours rather than ported, and both are about this device:**

- **The gain is DIVIDED by the track's.** librespot applies one normalisation
  factor — the track's — to everything a decoder hands it, and the DJ is
  mastered separately, which is why the metadata carries its own loudness at
  all. Pre-dividing makes the player's own multiplication land on the clip's.
  The general form: when a wrapper sits under a stage that will scale its
  output, it has to undo that stage, not ignore it.
- **Rendering is bounded at 8s per clip**
  (`NARRATION_RENDER_TIMEOUT`). It is two round trips to services the rest of
  playback never touches, and they sit in front of the first note; without a
  limit a slow synthesis is indistinguishable from a device that did not react
  to being pressed.

**The narration rides the LOAD command, and preload had to carry it too.**
The player does not know the context, so `PlayerCommand::Load` and
`PlayerCommand::Preload` both gained `Option<Narration>` and `PlayerState::
Loading` keeps a copy — a scrub arriving before the load finishes restarts it,
and without the copy that silently drops the line. Missing the preload half
would have been the interesting bug: it only shows on auto-advance, which is
every track after the first, so the feature would have worked exactly once per
click and looked like flakiness.

## A refused Spotify credential must be DELETED, not retried

**An endpoint that can only be repaired from the network cannot be repaired by
restarting it, and librespot's own repair path is what the restart breaks.**

librespot keeps the last login's credential blob in its cache (`--cache`; the
audio half is disabled) so the Echo stays authorised across reboots. When
Spotify stops accepting that blob, spirc initialisation fails and the process
EXITS. The supervisor restarts it, it reads the same dead blob, it exits again.
Measured on hardware 2026-09-12: `could not initialize spirc: Invalid state
{ Login request was denied: INVALID_CREDENTIALS }` every 15-30s, indefinitely,
with `[spotify] librespot exited: exit status 1` behind each one.

**The loop is not merely wasteful — it disables the repair.** Zeroconf sign-in
is two requests: the app reads the device's public key from `getInfo`,
encrypts its blob against it, and POSTs that to `addUser`. The key pair is
generated PER PROCESS, so a restart between those two requests decrypts the
blob with a key it was not encrypted for and the device answers `MAC mismatch`.
That line sat ten seconds before an exit in the same log, and reading it as a
second fault is the trap: it is the recovery failing because of the fault it
would have ended.

`internal/spotify/credentials.go` deletes the blob after it has been refused,
so librespot comes back in the state a speaker nobody has used yet is in —
advertised, waiting to be picked. The cost is one tap in the app.

Three things not to unpick:

- **`MAC mismatch` is deliberately NOT a rejection of the stored credential**,
  and that is the whole subtlety. It comes from `librespot_discovery::server`
  and is somebody else's blob failing to decrypt. Counting it would delete a
  working authorisation every time a phone's sign-in raced a restart — the
  expensive direction, since it signs the speaker out of an account it was
  correctly authorised for.
- **The flag is per SESSION, cleared at each start**, or a refusal would
  outlive itself and delete the credential a later healthy run had just
  stored.
- **The watch lives in the stderr relay because nothing else can see it.**
  Every librespot fault exits 1, so by the time `session` returns, a refused
  credential and a missing ALSA device are the same value. The distinction
  exists only in librespot's own words.

The general shape is worth keeping: **a stored credential that the far end has
stopped accepting is not a transient error and must not be retried.** The same
question applies to the device link token and to any future cached
authorisation — retrying forever looks like resilience and is a device that can
never come back.

## Running on emOS: the Android call sites, and the one that was load-bearing

The firmware runs on two bases (see `internal/platform`) and almost nothing
needs to care — mic, speaker, LEDs, buttons, ambient light, jack detect and
WiFi state are all ALSA, i2c, evdev, sysfs and wpa_supplicant. What DOES care
is the handful of places that ask Amazon's init to let go of hardware, and one
place that reaches into Android's framework.

**`stop <service>` × 6 now goes through `internal/androidsvc`**, which is a
no-op on emOS. Five of those are cost and noise: two wasted fork/execs per
site per start, and `internal/bindings/mic` logged its failure, so an emOS
device would print a line about a service that does not exist on every boot.

**The sixth decided whether the device booted at all.**
`buttons.NewButtonController` returns whatever `stop acebutton` returns and
`cmd/server.go` calls `log.Fatalf` on it. Whether an emOS device came up
therefore rested on what Amazon's toolbox `stop` does when `property_set` has
no socket to write to — it ignores the failure and exits 0, so it would have
worked. **That is a load-bearing assumption about a vendor binary's
undocumented exit code, sitting on the path that decides whether an Echo
starts.** Gating removes the question rather than answering it, and the answer
was never written down anywhere a reader of this tree could check.

`platform.IsAndroid()` is the gate, and **Unknown counts as Android** — the
same default `base_os` takes everywhere else, because firmware that cannot
tell must behave as the existing fleet does. Being wrong that way costs a
failed exec; being wrong the other way is hardware nobody asked Android to
release, which presents as silence, a dead ring or a dead microphone.

`internal/bluetooth` skips its `pm disable` sweep the same way: emOS has no
Bluedroid and no package manager, so `/dev/stpbt` is unowned and there is
nothing to disable. Said once at info, not four `pm` failures and a `settings`
failure per start.

### The WiFi change is the one that would really have broken

Everything in `internal/wifi` is portable except the two lines in the middle
that take wpa_supplicant down and bring it back: the backup, the pending
marker, the association/address/registration gates, the automatic restore and
`RecoverIfPending` are all base-independent and correct on both. FireOS runs
the supplicant under its framework, so `svc wifi disable`/`enable` is the only
safe lever and the package comment lists what happens to anyone who reaches
past it. emOS runs the supplicant directly and has **no `svc` on PATH at
all** — so the Android path does not fail loudly there, it fails as a missing
binary, `disableWifi` returns an error, and the change is refused every time.
A dashboard control that refuses every time is exactly the "control that
silently does nothing" the capability rule forbids.

`reload.go` picks a `supplicant` per base. Three things in the emOS half:

- **`disconnect`, never `terminate`.** It leaves the process running, so the
  control socket every later step needs — the ROLLBACK's included — stays
  open. Killing the supplicant on a device whose only management path is that
  radio removes the means of putting it back.
- **`reconfigure` before `reassociate`, in that order.** `reassociate` alone
  re-joins what the supplicant already holds in memory, which is the OLD
  network; the gates would then pass against the old SSID and commit a change
  that never happened. That is the same shape as the FireOS clobber the
  package comment records, reached from the other side, and it is pinned by
  test.
- **dhcpcd is not touched.** Forcing a fresh lease by killing it rests on
  init respawning it, which is true for a service in emOS's table and
  catastrophic if it is not — the rollback would then also come up with no
  address. The existing client renews or the IPv4 gate fails and rolls back,
  which is the safe direction.

**What makes an unproven path shippable is that the safety model is the
proven part.** A wrong reload cannot strand the device: the gates fail, the
backup goes back through the same reload, and if even that leaves it without
an address, `RecoverIfPending` restores the old conf at the next process
start. The failure mode is a reboot, not an Echo on a network nobody can
reach.

### What is NOT gated, and the correction that matters

`tinymix`, `getprop` and `iptables` are all reached bare and all keep working,
because **emOS mounts Amazon's `/system` read-only** — they are files on a
filesystem, not services. `getprop` additionally has a `/proc/cmdline`
fallback for the serial, since there is no property service to answer it.

That mount is the trap. "emOS has no firewall" was written in this file and in
`internal/netfilter` and is **reasoning about the POLICY presented as a fact
about the BINARY**: the default-deny policy comes from one of Amazon's init
scripts and does not run, while the binary comes from `/system` and does. The
same mistake is available for every Android tool this firmware reaches for.
Ask which of the two an absence would come from before writing it down.

### There was no 127.0.0.1 either, and that is the layer underneath

**emOS' init brought up `wlan0` and nothing else** (#226). Linux does not
configure the loopback by itself — Android's init does — so an emOS device had
no 127.0.0.1 at all, for any program, from the first boot onwards.

It stayed invisible because nothing had asked. The first thing that did was
AirPlay 2, and only once the name half below was fixed: nqptp then resolved
`localhost`, tried to bind, and got

    nqptp is unable to listen on port 9000. The error is: 99,
    "Cannot assign requested address".

`EADDRNOTAVAIL` on a bind to 127.0.0.1 has one cause. **The discriminator is
what did NOT fail**: nqptp's wildcard sockets on UDP 319 and 320 came up in the
same breath, so it is the loopback and not the socket layer.

`internal/loopback` brings it up from the firmware and `loopback_up` does it in
the init. Both, deliberately: the init is the right home — a device should be
correct before our firmware starts, and a console session is precisely the case
the firmware's copy cannot cover — and the firmware's copy is the one that can
reach a fielded device, because the init ships in a boot image somebody has to
flash.

**Neither is gated on the base**, for `internal/netfilter`'s reason: the
question is about the INTERFACE, not about which userspace booted. The firmware
reads the flags and the address first and writes nothing when both are already
right, which is every FireOS device and every start after emOS' init learns to
do it.

**Two failures, one feature, and each was invisible while the other held.** The
name not resolving and the address not existing both present as AirPlay 2 not
working, and fixing either alone changes only which error you get. Worth
remembering when a fix "does not help": it may have moved the wall rather than
failed.

### And the names still did not resolve, because bionic refuses its own proxy

**`getaddrinfo` on emOS answers nothing, and `gethostbyname` answers
everything** (#263). Both go to `/dev/socket/dnsproxyd`, both are served by the
same `dnsproxy_serve`, and librespot, shairport-sync and nqptp all use the one
that fails — so Spotify Connect and AirPlay die at startup while every panel
reads healthy.

**The proxy is not at fault, and this is the rare case where matching netd
harder is provably the wrong move.** Measured 2026-09-21 with
`device/tools/dnsprobe` (#264): the reply is netd's serialisation byte for byte with
the right address, and Amazon's bionic rejects it — along with every other
shape netd could send, eight of which were tried. Held open rather than closed,
bionic **blocks**, so it wants more per entry than AOSP android-5.1.1_r38 does.
A parser that wants something netd never writes cannot be satisfied by
resembling netd.

So `device/gaishim/` answers `getaddrinfo` itself, over `gethostbyname`, and
the firmware `LD_PRELOAD`s it into the three endpoint processes. Three
consequences worth carrying:

- **A fourth endpoint has to do the same.** The preload is applied at the
  `exec`, in `internal/endpoint.Resolver.Env`, and a new subprocess that does
  not call it inherits nothing — it will resolve no name on emOS and say
  nothing about why.
- **The gate is `base_os`, and never a version.** On FireOS netd answers and
  the shim would replace a full resolver with a deliberately small one. An
  UNKNOWN base reads as FireOS, for `em_platform.android_userspace`'s reason:
  absence must not change what the existing fleet does.
- **It is read per SESSION, not once at start.** The library is installed by
  the controller at any moment, and re-statting per session is what makes an
  install take effect on the next restart — 60 seconds — rather than the next
  reboot.

**This is the same shape as the loopback above, and lands on the other side of
it.** There the init was the right home and the firmware's copy was the one
that could reach a fielded device. Here emOS cannot be the home at all: nobody
knows the wire format Amazon's bionic wants, and an emOS fix ships only in a
boot image somebody has to assemble. #263 stays open for the disassembly; the
endpoints do not have to wait for it.

### A peer found by NAME is a peer this device cannot find

**`getaddrinfo("localhost")` fails on emOS**, and the general form is worth
holding onto because it is not about AirPlay: a program that locates a LOCAL
peer by a name rather than by an address is relying on a resolver, and the
resolver here is our own. bionic goes to `/dev/socket/dnsproxyd`, emOS's proxy
(`emos/init/init.c`) sends every non-literal name to the upstream nameserver,
and a router answering NXDOMAIN for `localhost` comes back as `EAI_NODATA`.
netd has a hosts-file path, so nothing of this is visible under FireOS.

Measured 2026-09-19: nqptp binds its control port as `localhost` and
shairport-sync resolves the same name to reach it, both `die()`, both exited
once a minute for hours, and **AirPlay 2 had therefore never started on a
device** — with the failure reported at each end in the language of a different
function (#218; `nqptp-utilities.c:67` labels a `getaddrinfo` failure
`getifaddrs`). The receiver is fixed in the build, with
`compat/android_localhost.c` rewriting the name to the literal; the proxy is
#219 and is the repair that covers the next program.

Worth noticing what did NOT report it. Both binaries were installed,
executable, the right size and reporting `ok: true`; `endpoint_health` had them
as enabled-and-not-alive with a climbing restart count, which is exactly the
signal that section was built for — and the thing that named the cause was
`internal/logrelay` carrying a line of somebody else's stderr off the device.
Neither existed a fortnight ago, and without the second this is a binary that
does not work for a reason nobody can see.

**And bionic has TWO of those resolver paths, which is the trap one layer
down.** `getaddrinfo` is what Rust, Go and anything modern uses — librespot
and shairport-sync among them — while `gethostbyname` is the older call, and
each has its own request line and its own reply serialisation on
`/dev/socket/dnsproxyd`. emOS implemented the first only, with the comment
that the second had "no caller that has been measured to need it".

**The caller that needed it was the test.** Amazon's `/system/bin/ping` takes
the old path, so the one command anybody runs to check name resolution failed
on a device whose resolver was working — `unknown host` from a proxy that was
up, answering, and never asked (measured 2026-09-21, and it cost a wrong
diagnosis in the controller's own panel). emOS 0.7.0-fx.1 answers both.

The general shape is worth more than the fix: **when a platform offers two
entry points to the same service, implementing one leaves an instrument that
lies rather than a feature that is missing** — and the instrument is what
everything else is judged by. The controller's probe now names which of the
two it measured (`em_devicediag`), because on an older emOS the answer means
nothing.

### One helper for two limits: a TXT string is 255 bytes, a name label is 63

**The third wall behind the two above, and the one that had actually never
let AirPlay 2 start** (#229). tinysvcmdns encodes every DNS-SD TXT string with
`create_label` — the helper that also builds *name* labels, so it enforces 63
bytes and returns `NULL` past it. `rr_add_txt` stores that `NULL` without
looking, and `mdns_encode_rr` reads `txt_rec->txt[0]` off it. AirPlay 2
advertises `pk=` plus a 32-byte Ed25519 key as hex: **67 bytes**, on every
device, every time. RFC 6763 allows a TXT string 255; only the name label is
63, and the two limits met in one function.

`compat/tinysvc_txt.c` is the encoder that separates them, and
`mdns_tinysvcmdns.c` builds the service's TXT record itself and hands it over
with `mdnsd_add_rr` rather than letting `mdnsd_register_svc` run the strings
through `create_label`. Upstream is untouched, so the 4.3.7 pin stays movable.

Four things worth keeping:

- **The general rule: two limits that differ must not share a helper**, and
  the tell is a function whose name says one of them. `create_label` is right
  about labels and was never asked whether it was the right tool for TXT.
- **A NULL that is STORED rather than checked moves the crash to another
  thread, another file and another second.** The refusal was correct and local;
  everything expensive came from nobody looking at the return. The same pair
  is the reason `em_txt_label` is documented as returning NULL *only* for what
  cannot be represented, and why its caller warns per record and carries on.
- **Why it hid for so long, and this is the part that generalises past mDNS:
  the crash was on the responder thread and the receiver is a subprocess.**
  Everything an operator can see said the endpoint was installed, executable,
  the right size and `ok: true`; `endpoint_health` said enabled-and-not-alive
  with a climbing restart count, which is exactly right and names no cause. It
  took `-vvv` on the device to see that only the FIRST of two announcements was
  ever sent, and the kernel's own `unhandled ... fault at 0x00000000, esr
  0x92000005` — a READ of zero, with `pkt_buffer` and `PACKET_SIZE` in the
  register dump — to place it inside the encoder.
- **The classic build is the control, and it stays one.** Only the AP2 recipe
  copies our `mdns_tinysvcmdns.c` over upstream's, and our backend builds the
  primary service's TXT from mdns.h's `MDNS_RECORD_*` macros, which are all
  short. So classic ran throughout — which is what proved this was AP2-only
  and not the cancellation shim, whose `pthread_setcancelstate` call at
  `rtsp.c:5548` classic reaches and survives.

`compat/txtcheck.c` pins 63, 64, 67, 255 and 256 on a host, because those
numbers are the whole of what separates working from not; and the release
build asserts `em_txt_label` is actually linked into shairport-sync, since
reverting the one call site that references it would restore the fault with
nothing failing.

## Advertised is not reachable: FireOS drops every inbound port (`internal/netfilter`)

**This is what #77 was, after weeks of looking at mDNS.** FireOS ships
`-P INPUT DROP` with an allowlist of Amazon's own ports, and ours are not on
it. Read off a live device 2026-09-12:

```
-P INPUT DROP
-A INPUT -i wlan0 -p tcp -m state --state RELATED,ESTABLISHED -j ACCEPT
-A INPUT -i wlan0 -p udp -m udp --dport 5353 -j ACCEPT      <- mDNS
-A INPUT -i wlan0 -p tcp -m tcp --dport 4070 -j ACCEPT      <- Alexa
-A INPUT -i wlan0 -p udp -m udp --dport 5000 -j ACCEPT      <- UDP, not TCP
-A INPUT -p icmp -m state --state RELATED,ESTABLISHED -j ACCEPT
... policy DROP 605 packets, 89226 bytes
```

**The blind spot is structural, and it is the part worth carrying forward.**
Every plane this project has — control, data, shell, OTA — is dialled BY THE
DEVICE, so `RELATED,ESTABLISHED` covers all of them and nothing in the system
had ever opened a connection *to* an Echo. mDNS is allowed, so announcements
go out and are heard. So every instrument read healthy while the feature did
not work at all, and each measurement taken to check it agreed. **"Advertised"
was never "reachable", and nothing measured the difference** — which is why
`em_api._tcp_reachable` and the `port_open` column in the mDNS scan were added
alongside this.

Three traps in that one page of output:

- **`udp dpt:5000` is not AirPlay.** Amazon opened UDP 5000 for something of
  their own; shairport-sync's RTSP is **TCP** 5000. A rule read at a glance
  sends the next person away satisfied.
- **ICMP is `RELATED,ESTABLISHED` only**, so an echo request — which is NEW —
  is dropped, while `icmp_echo_ignore_all` reads 0 and says the kernel would
  have answered. A device that will not answer a ping reads as "off the
  network"; this one never was, and that mistake cost an afternoon and a
  wrong accusation aimed at the user's router.
- **The UDP range is the half that gets forgotten.** With only shairport's
  control port open, a session negotiates and then plays nothing — which
  presents as a broken speaker rather than as a firewall.

`internal/netfilter` opens exactly what the ENABLED endpoints need and closes
what they do not, called from the same two sites as the endpoint start/stop
(`applyFirewall` in `cmd/server.go`, at startup and on every config push).
Read the package comment before changing it; the rules that must never be
written (`-P`, `-F`, `-X`; a rule without an interface and a port) are
enforced by test, because this is a firewall on a device whose only management
path IS the network.

Two decisions not to unpick:

- **The ports are PINNED and the daemons are told them from the same
  constants.** librespot picks a random zeroconf port per start, which no rule
  can name. Rule and listener disagreeing is exactly the "connects and plays
  nothing" failure above, so there is one definition and both sides read it —
  pinned by test in `internal/spotify` and `internal/airplay`.
- **Delete-then-insert, not `-C` then `-I`.** The obvious idempotence rests on
  `-C` working, which is an assumption about a binary we do not ship and
  cannot exercise on the host. An iptables where `-C` misbehaves turns "check,
  then insert" into "insert" on a path that runs at every start AND every
  config push — a table that grows for the life of the device. `-D` in a
  bounded loop then `-I` needs only `-D`, and it REPAIRS a table that is
  already wrong instead of merely declining to make it worse.

**emOS still gets the rules, and the first version of this section said it
did not.** emOS has no default-deny policy — that is Amazon's init script,
which does not run — but it mounts Amazon's `/system`, so `/system/bin/iptables`
is present and works. `Sync` therefore inserts four ACCEPT rules into a table
whose policy is already ACCEPT: no-ops, a handful of execs at startup and per
config push. Left ungated on purpose, because the question the package answers
is about the TABLE rather than about which userspace booted — so a device that
one day runs a firewall under emOS works without anybody remembering this file.

`ErrUnavailable` covers a base with no iptables binary at all, which is neither
of the two we ship, and it exists so that case is said ONCE: the log relay
forwards lines matching `could not` to the controller, and a per-rule complaint
would put four warnings into somebody's Home Assistant log on every reconnect.

The correction is worth keeping as a shape: **"emOS has no firewall" was
reasoning about the POLICY, written as a fact about the BINARY**, and the two
come from different places — one from Amazon's init, one from a filesystem emOS
deliberately mounts. The same mistake is available for every other Android tool
this firmware reaches for, because `/system` is there under both bases.

## Two ways to go invisible, and the instrument that measured neither
(`internal/mcast`)

**A device can be absent from every picker for two different reasons, and every
on-device reading looks identical in both.** Conflating them is how a repair
gets credited for outages it cannot touch.

| | what is true | what fixes it |
|---|---|---|
| **the membership is gone** | `/proc/net/igmp` has lost 224.0.0.251 while both responders still hold UDP 5353 | restarting the endpoints re-joins the group — `Watcher` |
| **the membership is present and nothing arrives** | 224.0.0.251 joined, both endpoints healthy, and no mDNS reaches the interface | **nothing found so far holds**, and since #384 nothing is attempted either — the endpoint restart that looked like a repair was being credited by a counter measuring its own announcements. ALLMULTI restores reception for seconds; the device goes deaf again. What removes the SYMPTOM is `internal/mdnsannounce`: stop waiting to be asked |

**The second row read "unknown" until 2026-10-12**, and it is the one that was
costing the feature. It still has no cure — two have been shipped and both were
retracted. See "The interface stops accepting the group" below for what was
measured, and "Announcing instead of answering" for what was done about it
instead.

`Watcher` reads the membership on the network-repair ticker. The rules that
matter: **it opens no socket of its own** (joining from here would put the
membership on a socket the responders do not own — the group would read as
present, the watcher would fall silent, and the responders would still never
see a query, removing the symptom and the instrument together); a **failed read
is not absence**; and both the miss threshold and the doubling backoff exist
because a re-association is exactly when the membership is legitimately gone
for a moment AND when a restart is least likely to help.

### The interface stops accepting the group, and nothing found so far stops it (#367, 2026-10-12)

**Inbound multicast stops for good while every local indicator says it should
be arriving.** `/proc/net/igmp` holds 224.0.0.251 with two sockets,
`/proc/net/dev_mcast` carries `01005e0000fb`, `ip maddr` agrees, and
`Udp: InDatagrams` stays frozen across a browse six other Spotify hosts answer.

Measured on Studio, emOS 0.10.0-fx.1, both endpoints alive for 9.8 days:

| | |
|---|---|
| `InDatagrams` across a 20s browse six other hosts answered | **0** |
| `ping 224.0.0.251` from the device | **4 hosts answered** |
| `ping` to the controller | 0% loss, 1.4 ms |
| the firewall's own counter on the `-d 224.0.0.251 dpt:5353` rule | **1 packet in 13 minutes** |

So outbound multicast works, unicast works, the membership is present, and
nothing arrives.

**It is the Echo's own address filter, and `ip link set wlan0 allmulticast on`
proves it in two seconds:**

```
857856..857859  frozen at 1449228, firewall rule at 1 packet
                ip link set wlan0 allmulticast on
857862          1449231, rule 2
857868          1449237, rule 4
857873          1449240, rule 5
```

and the controller's scan immediately read both endpoints visible with their
ports reachable. The access point had been forwarding the group all along. The
MediaTek driver's offloaded filter goes stale while the host-side list it was
built from does not, so **nothing on the device reports the difference** —
which is why every instrument here read healthy for weeks.

**That measurement is real and the conclusion drawn from it was wrong.**
ALLMULTI shipped in v2.64.0-fx.1 with release notes saying the problem was
fixed. Measured again the same evening, with the flag reading `0x1203`
throughout: the device was deaf for eighteen seconds in the middle of a live
browse. Toggling the flag off and on again moved nothing. A full re-join — both
endpoints killed — gave a **four-second burst** (`859622 in=1458479`,
`859628 in=1458498`) and then fourteen seconds frozen.

So reception is intermittent on a scale of tens of seconds, in both directions,
and setting the flag once happened to coincide with a window in which it came
back. **Two releases were cut on exactly that coincidence** — see the lessons
at the end of this section, which were written after the first one and did not
prevent the second. The rule they should have been: *on an intermittent signal
a repair is not a repair until it has been reproduced twice, with the failure
re-established in between.*

`MultiKeeper` stays. The flag costs nothing on a home segment, the two-second
recovery was genuine, and taking it out would mean a third change to this area
on no evidence at all. It is prevention that sometimes helps, and it is not the
answer.

That also explains the repair that did work: restarting both endpoints takes
the membership refcount to 0 and back to 1, and the kernel then calls the
driver's `set_rx_mode`, re-programming the chip. Re-programming is a SIDE
EFFECT of that restart rather than its purpose, and `MultiKeeper` reaches it
without stopping anybody's music.

**Four things about the keeper**, which hold whether or not it is sufficient:

- **It re-checks rather than setting once.** The flag is host-side state that
  a re-association or a supplicant reconfigure can drop, so it rides the same
  30s repair ticker as the Watcher, for the Watcher's reason.
- **An unreadable flags word writes nothing.** `SIOCSIFFLAGS` takes the WHOLE
  word, so composing one from a value nobody read is how `IFF_UP` gets cleared
  on the interface the device is managed over. `HasAllMulti` returns an error
  rather than false for exactly this.
- **Gated on an endpoint being enabled**, the Watcher's and Prober's gate:
  passing every multicast frame to the host for a feature nobody switched on
  is a cost with no benefit.
- **The cost is real and is accepted.** ALLMULTI means the host sees every
  multicast frame on the segment. On a home LAN that is single figures per
  second and does not register beside the mic pipeline; on a busy segment it
  would. The alternative measured here is the two features not working at all.

**A shipped fix was wrong, and this is the record of it.** v2.63.1-fx.1 sent
unsolicited IGMP membership reports on a cadence, on the theory that the AP had
aged its snooping entry out. It does not fix this: a report pair sent by hand
moved `InDatagrams` by **zero over sixteen seconds**. The theory rested on one
earlier observation — traffic resumed nine seconds after a report — that did
not replicate when it was re-run, and the whole release was built on it. Two
lessons, and the second is the one that cost the afternoon:

- **A single observation of a thing starting again is not a measurement of
  what started it**, on a signal that is intermittent by nature. Re-run it
  before shipping, and especially before writing release notes that tell
  somebody their problem is solved.
- **"Visible" from the controller's scan can be its zeroconf CACHE.** A PTR
  carries a 4500s TTL, so a scan minutes after a real sighting reports visible
  against a device that has since gone deaf — and `port_open` is a live TCP
  probe that succeeds either way. The reading that corroborated the wrong fix
  was two cached records. Read `InDatagrams` or the firewall counter, which
  cannot be cached, and treat the scan as the confirmation rather than the
  measurement.

`device/tools/igmpprobe` stays: disproving that theory is what it did, and it
is still the way to send a membership report by hand on a device.

**What is still not known is what drops reception**, and every instrument on
the device reads healthy while it is happening. Open questions, each worth a
measurement rather than a guess: the device roams between three BSSIDs on this
network, two bands, two FRITZ!Boxes in a mesh; `iwpriv wlan0 set_power_mode 0`
changes nothing and `get_power_mode` is not supported by this driver; and
`Prober` did not fire once in twenty-six minutes of measured deafness, which is
its own fault and is what #345 is about.

### Announcing instead of answering (`internal/mdnsannounce`, #367)

**Transmission is unaffected the whole time reception is dead.** The same
device whose `InDatagrams` had been frozen for eight minutes still reached four
other hosts with `ping 224.0.0.251`. Every repair above tries to make the Echo
HEAR; this one stops needing it to.

mDNS has always allowed a responder to speak unprompted — RFC 6762 §8.3, an
ordinary response sent to the group with no question behind it — and every
browser on the LAN treats one as a cache update. So the firmware re-sends its
own announcements every 45 seconds, inside the 120s TTL the SRV, TXT and A
records carry, and the picker entry never expires. A device that cannot hear a
query is still listed, still resolvable from the cache, and still connectable,
because TCP to it works throughout.

**It does not compose the announcements, it keeps the ones its own responders
made.** The firmware binds the group before either endpoint starts and watches
for the announcement each sends on its way up; those copies arrive through the
kernel's **multicast loopback**, which is a local delivery and therefore
unaffected by the radio. The bytes are kept verbatim and sent again. A record
this package never parsed cannot be a record it got wrong, and `pk=`, `ft=` and
the rest go on being whatever the receiver that owns them says they are.

Five things that are load-bearing:

- **One socket, bound to the group, and it SENDS from 5353.** RFC 6762 §6:
  every Multicast DNS response MUST have source port 5353, and a conforming
  receiver discards one that does not. An ephemeral source port is legal for a
  one-shot query — which is what `device/tools/mdnsprobe` does — and wrong for
  this. Binding the group address rather than the wildcard also means Linux
  fills the source address in from the outgoing device, so what leaves carries
  the address the A record inside it claims.
- **Multicast loopback is off for sending.** On Linux the flag belongs to the
  SENDING socket, so turning it off stops the replay reaching the two
  responders on this host — which would look to them like somebody else
  claiming their names — and does nothing to the loopback copies of their
  announcements, which are the whole input.
- **A goodbye empties the cache.** A responder withdraws a name by repeating
  the record with TTL 0 (RFC 6762 §10.1), and both send one on their way out.
  Repeating a goodbye every 45 seconds would hold this device out of every
  picker on the network for as long as the firmware ran. That is the one thing
  the packets are parsed for, and the walk is a skip over names and record
  data (RFC 1035 §4.1), never an interpretation of them.
- **Identity is read as ONE value, not reset at each restart site.** The names
  the endpoints publish, which receiver binary is running, whether each is
  running at all, and the interface address — any change empties the cache. A
  reset call at each place that restarts an endpoint would be twelve sites
  today, a thirteenth is a normal thing to add, and nothing would go red when
  one was forgotten: the stale packet would simply go on being announced. A
  plain restart needs no reset at all, because a responder coming back under
  the same name announces the same records and the cache keeps one copy.
- **Every failure degrades to the old behaviour.** The socket not opening, the
  cache being empty, an endpoint stopped — each means the device is findable
  only while it can hear a query, which is where it was before. The other
  direction, a ghost in somebody's picker that accepts a connection to
  nothing, has no undo from here.

The tests are written against `github.com/miekg/dns` rather than against bytes
written out by hand: the question is whether the skip-walk agrees with a
conforming encoder about where a record ends, and checking it against our own
output would only prove we are consistent with ourselves.

**This does not fix the fault in the row above.** A deaf device still misses
everything else on the link, still cannot be resolved by a one-shot query from
a host with a cold cache, and still has whatever is wrong with it. It removes
the symptom somebody reports, which is the Echo dropping out of the AirPlay and
Spotify pickers while it sits there working.

**And two counters claim to reach the controller and do not.**
`Watcher.Repairs` is documented as riding the stats report and nothing reads
it; `Prober.Repairs` says the support bundle and nothing reads that either.
Checked 2026-10-12. Both comments now say so, and wiring them — with
`MultiKeeper.Sets` beside them — is the part of #367 that is not built.

### The cache bound decided WHICH services stayed in a picker (#386)

**The Echo was in the AirPlay picker and in no Spotify one, permanently, and
the number that would have said so read as healthy.** `DefaultMax` was 8, and
the device announced `8 record set(s)` on every round for hours — a cache
sitting at exactly its bound and never moving, which is indistinguishable from
a cache holding everything there is.

The arithmetic behind the 8 was off by a service. Its comment said "two
responders announce a handful of packets each at startup, so this is several
times what a healthy device produces" — but `shairport-sync` announces
`_raop._tcp` AND `_airplay._tcp`, so one responder fills eight slots by itself.

**Then the eviction policy made the exclusion permanent rather than merely
tight.** A full cache replaces the held packet carrying the FEWEST records,
and only if the new one carries strictly more:

```go
poorest, fewest := -1, m.Records
for i, have := range c.pkts {
    if hm.Records < fewest { poorest, fewest = i, hm.Records }
}
if poorest < 0 { c.refused++; return false }
```

That is right WITHIN a service — a startup announcement carrying PTR, SRV, TXT
and A together holds a picker entry whole where a browser's single-record
answer does not — and blind ACROSS services. librespot's PTR+SRV+TXT is leaner
than shairport's sets, so once the eight were AirPlay's it could never be
admitted. Not crowded: excluded, on every round, for the life of the process.

**The bound is 32 now, and what makes that safe is #385.** The limit was sized
against "a link that is talking"; since the listener began admitting only
packets sourced from this device's own address, foreign traffic cannot reach
`Observe` at all. What can fill it is exactly our own responders — three
service types today, a handful of packets each — so the bound is no longer
reached and the policy never has to arbitrate between services.

**The eviction is deliberately left alone.** Making a lean packet displace a
rich one trades permanent exclusion for churn, and the comment defending
"richest wins" is correct about the case it names. The fix is that the cache
never fills, not that it fills more fairly; `TestTheBoundIsNotReachedByThis
DevicesOwnResponders` pins the bound against a FOURTH endpoint, because that
is what would bring this back.

**`Cache.Stats` had existed the whole time with no caller**, which is why the
refusals were invisible — the same shape as `Watcher.Repairs` and
`Prober.Repairs` elsewhere in this file. They ride the hourly announce line
now (`seen/stored/refused/goodbyes/resets`), so a cache turning announcements
away says so instead of reporting the bound as a result.

**What this does NOT fix**: whether librespot's announcement reaches the
listener at all. #386's original measurement counted one self-sourced
multicast packet after a librespot restart against three after shairport's,
and that gap is unexplained — libmdns demonstrably calls `send_unsolicited` on
every service registration (`Responder::register`, libmdns 0.10.1), and
librespot holds 5353 beside the other two responders. So this removes one of
two possible causes; the hourly `refused=` is what will say whether it was the
only one.

### The probe that measured the firewall, and shipped three times

**`Prober`'s first version was wrong in a way this repository had already
written down one section above.** It SENT an mDNS query from an ephemeral port
with the unicast-response (QU) bit set and counted who answered — reasoning
carefully about not binding 5353, and not at all about whether the answers could
arrive.

They cannot. The replies come from foreign unicast addresses to a port no rule
names; `-m state --state ESTABLISHED` does not match them, because the query
went to 224.0.0.251 and the answer comes from 192.168.178.x, which conntrack
sees as a different flow; and the chain policy is DROP. **So it measured the
drop policy.** Read off hardware 2026-09-12, with the warning live in the log:

```
93704   14M ACCEPT   udp  --  wlan0  *  0.0.0.0/0  0.0.0.0/0  udp dpt:5353
```

The device had accepted ninety-three thousand mDNS packets. It was never deaf.

**`device/tools/mdnsprobe` has the same design and the same blind spot**, which
is why the reading that opened #142 — "heard only itself" — is an artefact
rather than a network fault, and why every conclusion drawn from it (including
an ARP-table argument about broadcast arriving while multicast did not) has to
be re-derived rather than repaired.

Three things worth keeping from it:

- **The lesson was already in this file.** "Advertised is not reachable: FireOS
  drops every inbound port" is the section immediately above, and its whole
  point is that every plane this project has is dialled BY the device, so
  nothing had ever needed an inbound rule. An instrument that quietly needed one
  was written anyway, directly underneath.
- **It survived three releases**, because its output was plausible and nothing
  contradicted it — the device really was hard to find in a picker, so a warning
  saying so read as confirmation. A wrong instrument that agrees with the
  symptom is worse than none.
- **It asked every host on the link to answer, on a cadence, for ever.** That
  cost was accepted for a measurement that could never have worked.

### And the third version measured the repair's own echo (#384, 2026-10-13)

**It then read the packet counter on the firewall's own mDNS rule, which
cannot be fooled BY the firewall and could be fooled by us.** A rule matches on
the DESTINATION address and says nothing about where a packet came from, and
the kernel delivers a locally sent multicast packet back up the input path with
the outgoing interface still on it. So this device's own announcements moved
the counter the probe read.

The repair is what made that fatal rather than merely imprecise: it restarted
both endpoints, both announced themselves as they came up, and the loopback
copies landed on the counter the probe was about to sample. **The repair
manufactured the recovery it then reported**, once a minute after every
attempt, for ever.

Measured on Studio with the arrivals split by source in `mangle PREROUTING` —
a table `netfilter.Sync` never touches, so nothing can displace it:

| repair | what the prober logged | our own source | any other host |
|---|---|---|---|
| #20, 12:31:39 | 12:32:39 — `2 mDNS packet(s) arrived` | 12:31:45 **+2** | **0** |
| #21, 12:42:39 | 12:43:39 — `2 mDNS packet(s) arrived` | 12:42:47 **+2** | **0** |

Nothing from any other host arrived in the whole 22 minutes, while broadcast
came in at roughly 3 packets a second throughout. And the **~11-minute period**
this file recorded as unexplained is the prober's own arithmetic: two 5-minute
windows to declare deafness, plus the minute to the next sample after the
repair. Episodes #17 to #21 are spaced 11:00, 11:00, 11:00, 11:00. Nothing on
the network has that period, because nothing on the network was involved.

### What it does now

**The group socket's own count of packets from OTHER hosts**
(`mdnsannounce.Listener.ForeignCount`, adapted by `mcast.SocketSample`).
`Watch` already has to tell them apart, because it caches only what this
device published — so the packets it discards ARE the measurement, and the
instrument costs one counter on a socket that is already open: no exec, no
positional parsing of iptables output, and no new rule on a firewall whose
device is managed over the network it protects.

Five things not to unpick:

- **Deafness is a RATE, not absolute silence** (`MinRatePerMin`, 6/min).
  "About a packet a second" is ~300 a window, and a test built on that number
  fires only at ZERO — so a device at 3% of the LAN rate read as healthy
  because its counter was moving. Measured 2026-09-24 against a machine on
  the same BSSID and channel: 235/min healthy against 2/min on the device, a
  factor of 117, invisible to every phone on that network. Three outcomes,
  not two: heard, STARVED, silent. A trickle earns a longer look than silence
  (`StarvedMisses` 3 against `ProbeMisses` 2), and the episode is dated from
  the first quiet window of EITHER kind, or an outage that decayed rather
  than stopped is under-reported. `MinRate` negative restores the old rule
  for a network this floor is wrong for. One LAN's number, so it is named
  rather than inlined — and what a wrong value costs is a log line, because
  of the next bullet.
- **A counter that goes DOWN is a process restart, never silence**, and the
  Tracker's existing re-baseline covers it — it was written for rule
  re-insertion and the reading is the same.
- **No SOCKET is not a reading of zero** (`mcast.ErrNoSocket`). Zero is a
  measurement; absent means this device cannot be asked, and a probe that
  reads the two the same way reports a device deaf it has never listened to.
- **A packet whose origin cannot be decided is counted as neither.** If the
  interface address will not read, every arrival would look foreign and a deaf
  device would report hearing the whole LAN.
- **Nothing acts on it any more**, and that is a decision rather than the old
  omission — see the repair below.
- **Deaf is not the same as unheard.** Announcements go out UNPROMPTED, so a
  responder that hears nothing still advertises, and a device can be deaf and
  listed at once — measured the same day, when this warning and the controller's
  "every enabled endpoint is visible" were both true in the same minute. The log
  line states the measurement and hands visibility to `em_mdnsscan`, pinned by
  `TestTheDeafLineDoesNotClaimTheDeviceIsInvisible`.

**The repair is gone — as a WIRING decision, not as deleted code**, and
fixing the instrument is what removed it. `Prober.Repair` is an optional
closure and `cmd/server.go` does not set it, so `Prober.repair` returns at
its first line; the machinery stays because the membership `Watcher` is
given the same closure and its fault is the one a fresh join does clear.
That distinction is worth the sentence: on 2026-12-30 a session grepped
`p.repair(` in `Tick`, found it, and filed an issue reporting the repair as
live without checking whether the closure was ever wired — the only thing
that decides it. `TestTheProberIsGivenNoRepair` now answers it in a second,
and holds the decision against a sync that would add the field back with
nothing going red. Restarting
the endpoints was credited with a fresh join that re-programs the chip's address
filter; the mechanism was disproved on 2026-10-12, and the evidence for it was
the echo above. It cost 21 repairs and 45 `shairport-sync` restarts in one day
on Studio, each dropping whatever AirPlay session was live. With a correct
counter a genuinely deaf device no longer talks the probe out of its verdict, so
the repair would fire on every cycle instead — which makes it dangerous rather
than merely useless. `internal/mdnsannounce` already removes the symptom it
reached for. **The membership `Watcher` keeps ITS repair**: that one answers a
different question (`/proc/net/igmp` has genuinely lost the group) and has a
mechanism that holds.

**Four versions, and every one of them measured something nearer than the
network.** A query whose answers the firewall dropped; the port's total,
including unicast; the mDNS rule, including our own loopback; and now the
socket. `device/CLAUDE.md` has said since version one that *a wrong instrument
that agrees with the symptom is worse than none* — and the thing that finally
caught it was splitting one counter by SOURCE, which is the question none of
the first three had been asked.

Both halves are gated on an endpoint actually being enabled. A device with both
switched off has nothing to be invisible with.

## The AirPlay device ID is the HomeKit private key, so picking it wrong is permanent (#375, 2026-10-13)

**shairport-sync derives its Ed25519 identity from the device ID string, with
no stored pairing to fall back on**, so the interface that ID is read off
decides whether a HomeKit pairing survives a reboot. Read off
`pair_ap/pair_homekit.c` at the 4.3.7 pin rather than measured:

```c
server_keypair(uint8_t *public_key, uint8_t *private_key, const char *device_id)
{
  uint8_t seed[crypto_sign_SEEDBYTES] = { 0 };
  memcpy(seed, device_id, len);          /* len = strlen(device_id), capped at 32 */
  crypto_sign_seed_keypair(public_key, private_key, seed);
}
```

The seed IS the ID. `pk=` in the TXT record, the key a controller pins at
pairing, and the key it verifies against on every later connection are all the
same pure function of it.

**And the ID came from `ifb0`** — the kernel's intermediate functional block,
a traffic-shaping dummy that carries nothing and is given a **random MAC at
every boot**. shairport takes the first interface `getifaddrs` returns with a
hardware address, and on this board, under emOS, that was it. Measured across
two boots of one Echo: `EE989004DDF2@Studio`, then `8EC201F2B2C5@Studio`.

So every reboot minted a new accessory and killed the old one's key. There is
nothing to repair afterwards: an owner has to remove the entry in Apple Home
and add it again.

Three things worth keeping:

- **The general rule: an identity that a peer PINS may not be derived from
  anything the kernel is free to re-roll.** A name in a picker recovers by
  itself; a long-term key does not, and the two were the same string here.
- **The fix is an ORDERING, not a named interface.** `compat/android_ifaddrs.c`
  puts an interface that is UP and carries a non-zero hardware address in
  front, which is the radio on this board and on any board — naming `wlan0`
  would be the same mistake `event2` is, one board's accident written down as
  a fact.
- **The predicate is tested with its teeth checked.** `compat/ifaddrscheck.c`
  drives it against Studio's measured interface table and re-rolls the dummy
  MACs to prove the answer does not move; breaking the predicate fails three
  of its checks, which is the only reason to believe the passing ones.

**What hid it was that nothing on the device is wrong while it happens.**
Audio played for 22 minutes with zero underruns, both endpoints were alive,
`endpoint_health` was clean, and the only visible fault was in somebody's
phone. The one on-device tell is the advertised name changing across boots,
which nothing compares against anything, and which only `-v` on the receiver
prints at all.

## AirPlay latency, and why the prime depth is not one number

**The music plane's prime gate was ~1s of PERMANENT latency for every
device-local source, and that is ours rather than AirPlay's.** `primePeriods`
= 24 (~1s) exists to protect the opening seconds of a CONTROLLER stream, where
measured 1.8–2.6s link stalls used to drain the buffer into audible gaps. That
is a justification about a WiFi hop — and librespot and shairport-sync are
processes on this device writing to a pipe, so the audio they produce never
takes that path.

It is also not a start-up cost that goes away. Both local producers pace
themselves at realtime — shairport-sync has its own clock and librespot is
paced by pipe backpressure — so the buffer settles at whatever depth the prime
gate demanded and stays there, and every sample waits for the periods ahead of
it. AirPlay already carries ~2s of protocol latency; a second on top is what
"der AirPlay-Ton ist mega verzögert" was measuring.

- **`speaker.MusicPrimeFor(local bool)`** returns 4 periods (~171ms) for a
  device-local owner and 24 for the controller. Set from the ONE observer that
  sees every handover (`musicplane.OnChange` in `cmd/server.go`), because that
  is the only place that knows who is filling the plane. It takes effect on the
  next stream, not the current one — `ready` consults it only while `playing`
  is false — so a mid-track handover cannot re-gate audio already flowing.
- **Not zero and not one.** A pipe read still arrives in bursts, the ALSA loop
  still takes exactly one period per iteration, and a mid-stream drain is
  counted against the stream as an underrun. A few periods of slack keeps a
  scheduling hiccup from reading as a fault.
- **`sampleRate` and `periodSize` moved to `format.go`, untagged**, so
  `musicprime.go` can turn periods into seconds on the host. `pcm_speaker.go`
  is `//go:build server` and nothing untagged can see inside it — the same
  reason `pcmwait.go` and `pcmstatus.go` exist. Both `periodSize` source guards
  (`internal/pcm`, `internal/sendspin`) read that file now.

**shairport-sync has to be TOLD what we add behind it, and `ConfigPath` was
declared and never written.** It plays each packet at the instant the sender
stamped it, so a backend that holds audio makes every packet late by that much;
`audio_backend_latency_offset_in_seconds` is how it is told, and with no config
file at all the setting was unreachable for the life of the package. The value
is derived from `speaker.LocalPrimeSeconds()` rather than written as a literal,
so changing the prime changes the compensation.

Two things not to undo:

- **The sign comes from shairport-sync's own sample** ("if the output device
  delays by 100 ms, set this to -0.1") and is **not measured here**.
  `EM_AIRPLAY_LATENCY_OFFSET` overrides it in seconds — an env var rather than
  a config key, for `EM_AEC_HW_REF`'s reason, and it exists so the number can
  be corrected against a real speaker without a rebuild.
- **A config that could not be written must not reach the command line.**
  shairport-sync REFUSES TO START on a `-c` file it cannot read, so
  `writeConfig` returns `""` on any failure and `args` omits the flag: the
  compensation is worth ~171ms, the receiver is worth AirPlay existing. Written
  to a temp file and renamed for the same reason — a half-written config is one
  it will not parse, and the observable is a receiver that never appears with
  the reason on a stderr nobody is reading yet.
- **A zero delay writes NO offset rather than `0.0`.** Same number, different
  statement: absent means nobody measured, and a caller that does not know its
  own pipeline should not assert there is none.

### The start of a session was one setting we had never written (#389)

**The delay between pressing play and hearing something is the stream latency
the SENDER asked for, and nothing else.** Every AirPlay 2 sender asks for
77175 + 11035 frames — 2.0005s at 44.1kHz; `rtp.c` logs the first number only
when it is something else. shairport then writes exactly that much silence
into the backend before the first note, because `audio_stdout.c` declares no
`delay()` function and `player.c` takes the no-delay branch:

```c
} else {
  // if the output device doesn't have a delay, we simply send the lead-in
  int64_t lead_time = conn->first_packet_time_to_play - local_time_now;
  ...
  config.output->play(silence, fs, play_samples_are_untimed, 0, 0);
```

An ALSA backend never reaches that: it asks the DAC how full it is and tops it
up to `audio_backend_buffer_desired_length`. Ours cannot be asked, so it is
handed the lot — and our music plane takes 128 periods (5.46s) without
blocking, so the whole 1.8s lands in the queue and is then played out at
realtime. That is the wait, and the same depth stays for the session, which is
the other half of why a pause used to ring on.

**Two settings, and the one we wrote was capping the one we needed.**

| key | says |
|---|---|
| `audio_backend_buffer_desired_length_in_seconds` | how much WE hold, so shairport knows how far ahead to release a frame |
| `audio_backend_latency_offset_in_seconds` | how much of the sender's latency to give back — the only lever on the wait |

Until this, the package wrote the backend delay as a NEGATIVE offset: right
about when the audio lands, and silent about how much we hold, so
`audio_stdout.c`'s own default of **1.0** stood — six times our 0.171s. That
default is what refused any real trim: `rtp.c` subtracts the declared backend
buffer before deciding whether an offset leaves a workable stream, and throws
the whole offset away past about −1.0s **without failing**, reverting to the
sender's full latency. So the order is forced — declare what we hold, then
spend the trim.

**`DefaultLatencyTrimSec` (1.2s) is derived, and its floor is shairport's own
resend timings**, not taste: `resend_control_first_check_time` 0.10,
`resend_control_check_interval_time` 0.25, `resend_control_last_check_time`
0.10, so a missing packet cannot be noticed, asked for and delivered inside
much under 0.35s. 0.8s of remaining latency leaves several rounds. A satellite
speaker has no group to stay in step with and no video to lip-sync to, which
is what the other 1.65s is for.

**The trade is real and is NOT measured on hardware**: a shorter cushion is
less room for a WiFi stall, on a device whose radio this file has a section
about. `EM_AIRPLAY_LATENCY_TRIM` overrides it in seconds, for
`EM_AIRPLAY_LATENCY_OFFSET`'s reason. If dropouts appear, the answer is a
larger floor rather than a return to 2.0s — and a config key somebody can
reach from the dashboard, which is the part of #389 that is not built.

**The silent failure worth remembering is the revert**, because it is the
shape that wastes an afternoon: an offset past the guard changes nothing at
all, the receiver starts normally, and the only sign is one `*warning` line in
shairport's own output on a device nobody is reading. A test pins the default
against the guard's arithmetic so a future change to either cannot quietly
cross it.

## What `PlaybackDelay` measures, and the buffer it used to miss

**`PlaybackDelay()` is the only thing standing between Sendspin's scheduler
and reality, and for the life of the package it reported half the pipeline.**
It returned ALSA's own `delay` from procfs — appl_ptr minus hw_ptr, frames the
hardware has been handed and not yet played. In FRONT of that sits the music
plane's software ring, which the DMA pointer cannot see: a period pushed by a
producer waits its turn in a Go channel, gets mixed, and only then becomes a
frame ALSA knows about.

**For a scheduled protocol that gap is a bias, not noise, and it converges
rather than cancelling.** `Runtime.correctLocked` asks when the next sample
would play (`now + queued/rate`), compares it to the timestamp the server
chose, and pads or trims the difference. Under-report the pipeline and it
concludes it is early by exactly the ring depth, so it pads; the padding goes
into the ring; the measurement does not move, because the ring is the part it
cannot see. The loop settles with the audio coming out LATE by the ring depth
and holds it there — and every number it logs agrees with itself, so nothing
on the device reports a fault. In a Music Assistant group with any correct
speaker, the symptom is an echo.

`speaker.PlaybackFrames(hwDelay, queuedPeriods)` is the sum, untagged and
host-tested for `musicprime.go`'s reason. Each ring entry is exactly one
period by construction — `PumpMusic` takes one period and the channel carries
them whole — so the depth is a count of periods and not of bytes.

**It answers about the MUSIC plane specifically.** Its only caller is Sendspin
asking about audio it is about to push. A voice-plane answer would be a
different question wearing the same name, and the name is what a future caller
will read.

**`OutputDelayMs` stays 0, and that is now written down at the call site.**
It covers only what lies beyond the hardware pointer — codec, amplifier,
analog path — because everything in front of it is measured. What remains is a
handful of milliseconds nobody has put a microphone in front of, and a guess
is the one thing that field must not carry: it is a FIXED offset the clock
filter can neither see nor undo, so a wrong number moves this speaker
permanently out of a group that is otherwise correct.

## The AirPlay slider can move the device volume (#30)

**Off by default, and a setting rather than a behaviour, because the
consequence belongs to whoever owns the room.** This device has ONE volume,
shared with the assistant: a phone that drops AirPlay to 20% drops the next
spoken answer to 20% as well. That is a defensible reading of "the slider sets
the device volume" and it is what was asked for — but meeting it for the first
time when the assistant whispers an answer is not, so it is chosen
(`airplayVolumeControl`, default false at BOTH ends).

Four parts, and each has one thing that is easy to get wrong:

- **The build.** `--with-stdout` offers no volume callback, so shairport-sync
  attenuates in SOFTWARE and never tells anyone the slider moved.
  `--with-metadata` is what makes `ssnc`/`pvol` exist. Note `shairport/build.sh`
  runs inside a single-quoted `bash -c`, so an apostrophe in a comment there
  ends the quoting and breaks the build.
- **The parse** (`metadata.go`). The stream has no root element and never
  ends, so `encoding/xml` would block for ever waiting for a close tag that is
  not coming — it is scanned for `</item>` instead. Only the FIRST field of
  pvol is read: the other three are shairport's derived values about a range
  it knows nothing about, since the stdout backend exposes no control. Every
  unrecognised item is skipped SILENTLY, or cover art alone puts a line in the
  log per track change.
- **The pipe** (`metadatapipe.go`). Two traps. Opening a FIFO for reading
  BLOCKS until a writer appears, so the open is `O_NONBLOCK` and the loop
  reopens on EOF — and then clears the flag, because a non-blocking *read*
  would burn a core for the length of every track. And a FIFO with no reader
  fills at 64KB and then blocks the WRITER, which is the process decoding the
  audio: so the config asks for metadata only when something is listening.
  `Options.OnVolume` is the single gate for all of it — nil means no config
  block, no pipe and no goroutine.
- **The mapping** (`server.LevelForAirPlayDB`). Both scales are dB, so it is
  an OFFSET: ctl 61 is 0.5dB a step with unity at 127, so `127 + dB*2` puts
  AirPlay's 0dB on the codec's unity gain. Treating the slider as a percentage
  of 0..127 is wrong twice — the control is dB-LINEAR, so a linear percentage
  crushes the bottom third into inaudibility, and it would discard the fact
  that AirPlay already sends decibels. `-144` is a MUTE SENTINEL and is
  checked explicitly, so a future change to the range cannot quietly turn mute
  into quiet. `volumeButtonFloor` is deliberately NOT applied: it exists so
  physical presses do not spend themselves crossing a silent third of the
  scale, and nothing about that applies to a slider somebody drags where they
  mean.

It paints the ring (`SetVolumeFromAirPlay` → `Set(level, true)`), unlike a
controller command: a remote set is nobody standing at the device, but a
slider is a person watching for the speaker to answer — the same thing a
button press is. It also marks the volume SEEDED, so the stored
`startupVolume` cannot land on top of a change the user just made.

**The handler is installed LIVE, and assuming it could be fixed at `New()`
was a bug in the first draft.** The setting arrives on a config push long
after the client is wired, so a callback resolved at startup meant turning it
on did nothing until the firmware restarted — while the label promised
otherwise. `SetVolumeHandler` is called from `applyAirplayConfig` on every
push, and a change that crosses nil↔non-nil restarts the receiver, because
whether metadata is asked for is written into shairport's CONFIG FILE and that
is produced when the process starts.

**The reader's lifetime follows the handler, and the ordering is the part that
bites.** Turning it on while the endpoint runs is the dangerous direction: the
config would tell shairport-sync to write down a FIFO, and a FIFO with no
reader fills at 64KB and then blocks the WRITER — the process decoding the
audio, so the symptom is the music stopping. `syncMetadataReader` starts the
reader *before* the restart that rewrites the config, and stops it when the
handler goes away so it cannot outlive what it reads for. One owner
(`metaStop != nil`), reconciled, rather than two places that can disagree.

**The firmware half was verified on hardware by injection, and that verification
was FLAWED in a way worth keeping.** Writing one synthetic `pvol` item into the
FIFO on a live device produced

```
[airplay] volume 0.0 dB -> level 127
Volume set to 127/127
```

which proves the parse, the mapping and the apply — and proves nothing about
the part that was broken. A shell redirect is a **blocking** writer: it parks
until a reader appears. The reader held the read end for a few microseconds out
of every second (O_RDONLY, EOF, close, sleep), so every writer that waits got
through and every writer that does not never found it. shairport-sync is the
second kind, and the feature had never once worked.

Measured 2026-09-13 during a live AirPlay session with audio playing: nothing
held the FIFO at either end and no `pvol` had ever arrived. The reader now holds
it `O_RDWR` for its whole life, the same as `internal/spotify`'s, and
`TestANonBlockingWriterReachesTheReader` writes the way shairport does —
non-blocking, no retry — which against the old code fails with `ENXIO`.

**The general lesson is about the injection, not the pipe.** Owning a FIFO makes
a fine injection point, and a test written through it inherits the tester's own
timing. When the thing under test is WHETHER SOMEBODY ELSE CAN REACH US, the
probe has to behave like them — otherwise it measures the half that already
worked and reports the whole.

## A pause reaches the music plane only because somebody reads the metadata (#387)

**shairport-sync answers a pause by ceasing to write to its pipe.** It sends
no end-of-stream, because a pipe has none — so the periods already queued on
the device play out at their own pace and the Echo keeps singing for seconds
after the button. Reported by the device's owner, 2026-10-13.

The transport state has been on the metadata stream all along, beside the
volume (`metadata_hub.c` at the 4.3.7 pin): `pbeg`/`pres` playing, `paus`
paused, `pend` stopped. `airplay.Options.OnPlayState` reads them and
`cmd/server.go` calls `PcmSpeaker.DropMusicQueue()` on anything that is not
playing — `dropQueue` rather than `flush`, because flush ARMS the discard for
the remainder of a stream that is ending, which is permanent for a producer
that never sends one.

**Two things sat in front of it, and both are the same mistake at different
depths: a true statement about the only consumer there was.**

- **The metadata gate was `OnVolume != nil`**, which is
  `airplayVolumeControl` and defaults OFF — so on an ordinary device
  shairport was never asked for metadata at all. The comment arguing for that
  gate is right about what it protects (a FIFO nobody reads blocks the
  process decoding the audio) and wrong about the condition: what must be
  true is that SOMETHING reads the pipe, not that the volume setting is on.
  Either handler opens it now.
- **`parseItem` discarded every item with no payload**, with the comment
  *"session begin/end carry nothing but their code — and nothing here wants
  one"*. The transport codes are exactly those items, so the state was thrown
  away one layer below the code meant to read it. It returns the item with
  nil `Data` now and lets the caller decide; `parseVolumeDB` refuses nil, so
  the volume half is untouched.

**The handlers are looked up PER EVENT rather than captured when the reader
starts**, which is what let the receiver restart go. `SetVolumeHandler` used
to kill shairport-sync mid-track whenever the volume setting crossed
nil↔non-nil, because the config file says whether to ask for metadata and is
written at exec. With a transport handler always installed that gate never
moves, so the restart is gone — and the restart it replaced was killing a
live AirPlay session to rewrite a file that was about to be identical. The
condition is the GATE, never the handler; a test pins both directions.

**It does not touch the delay before the first note**, which is a different
number and still unmeasured — see "AirPlay latency, and why the prime depth
is not one number" above, and note that AirPlay 2's buffered mode carries
about two seconds of Apple's own.

## Volume / mute persistence

- **Volume is software (`PcmSpeaker.SetVolume`, after the chain, ramped one
  period); the DAC sits at unity 127** and only mutes around amp/stream
  changes. 0.5dB/step law, unity 127, level 0 silent; starts from 100 via
  `SetVolumeApply`; silent until told.
- **Never above codec unity**: `DEVICE_VOLUME_MAX`/`volumeMax` = 127 (pinned),
  conversion in **one** place (`em_volume.py`). `Ext_Amp_Gain` (ctl 13) is inert;
  `HP Driver Gain Volume` (ctl 62) is live but a taste call.
- Buttons step 1dB (2 levels) over `volumeButtonFloor` (57)…127: 36 levels,
  one per ring state (12 LEDs × 3 brightnesses, `arcLEDs`); a press snaps to
  the grid. HA and Sendspin percentages map onto the same grid (1% = floor,
  `PercentToLevel` = `em_volume.ha_volume_to_device`, shared vectors in
  `server/testdata/volume_law.json`); Sendspin echoes its own command back
  (`PercentEcho`). Explicit `Set()` is not floored (HA 0.0 = silent); a press
  from below lands on the floor.
- `volumeButtonSound`: only on a button-made change after 100ms of quiet, never
  for HA sets; `VolumeCue` gets `speaker.VolumeGain(newLevel)` baked in once,
  bypasses EQ/chain; Up at ceiling replays, Down at floor is silent; presses
  replace the in-flight cue. Dashboard gates on `volume_cue`, not `wake_cue`.
  **Per-board level is `Voicing.CueTrimDb`** (radar −6, after the unity cap):
  the 350Hz tone skips the chain, and radar's woofer plays it in full where
  biscuit's driver barely does.
- **Volume is state, not a setting**: no dashboard control,
  `em_config_sections.STATE_KEYS`, read-only on Status.
- **Volume persists controller-side** (`startupVolume`), restored by
  `Server.SeedVolume` on the **first config push per run only**; the
  connect-time `volume_state` is suppressed until seeded or changed locally.
- **Mute is device-sovereign** in `/data/local/etc/echomuse/state.json`,
  restored pre-connect. **The write is synced**: temp, `Sync`, rename, sync
  the directory — rename-only lost mute across a power cut. Unreadable boots
  unmuted. `sendspin/store.go`, `aec/persist.go`, `config/report.go` stay
  unsynced on purpose.

## LED priority system

- Scenes (`em_scenes.py`, `ledScene`). With `led_anim` the device **animates
  locally** (`internal/server/animator.go`). `meter` reads the **voice plane
  before the music mix**; `meter*` → `resolveMeter`, which clamps itself.
  `ttlSec`: 30s listening, 135s spinner (**coupled to `em_tts_audio.fetch`'s 60s
  ×2 — move one, move the other**), `em_scenes.meter_ttl` per response; it is
  the dead-man. A newer spec or `leds` frame replaces atomically (generation
  counter). `listening: true` on listening frames drives the direction overlay.
  Mute red and volume cyan are device-local.
- Outcomes by rhythm, not colour, from `device.last_turn_outcome` (set in
  `em_turn_record.persist_turn` **and `em_turn_record.record_dropped_turn`**, consumed by
  `em_leds.leds_turn_end`); **`no_ha` alone uses colour** (orange), after a 600ms
  listening hold.
- **Start a device-local pulse ONCE per state** (`pulseKind`); phase from
  elapsed time (`pulsePhase`).
- Playback ring clears on `playback_stats` (`device.playback_done`), never a
  wall-clock estimate.
- System LEDs beat the direction arc (`ledMode`); suppressed paints still record
  `baseLEDs`.
  - **Mute does NOT paint the ring. The mic-off button's own red LED is the
    mute indicator** (`setMuteButtonLED`, a GPIO), and the ring stays free
    for Home Assistant and for everything else. Giving the ring up is a
    deliberate trade, asked for and made with the cost stated: a glance at
    the ring no longer tells you the mic is off. The button does, and it is
    the one indicator nothing can overpaint.
    **Upstream paints all twelve LEDs red and suppresses every other paint
    while muted.** The 2026-12-29 sync restored exactly that, shipped it in
    v2.71.0-fx.1, and deleted the comment explaining the trade; it was
    reported from a running device the next day. `suppressPaint` therefore
    takes the volume arc alone — upstream's `linkDown` term exists only to
    let the link pulse through a suppression this fork does not have.
  - **Action and volume buttons are inert while `linkDown`**, gated in `cmd`,
    not the evdev binding. **MUTE stays live** (hardware; inert would hand back
    a live mic).
  - **A 7 s action hold (`PairHoldDuration`) asks to pair, before that gate** (`client.PairHold` →
    `StartPairing`); the closing release is swallowed; the 2-min window closes
    early when the credential files change.
  - **Three link rings, kept three**: orange pulse = no controller; orange
    alternating = refused (`errRefused`), fixed by holding the button; white
    pulse = pending. `held` survives redials.
  - **FireOS 6: the mute LED is Amazon's `amz_privacy`** (gpio444, boots
    unmuted, can enter privacy but never leave). `led/privacy.go` finds it by
    name; `server/privacy.go` reconciles after every press and at boot, always
    to muted. **Never read `power_button_state`** (blocks the console).
  - **Dot 3: the mute button flips a hardware latch** (`gpio-privacy`,
    `state`), reported as ONE `KEY_MUTE` 200 ms after the last change, so two
    quick presses are two flips and one event. **Our mute follows `state`**
    (`server/privacy_latch.go`), never a toggle per event; read at NewServer
    before the mic starts; the periodic check can only ever mute; unreadable
    `state` = an event may mute, never unmute.
  - **Mute ring is device-sovereign**: controller writes recorded, not painted.
  - **Volume arc** holds 2s against animations, not against an action press
    (`CancelVolumeDisplay()`, no repaint); expiry → `paintBaseLEDs`. Physical
    presses only. Mute LED is sysfs gpio444 active-high, not Amazon's gpio445
    (`mute_button.go`).

## Where the serial comes from

`GetSerialNo` (and emOS `init.c`, same order): **`/proc/idme/serial`**, then
`getprop ro.serialno` (FireOS only), then `androidboot.serialno` on the cmdline
(only before Android's init strips it). **idme leads: the cmdline truncates on
FireOS 6's 32-bit kernel and is the only source that can be WRONG** — its use is
logged. **Non-printable ASCII is rejected** (`unknown-device` beats a wrong
key). `emos/init/serialcheck.c` covers both parsers. `/proc/idme` also has
`board_id`, `product_name`, `productid`, `device_type_id`, `alscal`,
`miccal.0`–`6`.

## The emOS console password

`consolePassword` is written to `/data/local/etc/echomuse/console.pw`
(`config.WriteConsolePassword`), never checked; emOS's init enforces it so the
console works without the firmware. Never undo:

- **A POINTER** — empty means "no password" and must reach the device (as
  `DuckDb`).
- **Written only when the content changes** (eMMC wear).
- **From the config handler in `control.go`**, not `OnConfigApplied`.
- **Temp file + rename** — a torn record reads as NO password.

Record `<iterations>:<salt hex>:<hash hex>`, hashed by the controller; design
in `controller/CLAUDE.md`.

## emOS SSH (2026-11-11)

Per Echo, off by default. **init runs it, never the firmware** (`ssh_main`:
accept on 22, tinysshd per connection), so it is the way in when the server
will not start. The firmware writes `config.SSHDir/{enabled,authorized_keys}`
from `sshEnabled`/`sshAuthorizedKeys` (pointers, change-only writes, keys
before the flag) and reports `ssh` on stats from `/proc/net/tcp`, never the
setting. **Ed25519 only, options refused** (`ParseSSHKeys`, vectors shared
with the controller in `config/testdata/ssh_keys.json`). Keys are copied to
`/run/ssh` because tinysshd refuses /data's modes. busybox stays free of
listening daemons. `emos/init/sshcheck.c` covers init's half.

## cgo dependency

SpeexDSP C source (AEC) is vendored in `device/internal/aec/`. **Go's build
cache does not see C files `#include`d from a cgo preamble**: after editing
one, test with `go test -a -count=1`, or a stale build passes. `internal/bindings/mixer` links the device's own `libtinyalsa.so` (see the mixer section for the symbol rule). The compiler Docker image provides the ARM cross-toolchain. If adding new cgo dependencies, they must compile cleanly with the `echomuse-compiler` image against the FireOS 5 sysroot.
