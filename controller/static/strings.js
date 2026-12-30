// Revoice UI strings, and the machinery that picks between them.
//
// A plain classic script rather than part of dashboard.jsx, for two
// reasons. The bundle is already 9,700 lines and this would be the largest
// thing in it without being code. And the LANDING page needs the same
// strings and loads no bundle at all — it is served before dashboard.js
// exists, which is the whole point of it being self-contained.
//
// WHICH LANGUAGE EACH THING IS IN is settled by the repo's CLAUDE.md §6 and
// is not uniform: this file is the UI, so it is both. Issues and PR text
// are English; the changelog a user reads before updating is German.
//
// ── The rules the layout has to keep ──────────────────────────────────
//
// German runs about 30% longer than English, and the failures that causes
// are structural rather than cosmetic:
//
//   - no fixed width on a label, and no `white-space: nowrap` on one. A
//     number column may have both, because numbers do not translate.
//   - `min-width: 0` on every text container inside a flex or grid item,
//     or the item refuses to shrink below its content and pushes the row
//     past the edge of its panel.
//   - `text-wrap: pretty` on anything that is a sentence.
//   - units (dBm, ms, %, dB) are not translated, and numbers and dates go
//     through Intl rather than being formatted by hand.
//
// ── Composed sentences are per language, not per template ─────────────
//
// The fleet page's headline is assembled from counts. "One device is
// listening, one is playing music" and "Ein Gerät hört zu, eines spielt
// Musik" do not share a shape — the verb moves, the second clause drops
// its noun differently, and the number words decline. So the composition
// is a FUNCTION per language (see `sentence` below), never one template
// with holes. A template would be right for one language and subtly wrong
// for the other, which is worse than obviously wrong.

(function (global) {
  'use strict';

  // Number words up to nine, because "3 Geräte sind bereit" in a sentence
  // reads as a readout and the readouts are elsewhere. Above nine the digit
  // wins — reading "zwölf" at a glance costs more than it saves.
  const WORDS = {
    en: ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'],
    de: ['kein', 'ein', 'zwei', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun'],
  };

  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

  const STRINGS = {
    en: {
      // ── Header ──
      settings: 'Settings',
      signOut: 'Sign out',
      controllerVersion: 'Controller',
      reload: 'reload',
      themeToLight: 'Switch to light theme',
      themeToDark: 'Switch to dark theme',
      densityToDense: 'Switch to the dense layout',
      densityToRoomy: 'Switch to the roomy layout',
      language: 'Language',

      // ── Fleet page ──
      online: 'Online',
      inConversation: 'In conversation',
      playing: 'Playing',
      waiting: 'Waiting',
      devices: 'Devices',
      waitingForYou: 'Waiting for you',
      nameAndApprove: 'Name & approve',
      setUpADot: 'Set up an Echo Dot',
      noDevicesYet: 'No devices yet — power on a Revoice device to see it appear here',
      nothingNeedsAttention: 'Nothing needs attention',
      addressUnknown: 'address unknown',
      firstSeen: 'first seen',
      lastKnownAddress: 'Last known address',

      // ── Columns ──
      device: 'Device',
      state: 'State',
      volume: 'Volume',
      latency: 'Latency',
      firmware: 'Firmware',
      roundTrip: 'Control-plane round trip',
      updateAvailable: 'Update available',

      // ── Device states ──
      statePending:   'Pending',
      stateOffline:   'Offline',
      stateMuted:     'Muted',
      stateSpeaking:  'Speaking',
      stateThinking:  'Thinking',
      stateListening: 'Listening',
      statePlaying:   'Playing',
      stateIdle:      'Ready',

      // ── Sidebar ──
      nowPlaying: 'Now playing',
      firmwareSection: 'Firmware',
      checkForUpdates: 'Check for updates',
      checking: 'Checking…',
      deployToAll: 'Deploy to all',
      everyDeviceLatest: 'Every device is on the latest release.',
      noReleaseInfo: 'No release information — the controller could not reach GitHub.',

      // ── Playback ──
      playingNow: 'Playing now',
      source: 'Source',
      level: 'Level',
      ducking: 'Ducking',
      duckingPauses: 'pauses',
      playingNoTrackRow: 'This device is playing; it does not report what.',
      playingNoTrackPanel:
        'This device is playing. Its firmware does not report the track, so '
        + 'there is nothing to name here yet.',

      // ── Approval ──
      unnamedDevice: 'Unnamed device',
      actionRequired: 'Action required',
      approvePrompt: 'Name this device below, then approve it to add it to your fleet.',
      approveHeading: 'What approving does, in the order it happens:',
      approveConfig: 'It receives the fleet configuration.',
      approveSatellite: 'Home Assistant gets a voice satellite and a media player for it.',
      approveEndpoints: 'Its Spotify, AirPlay and Sendspin endpoints become reachable.',
      approveMic: 'Its microphone streams to the controller once it hears the wake word.',

      // ── Landing page ──
      checkingController: 'Checking the controller…',
      readySignIn: 'Ready — sign in',
      firstRunSetup: 'First-run setup',
      apiUnreachable: 'API unreachable',
      signingIn: 'Signing in…',
      creatingAccount: 'Creating account…',
      accountCreated: 'Account created',
      // Sign-in outcomes, by the API's error CODE. The API answers in
      // English, as every log line and code string does; what a person
      // reads is chosen here, so the sentence follows the EN/DE switch on
      // the page they are looking at. authFailed is the fallback for a code
      // this table does not know, which is better than showing the raw one.
      authInvalidCredentials: 'That username and password do not match.',
      authInvalidToken: 'That setup token is not valid.',
      authSetupComplete: 'An account already exists — sign in instead.',
      authInvalidInput: 'Check what you typed and try again.',
      authNoAccess: 'Your account is not allowed to use Revoice.',
      authFailed: 'Sign-in failed. Please try again.',
      signedInViaHa: 'Signed in via Home Assistant',
      setupToken: 'Setup token',
      username: 'Username',
      password: 'Password',
      createAdmin: 'Create admin account',
      signIn: 'Sign in',
      tokenInLogs: 'The setup token is in the controller logs:',
      haDidNotIdentify:
        'Home Assistant did not identify you to this add-on. Reload the panel, '
        + 'or use the setup token from the add-on log.',

      // -- Configuration (DeviceConfigForm) --
      cfgPlayback: 'Playback',
      cfgPlaybackDesc: 'Response audio: Home Assistant TTS → parametric EQ → resample → device speaker. Presets set the faders; drag any fader for a custom curve.',
      cfgSpeechBoost: 'Speech boost',
      cfgSpeechBoostSub: 'presence boost for voice',
      cfgDuckDepth: 'Duck depth',
      cfgAudioHoldoff: 'Audio hold-off',
      cfgSpeakerProtection: 'Speaker protection',
      cfgSpeakerProtectionSub: 'keeps bass the driver can\'t deliver from muddying the midrange — leave on',
      cfgWakeWord: 'Wake word',
      scopeLabel: 'Scope',
      controllerUpdateLabel: 'Controller update',
      cfgEqCustom: '· Custom',
      cfgRingCustomColours: 'Custom colours',
      cfgRingListening: 'Listening',
      cfgRingListeningSub: 'solid ring while recording',
      cfgRingThinking: 'Thinking',
      cfgRingThinkingSub: 'spinner while processing',
      // -- Device window: password field, turns, network, deploy --
      pwSet: 'set',
      pwNotSet: 'not set',
      pwNewPassword: 'new password',
      pwChange: 'Change',
      pwSetPassword: 'Set password',
      pwRemove: 'Remove',
      turnsState: 'State',
      turnsLast50: 'Turns (last 50)',
      turnsSuccess: 'Success',
      turnsMedianReply: 'Median reply',
      turnsNearMisses: 'Near-misses',
      turnsUnderruns: 'Underruns',
      turnsEmpty: 'No voice turns recorded yet — history starts when the device is next used.',
      turnsPlayAudio: 'Play the mic audio for this turn',
      turnsStopAudio: 'Stop',
      turnsDownloadWav: 'Download the WAV',
      netCurrentConnection: 'Current connection',
      netNetwork: 'Network',
      netSignal: 'Signal',
      waitingForDeviceStats: 'waiting for device stats…',
      netVisibleNetworks: 'Visible networks',
      netScanning: 'Scanning…',
      netRescan: 'Rescan',
      netScan: 'Scan',
      netNoNetworks: 'No networks found.',
      netChangeNetwork: 'Change network',
      netChangeBlurb: 'The device applies the change itself and rolls back automatically if the new network doesn\'t work out — including when it connects but can\'t reach this controller (wrong VLAN, isolated guest network). The previous network is only discarded once the device reports back here.',
      netSsid: 'SSID',
      netSsidPlaceholder: 'Network name',
      netPassphrase: 'Passphrase',
      netPassphrasePlaceholder: 'WPA passphrase (blank = open)',
      netHide: 'Hide',
      netShow: 'Show',
      netSwitch: 'Switch…',
      netConfirmSwitch: 'Confirm switch',
      netCancel: 'Cancel',
      netBadChars: 'SSID/passphrase cannot contain " or \\ characters.',
      netBadPassphrase: 'WPA passphrase must be 8–63 characters (leave blank for an open network).',
      netOfflineNotice: 'Device offline — connect it before changing networks.',
      deployTitle: 'Deploy to fleet',
      deployAllCurrent: 'Every connected device is already on this version.',
      deployStarting: 'Starting…',
      deployCancel: 'Cancel',
      deploySkipped: 'skipped',
      deploySkipNotApproved: 'not approved',
      deploySkipAlreadyCurrent: 'already up to date',
      deploySkipInProgress: 'update already running',
      deployNothingToDo: 'Nothing to do.',
      deployAllUpdated: 'All devices updated.',
      deployBackground: 'Updates run in the background — you can close this and reopen it from the header to check progress.',
      deployDone: 'Done',
      deployCloseKeepsRunning: 'Close (keeps running)',
      deployFailed: 'Deploy failed',
      deployStatusUnknown: 'unknown',
      deployStatusUpdated: '✓ updated',
      deployStatusQueued: 'queued',
      deployStatusRebooting: 'rebooting…',
      deployStatusUpdating: 'updating…',
      deployTarget(v) {
        return `Target: ${v} · devices update over WiFi and auto-roll-back on failure`;
      },
      deployAction(v) { return `Deploy ${v}`; },
      // Split in two so the count can stay bold between them. In English the
      // verb comes first, in German the count does — which is exactly why
      // this is two halves and a number rather than one template with a
      // placeholder.
      deployWillUpdatePre: 'Will update ',
      deployWillUpdatePost(n) { return ` device${n === 1 ? '' : 's'}:`; },
      deployFinishedFailed(n) {
        return `Finished — ${n} device${n === 1 ? '' : 's'} failed (see device logs).`;
      },
      // -- Device window --
      devTabStatus: 'Status',
      devTabTurns: 'Turns',
      devTabConfig: 'Config',
      devTabConsole: 'Console',
      devTabUpdates: 'Updates',
      devTabLogs: 'Logs',
      devSaving: 'Saving…',
      devSave: 'Save',
      devCancel: 'Cancel',
      devClickToRename: 'Click to rename',
      wizClose: 'Close',
      wizResetState: 'Reset this device\u2019s Revoice state',
      wizResetStateSub: 'Removes the CA, token, remembered controller and console password this Echo was provisioned with. Use it when a device changes hands and the new controller answers "token mismatch". It keeps emOS, the firmware and the endpoint binaries.',
      wizResetStateGo: 'Clear credentials',
      wizResetDone: 'Cleared. The device dials again within seconds, presents no token, and appears as a pending device on this controller \u2014 approve it there.',
      wizAlreadyEmos: 'This Echo already runs emOS',
      wizAlreadyEmosSub: 'Skip to its serial console to put it on a different network — after a move, or when it changes hands. Nothing is read from the device or written to it, and the USB picker in step 1 would stay empty anyway: emOS has no adbd.',
      wizConsoleOnly: 'Console and WiFi only',
      wizSkippedToConsole: 'Skipping to the console — this device already runs emOS. Nothing has been read from it or written to it.',
      wizWipeFirst: 'Wipe data and cache first',
      wizWipeFirstOn: 'Erases /data and /cache in TWRP: WiFi, settings and anything installed. Cannot be undone.',
      wizWipeFirstOff: 'Off: the device keeps its data.',
      wizConnectConsole: 'Connect Console',
      wizRebootConnectConsole: 'Reboot and Connect Console',
      wizMigrateKeep: 'Migrate to emOS, keep its settings',
      wizKeepRecord: 'Re-provision, keep its record',
      wizThenWipes: 'Then wipes /data and /cache.',
      // -- Provisioning wizard: everything the panel renders --
      wizTitle: 'Provision an Echo',
      wizReqs: 'Chrome or Edge \u00b7 micro-USB data cable \u00b7 unlocked Echo',
      wizRestored: 'Device restored. Unplug it and plug it back in without holding a button, and it starts the software it had before this run.',
      wizUpNext: 'Up next',
      wizWaiting: 'Waiting on the device \u2014 this can take several minutes and is normal.',
      wizWorking: 'Working on this step\u2026',
      wizConnectDevice: 'Connect Device',
      wizConnectTwrp: 'Connect to TWRP',
      wizReconnectDevice: 'Reconnect Device',
      wizRebootAndroid: 'Reboot to Android',
      wizOr: '\u2014 or \u2014',
      wizPickOtherFile: 'SELECT A DIFFERENT FILE',
      wizFlashMagisk: 'Flash Magisk',
      wizInstallLatest: 'Install latest from GitHub',
      wizChecking: 'Checking\u2026',
      wizCheckRelease: 'Check for newer release',
      wizLatestOnGithub: 'Latest on GitHub:',
      wizPickOtherBuild: 'SELECT A DIFFERENT BUILD (ARMv7)',
      wizOwnBinary: 'CUSTOM REVOICE SERVER BINARY (ARMv7)',
      wizInstallCustom: 'Install Custom Build',
      wizBuildLatestEmos: 'Build with the latest emOS release',
      wizPickOtherInit: 'SELECT A DIFFERENT INIT',
      wizOwnInit: 'YOUR OWN INIT BINARY (AARCH64, STATIC)',
      wizBuildThisInit: 'Build with this init',
      wizFlashEmos: 'Flash emOS',
      wizFlashNote(target) {
        return `Writes the built image to ${target}. Your escrowed image `
             + 'restores it in about ten seconds and leaves /data alone.';
      },
      wizRestoreNote(target, md5) {
        return `Put ${target} back to the image escrowed at step 3${md5}. `
             + 'Verified against the partition afterwards, and /data is '
             + 'untouched \u2014 everything installed stays.';
      },
      wizNoEscrow(file) {
        return `This session has no escrowed image \u2014 choose the ${file} `
             + 'downloaded at step 3.';
      },
      wizRestoreBoot: 'Restore escrowed boot image',
      wizBootPartition: 'the boot partition',
      wizWhatYouDo: 'What you do',
      wizBoot1: '1. Click the button. The Echo reboots into emOS.',
      wizBoot2a: '2. Pick ',
      wizBoot2b: ' when the browser asks for a serial port. It appears once the ring starts filling.',
      wizBootCable: 'Keep the cable in: it powers the Echo.',
      wizTheRing: 'The ring',
      wizRingArc: 'Blue arc growing',
      wizRingArcD: 'booting.',
      wizRingTwo: 'Two blue segments throbbing at the bottom',
      wizRingTwoD: 'booted, waiting for WiFi (next step). They turn red after two minutes without WiFi. That is normal here: carry on.',
      wizRingFull: 'Filling to the top, then white',
      wizRingFullD: 'on the network. Done.',
      wizRingAmber: 'Solid amber',
      wizRingAmberD: 'restoring its last good image. Leave it.',
      wizRingRed: 'One red segment partway round, not moving',
      wizRingRedD: 'a boot stage failed. Recoverable, below.',
      wizRingOrbit: 'One segment orbiting a full blue ring for over a minute',
      wizRingOrbitD: 'emOS never started. Needs you, below.',
      wizOnlyTwo: 'Only two of those need you',
      wizOnlyTwoRed: 'one red segment partway round, not moving',
      wizOnlyTwoOr: ', or ',
      wizOnlyTwoOrbit: 'one segment orbiting a full blue ring for more than a minute',
      wizOnlyTwoRest: '. Anything else means emOS is still starting, so leave it to finish; power cycling a recoverable Echo is what turns it into a case-opening job. ',
      wizRecoverDiscordA: 'For either of the two, leave it plugged in and ask on our ',
      wizRecoverDiscordB: '.',
      wizRecoverDotA: 'For either of the two, on an Echo Dot 2nd gen: unplug it, hold ',
      wizRecoverDotB: ' after firebreak\u2019s default unlock or ',
      wizRecoverDotC: ' after ',
      wizRecoverDotD: ', and plug it back in with the button held until the ring changes. Reconnect here and use ',
      wizRecoverDotE: '. About ten seconds, and /data is untouched.',
      wizWritingBoot: 'Writing the boot partition. Keep the cable in: this step can\u2019t be cancelled.',
      wizCancelStep: 'Cancel step',
      wizStepFailed: 'This step failed',
      wizRetry: 'Retry',
      wizReconnect: 'Reconnect',
      wizDownloadDiag: 'Download diagnostics',
      wizDeleteFromController(id) { return `Delete "${id}" from controller`; },
      wizProvisioningDone: 'Provisioning complete. The device has rebooted and will appear in the dashboard as a pending device within ~30s.',
      wizDoneBtn: 'Done',
      wizOutput: 'Output',
      wizOutputLines(n) { return ` \u2014 ${n} lines`; },
      wizCopyLog: 'Copy log',
      wizNoOutput: '\u2014 no output yet \u2014',
      // -- Timers: the sound a finished timer rings with --
      cfgTimers: 'Timers',
      cfgTimersDesc: 'The sound a finished timer rings with. The shipped one is Home Assistant Voice PE\u2019s, so an Echo sounds like the hardware people already know. Upload your own to replace it \u2014 it is converted once on the way in, and a file that has since been deleted falls back to the shipped sound rather than ringing silently.',
      cfgTimerSound: 'Alarm sound',
      cfgTimerSoundShipped: 'Shipped sound (Home Assistant Voice PE)',
      cfgTimerSoundUpload: 'Upload a sound',
      cfgTimerSoundPlay: 'Play',
      cfgTimerSoundStop: 'Stop',
      cfgTimerSoundDelete: 'Delete',
      cfgTimerSoundMissing: 'chosen file is gone \u2014 ringing with the shipped sound',
      cfgTimerSoundHint(minS, maxS) {
        return `${minS}\u2013${maxS} s. Longer than that and the 0.6 s gap between bursts disappears into it.`;
      },
      cfgTimerSoundDeleteAsk(name) { return `Delete the alarm sound "${name}"?`; },
      cfgTimerSoundOnEcho(label) { return `Play on ${label}`; },
      cfgTimerSoundOnEchoBusy: 'Playing\u2026',
      cfgTimerSoundOnEchoHint:
        'Plays the selected sound on the Echo itself, at its volume, in its '
        + 'room \u2014 the one question the browser cannot answer.',
      cfgTimerSoundOnEchoFleet:
        'Open a device\u2019s own settings to hear the sound on that Echo.',
      cfgTimerSoundOnEchoOffline:
        'That Echo is not connected, so it cannot play anything.',
      cfgTimerSoundOnEchoDone: 'Played.',
      cfgTimerSoundOnEchoCut: 'Cut short \u2014 something else took the speaker.',
      cfgTimerSoundOnEchoFailed: 'The Echo could not play it.',
      cfgTimerSoundOnEchoAdmin: 'Only an admin can play a sound on an Echo.',
      dlgCancel: 'Cancel',
      dlgConfirm: 'Continue',
      dlgClose: 'Close',
      apiBadBody(status, statusText) {
        return `The controller answered ${status}${statusText ? ' ' + statusText : ''}`
             + ' with no readable body.';
      },
      apiBadStatus(status) { return `The controller answered ${status}.`; },
      // -- Provisioning wizard: the step tables (both flows) --
      // Resolved through getters at RENDER time, never at module scope: the
      // tables are module-level consts and the language toggle moves under
      // them.
      wsConnectDevice: 'Connect Device',
      wsConnectDeviceFireos: 'Connect the Echo Dot via USB. Device should be on and booted into Android. Appears as "AEOBC" in the USB picker. Already running emOS? It has no adbd, so the picker stays empty \u2014 run /init recovery from its console first, then connect here.',
      wsConnectDeviceEmos: 'Connect the Echo via USB. It can be booted into Android or already in TWRP. Appears as "AEOBC" or "AEORD" (Android) or "Echo" (TWRP) in the USB picker. Already running emOS? It has no adbd, so the picker stays empty \u2014 run /init recovery from its console first, then connect here.',
      wsConnectTwrp: 'Connect to TWRP',
      wsConnectTwrpFireos: 'Wait for TWRP recovery to appear, then reconnect. Appears as "Echo" in the USB picker.',
      wsConnectTwrpEmos: 'Wait for the device to reach TWRP, then reconnect \u2014 it appears as "Echo" in the USB picker. Everything after this happens there.',
      wsPatchBoot: 'Patch Boot Image',
      wsPatchBootD: 'Apply SELinux permissive patch and add init.rc service entries.',
      wsInstallMagisk: 'Install Magisk',
      wsInstallMagiskD: 'Flash Magisk 17.3 for persistent root access.',
      wsPreseedDb: 'Pre-seed Root DB',
      wsPreseedDbD: 'Grant root to ADB shell without a screen prompt.',
      wsReboot: 'Reboot to Android',
      wsRebootD: 'Reboot device to Android.',
      wsReconnect: 'Reconnect',
      wsReconnectD: 'Re-connect ADB as soon as the device appears as "AEOBC" in the USB picker \u2014 no need to wait for it to finish booting, the next step does that.',
      wsVerifyRoot: 'Verify Root',
      wsVerifyRootD: 'Confirm Magisk root is working.',
      wsDisableAlexa: 'Disable Alexa',
      wsDisableAlexaD: 'Silence the Amazon setup assistant and disable the Alexa voice pipeline, before the device ever reaches WiFi.',
      wsDebloat: 'Debloat',
      wsDebloatD: 'Hide non-essential Amazon packages and stop background daemons (~130MB RAM freed).',
      wsWifi: 'Configure WiFi',
      wsWifiFireos: 'Connect the device to your local WiFi network.',
      wsWifiEmos: 'Scan and join a network using the device\u2019s own radio, then wait for it to register with the controller.',
      wsInstallEm: 'Install Revoice',
      wsInstallEmFireos: 'Push server binary and startup script to device.',
      wsInstallEmEmos: 'Push the server binary, startup script and TLS credentials to /data, which survives the boot-partition write.',
      wsInstallOww: 'Wake Word Assets',
      wsInstallOwwD: 'Push the ONNX runtime and wake models (~15MB) used for on-device wake word detection.',
      wsEscrowBoot: 'Escrow Boot Image',
      wsEscrowBootD: 'Read the stock boot partition off the device and keep a copy. This one file is both the build input and your backup if we need to roll back.',
      wsBuildEmos: 'Build emOS',
      wsBuildEmosD: 'The controller repacks your own escrowed image with the emOS init, reusing your kernel and device trees.',
      wsFlashVerify: 'Flash and Verify',
      wsFlashVerifyD: 'Write the built image to the boot partition and read it back to confirm it landed.',
      wsRebootWatch: 'Reboot and Watch',
      wsRebootWatchD: 'Reboot into emOS and follow the first boot over the USB serial console while the ring fills.',
      devLastSeenSuffix: '(last seen)',
      devUnknownVersion: 'unknown',
      devUpdateAvailable: 'Update available',
      // -- emOS (the base under the firmware), Updates tab --
      emosIntro: 'emOS is the system underneath the firmware. It is updated '
        + 'separately and does not appear in the firmware check above, because '
        + 'the two use different release namespaces on purpose.',
      emosInstalled: 'Installed',
      emosChecking: 'Asking the device…',
      emosUnreachable: 'Could not read this device\u2019s emOS state. That is not '
        + 'the same as being up to date — reopen the tab to try again.',
      emosLatest: 'Latest',
      emosUnknown: 'unknown',
      emosCurrentNote: 'This device is on the newest emOS.',
      emosBehindNote: 'A newer emOS is available.',
      emosCannotTell: 'Cannot tell whether this is current — one of the two '
        + 'versions could not be read. This is not the same as being up to date.',
      emosReflash: 'Update emOS',
      emosReflashing: 'Running…',
      emosNotOffered: 'Not available:',
      emosFreePrefix: 'free on /data:',
      emosRollbackYes: 'Rollback image present.',
      emosRollbackNo: 'No rollback image.',
      diagTitle: 'Diagnosis',
      diag_ok: 'Names resolve and the receivers are listening.',
      diag_not_asked: 'Nothing was measured — the device did not answer.',
      diag_dns_no_socket: 'This device cannot resolve names at all: emOS is '
        + 'not answering the resolver socket. Every local service that needs '
        + 'the internet fails here, Spotify Connect first. An emOS below '
        + '0.6.0 is the usual reason.',
      diag_dns_unresolved: 'The resolver is running and the lookup still '
        + 'failed. That is the resolver, not the network — the controller was '
        + 'reached over the same link.',
      diagDnsVia: 'measured through',
      diagDnsOld: 'the older call Amazon\'s tools use — an emOS below '
        + '0.7.0-fx.1 never answered it, whatever its resolver was doing',
      diag_dns_unknown: 'Whether names resolve could not be measured.',
      diag_endpoints_silent: 'Names resolve, but neither receiver is '
        + 'listening — so nothing can find this device to play to it.',
      diag_ap2_not_installed: 'AirPlay 2 is switched on and its binary is '
        + 'not on this device, so it is serving classic AirPlay. Install '
        + 'shairport-sync-ap2 and nqptp under Streaming endpoints.',
      diag_ap2_without_clock: 'AirPlay 2 is installed without its clock '
        + 'daemon, so it serves classic AirPlay only. Install nqptp under '
        + 'Streaming endpoints.',
      diag_ap2_clock_not_running: 'AirPlay 2 is installed and its clock '
        + 'daemon is not running, so playback will not stay in sync.',
      diagDns: 'Name resolution',
      diagDns_ok: 'works',
      diagDns_no_socket: 'no resolver socket',
      diagDns_unresolved: 'lookup failed',
      diagDns_no_tool: 'could not test',
      diagDns_unknown: 'unknown',
      diagPorts: 'Listening',
      diagNone: 'none',
      diagClockOk: 'clock running',
      diagClockStopped: 'clock NOT running',
      diagClockMissing: 'no clock daemon',
      diagClockUnknown: 'clock not measured',
      diagAp2Idle: 'AirPlay 2 is installed and was not selected',
      diagPowerSave: 'WiFi power save',
      diagPowerSave_off: 'off',
      diagPowerSave_refused: 'the driver refused to turn it off',
      diagPowerSave_no_tool: 'no iwpriv here — left at the driver default',
      diagPowerSave_unknown: 'emOS said something unrecognised',
      diagPowerSaveSilent: 'not stated — an emOS below 0.10.0-fx.1, or FireOS, '
        + 'where Android owns it',
      emosWarning: 'This writes the boot partition. The controller rebuilds '
        + 'the image from THIS device — your own kernel, only the emOS part '
        + 'replaced — verifies it by checksum before and after writing, and '
        + 'does not reboot if the read-back disagrees. If the new system '
        + 'cannot reach the network, emOS restores the previous image by '
        + 'itself after three boots.',
      emosConfirm(from_, to) {
        return `Write emOS ${to} to this device?\n\nIt is on ${from_} now.\n\n`
          + 'This rewrites the boot partition and reboots the device. It is '
          + 'verified before and after the write, and emOS restores the '
          + 'previous image by itself if the new one cannot reach the '
          + 'network — but a boot partition is the one thing on this device '
          + 'with no second slot.\n\nThe device will be away for a few minutes.';
      },
      diagAirplay(running, clock, note) {
        // What is RUNNING, never what is on disk — reading one as the other
        // is #338. The product names are not translated; the verb is.
        const what = running === 'ap2' ? 'AirPlay 2 running'
          : running === 'classic' ? 'AirPlay running'
          : running === 'none' ? 'no receiver running'
          : 'could not tell what is running';
        return `AirPlay: ${what} (${clock})${note ? ' — ' + note : ''}`;
      },
      emosStarted: 'Started. It takes a few minutes and the device reboots at '
        + 'the end — watch the device log for each step.',
      emosFailed: 'Could not start the emOS update',
      devDeleteDevice: 'Delete device',
      devDeleteAsk: 'Delete?',
      devDeleteConfirm: 'Confirm',
      devClose: 'Close',
      devPendingHeading: 'New Device — Pending Approval',
      devRowSerial: 'Serial',
      devRowIp: 'IP',
      devRowFirstSeen: 'First seen',
      devLabel: 'Label',
      devLabelPlaceholder: 'e.g. Kitchen',
      devApproving: 'Approving…',
      devApproveAction: 'Approve & Add to Fleet',
      devApproveNeedsLabel: 'Enter a label above to continue.',
      devPanelDevice: 'Device',
      devRowFirmware: 'Firmware',
      devRowWifiNetwork: 'WiFi network',
      devRowVoiceAssistant: 'Voice assistant',
      devVaNoServer: 'No satellite server',
      devRowStatus: 'Status',
      devOnline: 'Online',
      devRowVolume: 'Volume',
      devRowLink: 'Link',
      devRowFlashWear: 'Flash wear',
      devRowLastBoot: 'Last boot',
      devLinkRefused: 'Refused',
      devLinkRefusedHint: 'Remove this Echo and approve it again to pair it.',
      devPairWants: 'Wants to pair. Approve only if you just held its button.',
      devPairCannotAsk: 'Not paired. Its firmware cannot ask, so pair it from here.',
      devPairing: 'Pairing…',
      devApprovePairing: 'Approve pairing',
      devPair: 'Pair',
      devLinkTls: 'wss (TLS)',
      devLinkPlain: 'plain ws',
      devRowConfig: 'Config',
      devConfigFleet: 'Fleet',
      devSecuring: 'Securing…',
      devSecureLink: 'Secure link',
      devChecking: 'Checking…',
      devInboundReachability: 'Inbound reachability',
      devScanning: 'Scanning…',
      devNetworkVisibility: 'Network visibility',
      devSpotifyConnect: 'Spotify Connect',
      devAirplay: 'AirPlay',
      devPortClosed: 'Advertised, but the controller cannot open a connection to it. Spotify Connect and AirPlay both need your phone to reach the device, so nothing can use this endpoint.',
      devPanelResources: 'Resources',
      devStatStorage: 'Storage',
      devStatLatency: 'Latency',
      devStatTemp: 'Temp',
      devPanelBleProxy: 'Bluetooth proxy',
      devBleStreaming: 'Streaming to HA',
      devBleConnectedNotSub: 'HA connected (not subscribed)',
      devBleWaiting: 'Waiting for HA',
      devBlePortDown: 'Port down (device offline)',
      devBleRowScanner: 'Scanner',
      devBleScanning: 'Scanning',
      devBleStopped: 'Stopped',
      devBleRowAdverts: 'Adverts seen',
      devBleRowNearby: 'Nearby devices (5 min)',
      devBleRowAddress: 'BT address',
      devBleRowHa: 'Home Assistant',
      devBleRowForwarded: 'Forwarded to HA',
      devBleRowPort: 'ESPHome port',
      devBleRowErrors: 'HCI errors / restarts',
      devPanelAudioEndpoints: 'Audio endpoints',
      devRevertAllToFleet: 'Revert all to fleet',
      devFollowingFleet: 'Following fleet config',
      devScopeHint: 'Switch any section below to Device to customise just that part',
      devPushing: 'Pushing…',
      devPushConfig: 'Push config',
      devConsoleOffline: 'Device offline — console unavailable',
      // The device window's composed lines. Functions rather than templates,
      // because the pieces sit in a different order in each language and a
      // placeholder cannot move.
      devNameHint(label) {
        return `Names the device everywhere — the dashboard, and \u201c${label} Voice Assistant\u201d in Home Assistant.`;
      },
      devVaHaConnected(at) { return `HA connected${at}`; },
      devVaWaiting(at)     { return `Waiting for HA${at}`; },
      devVaPortDown(at)    { return `Port down${at}`; },
      devVaPort(p)         { return ` \u00b7 port ${p}`; },
      devOfflineSince(ago) { return `Offline \u00b7 last seen ${ago}`; },
      devConfigOverride(n, total) { return `Local override (${n} of ${total})`; },
      devOverridingList(list) {
        return `Overriding: ${list} \u2014 everything else tracks the fleet`;
      },
      devOtherHostsAnswered(n) {
        return `(${n} other host${n === 1 ? '' : 's'} answered)`;
      },
      cfgCustomModel: '+ Custom model',
      cfgCustomModelSub: 'upload .onnx (oww_forge)',
      cfgSensitivity: 'Sensitivity',
      cfgSensitivitySub: 'wake confidence needed — raise it if ordinary speech wakes the Echo',
      cfgSensitivityLow: 'Precise',
      cfgSensitivityHigh: 'Eager',
      cfgWakeWordDesc: 'openwakeword scores the continuous mic stream on the controller. Sensitivity sets the detection threshold — attempts that score close but miss are counted as near-misses (Status tab).',
      cfgDeleteModel: 'Delete model',
      cfgSpeexDenoise: 'Speex denoise',
      cfgSpeexDenoiseSub: 'cleans audio before scoring — try in noisy rooms',
      cfgBargeIn: 'Barge-in',
      cfgBargeInSub: 'wake word interrupts playback — enable AEC first',
      cfgBargeThreshold: 'Barge threshold',
      cfgBargeThresholdSub: 'wake confidence needed during playback — raise it if a response cuts itself short',
      cfgArbitrationWindow: 'Arbitration window',
      cfgArbitrationWindowSub: 'ms that the first Echo to hear you silences the others — no added delay; 0 disables',
      cfgWakeDetection: 'Wake word detection',
      cfgMicrophones: 'Microphones',
      cfgMicrophonesDesc: 'Capture from the 7-mic array. Presets steer which perimeter mic is used during voice turns — wake-word listening always uses the centre mic. Gain here is the only gain in the wake path: it sets the level everything downstream hears.',
      cfgMicpga: 'MICPGA',
      cfgMicpgaSub: 'analog gain, before the ADC',
      cfgDigitalGain: 'Digital gain',
      cfgDigitalGainSub: 'ADC digital gain — affects wake + turns',
      cfgMicGain: 'Mic gain',
      cfgMicGainSub: 'fixed gain on the 24-bit capture, pre-16-bit stream',
      cfgBeamAngle: 'Beam angle',
      cfgBeamAngleSub: '-1 = auto (onset-ratio selection)',
      cfgBeamforming: 'Beamforming',
      cfgBeamformingSub: 'perimeter mic lock during turns',
      cfgAec: 'Echo cancel (AEC)',
      cfgAecSub: 'subtracts the device\'s own playback — wake + turns',
      cfgNoiseSuppression: 'Noise suppression',
      cfgNoiseSuppressionSub: 'DTLN denoise on speech-to-text audio only — helps fans/hum, not TV speech',
      cfgAecDelay: 'AEC delay',
      cfgAecTail: 'AEC tail',
      cfgAecTailSub: 'filter length — residual delay error + room reverb',
      cfgAecTailHw: 'fixed at 64ms — this device has a hardware echo reference',
      cfgWakeClips: 'Save wake-word samples',
      cfgWakeClipsSub: 'saves clips for review in Activity',
      cfgWakeClipsOff: 'only works with wake word detection On the controller',
      cfgWakeClipScore: 'Minimum sample score',
      cfgWakeClipScoreSub: 'lower catches more near-misses, but more ordinary speech too',
      cfgWakeSound: 'Wake sound',
      cfgWakeSoundSub: 'a short rising tone when the Echo hears the wake word',
      cfgNoWakeCue: 'needs newer firmware on this Echo',
      cfgWakeSoundLevel: 'Wake sound level',
      cfgLevelQuiet: 'Quiet',
      cfgLevelMedium: 'Medium',
      cfgLevelLoud: 'Loud',
      cfgEchoReference: 'Echo reference',
      cfgSaveUtterances: 'Save utterances',
      cfgSaveUtterancesSub: 'keeps the last 10 turns\' mic audio on the server — play or download from Activity',
      cfgRing: 'Ring',
      cfgRingDesc: 'Colours for the LED ring during conversations — the solid listening ring and the thinking spinner. The red mute ring and cyan volume arc never change; red always means the mics are off.',
      cfgDecay: 'Decay',
      cfgDecaySub: 'how fast it falls — higher tracks individual syllables',
      cfgAttack: 'Attack',
      cfgAttackSub: 'how fast it rises on a peak',
      cfgGamma: 'Gamma',
      cfgGammaSub: 'contrast — higher makes the swing more visible',
      cfgFloor: 'Floor',
      cfgFloorSub: 'brightness during silence; 0 = fully dark between words',
      cfgReference: 'Reference',
      cfgReferenceSub: 'speaker level mapped to full brightness — lower = more sensitive',
      cfgCurve: 'Curve',
      cfgCurveSub: 'below 1 lifts quiet consonants into view',
      cfgAdvanced: 'Advanced',
      cfgAdvancedDesc: 'Everything here affects only bounded button-press turns — except the action button setting, which decides whether a tap starts one at all. Wake-word turns stream continuously — Home Assistant\'s VAD endpoints them, and the controller closes accidental wakes after 5s of silence relative to the room\'s measured noise floor — so none of these settings touch the wake path.',
      cfgTapSendsEvent: 'Tap sends an event',
      cfgMultiTapWindow: 'Multi-tap window',
      cfgMultiTapWindowSub: '0 = off. Coalesces quick taps into double/triple, at the cost of delaying every tap by this much. Needs \'Tap sends an event\'',
      cfgConsolePassword: 'Console password',
      cfgConsoleIdleTimeout: 'Console idle timeout',
      cfgAgc: 'Auto gain (AGC)',
      cfgAgcSub: 'levels button-turn speech; never the wake stream',
      cfgThreshold: 'Threshold',
      cfgThresholdSub: 'RMS above this = speech (pre-gain units)',
      cfgSpeechGate: 'Speech gate',
      cfgSpeechGateSub: 'speech needed to open',
      cfgSilenceGate: 'Silence gate',
      cfgSilenceGateSub: 'silence needed to close',
      cfgBluetooth: 'Bluetooth',
      cfgBluetoothDesc: 'Turns the device into a Home Assistant Bluetooth proxy: it passively listens for BLE advertisements (presence beacons, temperature sensors) and forwards them to HA as a separate ESPHome device — independent of the voice assistant. Enabling permanently switches the Dot\'s Bluetooth chip away from Android\'s stack (Bluetooth speaker pairing, never used by Revoice, stops being possible).',
      cfgBluetoothProxy: 'Bluetooth proxy',
      cfgBluetoothProxySub: 'passive BLE scan → HA (Bermuda, BLE sensors)',
      cfgBluetoothConnect: 'Allow connections',
      cfgBluetoothConnectSub: 'the proxy goes offline in HA until you enter its key',
      cfgBluetoothConnectNeedsFw: 'needs newer firmware on this Echo',
      cfgStreaming: 'Streaming',
      cfgStreamingDesc: 'Protocols the Echo speaks for itself, with no controller in the path. Music reaches the speaker straight from the source, so it keeps playing through a controller restart — and it is mixed with voice on the device, so a spoken question ducks it rather than stopping it. A voice request through Home Assistant always wins: the Echo leaves the group and plays what it was asked for, and does not rejoin by itself.',
      cfgSpotifyName: 'Spotify name',
      cfgAirplayName: 'AirPlay name',
      cfgSendspin: 'Sendspin',
      cfgSpotifyConnect: 'Spotify Connect',
      cfgAirplay: 'AirPlay',
      cfgAirplayVolume: 'AirPlay volume moves this Echo',
      cfgAirplayVolumeSub: 'the slider on a phone sets the Echo\'s own volume and flashes the ring, instead of being turned down inside the AirPlay receiver where nothing else can see it. Note this Echo has ONE volume: turn AirPlay down and the assistant\'s next answer is quieter too. Takes effect when AirPlay next starts',
      cfgSpotifyVolume: 'Spotify volume moves this Echo',
      cfgSpotifyVolumeSub: 'the slider in the Spotify app sets the Echo\'s own volume and flashes the ring, instead of being turned down inside librespot where nothing else can see it. Note this Echo has ONE volume: turn Spotify down and the assistant\'s next answer is quieter too. Takes effect when Spotify Connect next starts',

      // -- Configuration, capability reasons --
      cfgActionButton: 'Action button',
      cfgBothCompare: 'Both (compare)',
      cfgDeleteFailed: 'Delete failed',
      cfgUploadFailed: 'Model upload failed',
      cfgTurnProcessing: 'Turn processing',
      cfgControllerAddress: 'Controller address',
      cfgEndpointsScoped: 'set for the whole fleet on the fleet Config tab',
      cfgEndpointsSub: 'for Echos that cannot find this controller by mDNS — a VLAN or a tunnel. Tried in order, then mDNS. Written to connected Echos on save, the rest when they reconnect; used from the next reconnect. Needs firmware v2.16.0 or later.',
      cfgEndpointsNone: 'none — mDNS only',
      cfgEndpointHost: 'IP or hostname',
      cfgEndpointPort: 'port',
      cfgEndpointTlsPort: 'TLS port',
      cfgEndpointTlsPortTitle: 'TLS port (0 = plain)',
      cfgStreamReply: 'Speak while the reply is written',
      cfgStreamReplySub: 'faster with a quick model; a slow one may pause',
      linkNow: 'now',
      cfgUsbConsole: 'USB console',
      cfgMissingFile: 'missing file',
      cfgNotInstalled: 'not installed',
      cfgPerDevice: 'per device',
      cfgNoAirplayRx: 'needs newer firmware on this Echo — it has no AirPlay receiver',
      cfgNoSendspin: 'needs newer firmware on this Echo — it has no Sendspin client',
      cfgNoSpotify: 'needs newer firmware on this Echo — it has no Spotify endpoint',
      cfgNoTapEvent: 'needs newer firmware on this Echo — it has no action-button event for a tap to fire',
      cfgNoOnDevice: 'needs newer firmware on this Echo — the controller listens for now',
      cfgNoHwRef: 'needs newer firmware on this Echo — the software tap is the only source it has',
      cfgFireosFleet: 'every device in this fleet runs FireOS, which uses adb for USB access — this setting would do nothing',
      cfgRefAuto: 'detects the hardware loopback, falls back to the software tap',
      cfgRefHwNote: 'not used — this device has a hardware echo reference',
      cfgRefHw: 'pinned to the playback loopback in the mic capture — no delay to compensate, but a board without one cancels nothing',
      cfgRefSw: 'pinned to the tap at the speaker write — uses the AEC delay above, and re-converges after every volume change',
      cfgAecDelaySub: 'playback write-to-ear latency compensation',
      cfgOnDeviceOn: 'the Echo decides — no network hop before it hears you, and it keeps working through a controller restart. The controller still scores alongside it, so Turns shows whether they agreed',
      cfgOnDeviceShadow: 'the Echo scores alongside the controller and reports what it would have heard, without acting on it — compare in Turns before trusting it',
      cfgSpotifySub: 'the Echo appears in the Spotify app as a speaker and plays from it directly, with no Home Assistant in the path',
      cfgAirplaySub: 'the Echo appears in the AirPlay list and plays from a phone or Mac directly',
      devAirplayFlavour: 'AirPlay version',
      devAirplayClassic: 'classic AirPlay',
      devAirplayFlavourPending: 'the setting asks for the other one; it takes effect when the receiver next restarts',
      devAirplayUnknownFlavour: 'the installed receiver would not say which it is',
      devAirplay2Ok: 'AirPlay 2 — clock running',
      devAirplay2ClockDown: 'AirPlay 2 — CLOCK NOT RUNNING, audio will not synchronise. Start attempts',
      devAirplay2NoClock: 'AirPlay 2 — no clock daemon, audio will not synchronise',
      devAirplay2ClockUnknown: 'AirPlay 2 — clock state unknown, no report yet',
      devAirplay2RxDown: 'AirPlay 2 selected — the receiver itself is not running',
      devAirplay2RxDownNoClock: 'AirPlay 2 selected — no clock daemon, and the receiver itself is not running',
      cfgAirplay2: 'Use AirPlay 2',
      cfgAirplay2Sub: 'about half a second of latency instead of about two, inclusion in the Home app, and synchronisation with other AirPlay 2 speakers. A second receiver binary — switching back costs nothing. Never yet run on real hardware',
      cfgNoAirplay2: 'needs newer firmware on this Echo — it can only run the classic receiver',
      cfgAirplay2Coming: 'the receiver is not on this Echo yet — turning this on is what fetches it. Classic AirPlay keeps working until it lands',
      cfgAirplay2NeedsAirplay: 'turn AirPlay on first — this only chooses which receiver it runs',
      cfgAirplay2FireOS: 'not possible under FireOS: every AirPlay 2 session opens ports chosen at runtime, which FireOS blocks, so the session connects and stays silent. Needs emOS',
      cfgNameScoped: 'set per device — two Echos announcing the same name make the picker useless',
      cfgAirplayNameSub: 'what THIS Echo is called in the AirPlay list. Blank uses the device label',
      cfgSpotifyNameSub: 'what THIS Echo is called in the Spotify app. Blank uses the device label',
      cfgTapEventSub: 'tap fires the HA action-button event instead of starting a turn — hold still fires \'long\'; the button can no longer cancel a response. A tap is easy to trigger by accident and the button is unauthenticated — bind destructive automations to \'long\' instead',
      cfgConsolePasswordSub: 'prompts before the USB serial console hands over a root shell. Applies to emOS devices only — FireOS uses adb. Fleet-wide, and pushed straight to every connected device on save; one that is offline picks it up when it reconnects. Forgetting it costs a reflash, not a device.',
      cfgConsoleTimeoutSub: 'minutes of no typing before the USB console logs out, 0-90. 0 = never. A long command is not interrupted — only an idle prompt.',
      cfgSendspinSub: 'join Music Assistant groups directly — synchronised multi-room, no controller hop. The Echo appears as a speaker in Music Assistant once enabled',

      // -- Configuration, remaining prose --
      cfgDuckDepthSub: 'how far music drops under a voice response — it keeps playing instead of pausing',
      cfgNoMix: 'needs firmware that mixes music and voice (v2.10.0+)',
      cfgHoldoffSub: 'how long the HA "Audio" sensor stays on after the last sound — bridges the gap between an answer and the announcement after it, so an amplifier automated on it does not switch input back and forth',
      cfgNoAudioState: 'needs firmware that reports what its music plane is playing',
      cfgRefDetected: 'detected: using the hardware loopback on this Echo',
      cfgOwwControllerOnly: 'the controller listens; the Echo just streams audio',
      cfgVolumeNote: 'Volume is remembered per device and restored after a reboot. Change it from Home Assistant or the device buttons; the current level is shown on the Status tab.',
      cfgBassGuardNote: 'The speaker cannot reproduce the lowest frequencies, and feeding them to it costs cone movement that muddies everything above. Removing them is what keeps the midrange clean. The change is subtle by design and there is no reason to turn it off.',
      cfgJackBypass: 'Bypass protection on the jack',
      cfgJackBypassSub: 'off while something is plugged in — for an amplifier or powered speakers',
      cfgNoJackBypass: 'needs firmware that shapes its own audio and a device that detects the jack',
      cfgJackBypassNote: 'Speaker protection is voiced for the small driver inside the Echo, and it removes almost everything below 160 Hz: 28 dB at 31.5 Hz, 19 dB at 63 Hz. With a plug in the jack that driver is out of the signal path, so on a real amplifier the protection is only a filter, and the result sounds like midrange with no depth. Off by default, because it has not been confirmed on hardware that the internal driver is really silenced with a plug in — if it is not, this sends unfiltered bass to it. Turn it on with the external speakers switched off first and listen to the Echo itself: if you hear bass from it, switch this back off.',
      cfgOwwRuntimeNote: 'Needs the wake word runtime installed on this Echo (Updates tab) — costs ~0.4 of a core while it runs.',
      cfgRingMeterNote: 'While a response plays, the ring throbs with the live speaker level. These shape how hard it throbs — the device renders it locally, so changes apply on the next response with no restart. Defaults are tuned for speech; raise Decay and Gamma for a punchier ring, lower them for a calmer one.',
      cfgLibrespotMissing: 'librespot is not installed on this Echo',
      cfgShairportMissing: 'shairport-sync is not installed on this Echo',

      // -- Settings shell --
      settingsTabConfig: 'Config',
      settingsTabUsers: 'Users',
      settingsTabAccount: 'Account',
      settingsTabSupport: 'Support',
      settingsTabSystem: 'System',
      saving: 'Saving…',
      save: 'Save',
      saveWindow: 'Save window',
      savePushFleet: 'Save & push to fleet',
      revert: 'Revert',
      loading: 'Loading…',
      cfgAddEndpoint: 'Add address',
      sysIntro: 'Settings for this controller. Nothing here is pushed to a device.',
      sysUpdates: 'Updates',
      sysCheckGithub: 'Check GitHub for updates',
      sysHowOften: 'How often',
      sysHours: 'hours',
      sysHowOftenSub: 'How long the controller waits between polls. Firmware, emOS and controller releases are all read in one request.',
      sysChecksOff: 'The controller makes no background connection to GitHub, and no release information is shown. "Check now" on a device\'s Updates tab still works.',
      sysDevices: 'Devices',
      sysApproval: 'New device approval',
      sysApprovalSub: 'Strict holds an unknown device as pending until you approve it. Auto approves anything that connects.',
      sysApproveByHand: 'Approve by hand',
      sysApproveAuto: 'Approve automatically',
      sysSessions: 'Sessions',
      sysSignInExpiry: 'Sign-in expiry',
      sysDays: 'days',
      sysSignInExpirySub: 'How long a dashboard sign-in lasts. Existing sessions keep the expiry they were issued with.',
      sysReleaseSource: 'Release source',
      sysGithubRepo: 'GitHub repository',
      sysGithubRepoSub: 'Where firmware and emOS releases are fetched from. Change this only if you run a fork.',
      listenNowPrivate: 'Now: listening privately — nothing leaves this Echo until it hears the wake word',
      listenNowButtonOnly: 'Now: button only',
      listenNowStreaming: 'Now: streaming continuously to the controller',
      listenNowDiagnostic: 'Now: streaming continuously (diagnostic)',
      listenNowStreamingWhy: 'Now: streaming continuously',
      listenNowStreamingShort: 'Now: streaming',
      listenNowPrefix: 'Now',
      listenNotReported: 'not reported yet',
      fleetStreamsOne: 'of 1 Echo streams all the time',
      fleetStreamsMany: 'Echoes stream all the time',
      fleetNotReported: 'not reported yet',
      settingsFleetBlurb: 'Default config applied to all devices unless overridden per-device.',
      scopeController: 'Controller',
      scopeSpeaker: 'Speaker',
      scopeDevice: 'Device',
      scopeButtonTurns: 'Button turns only',
      eqPresetFlat: 'Flat',
      eqPresetSpeech: 'Speech',
      eqPresetMusic: 'Music',

      // The fleet in one sentence, assembled. See the note at the top of
      // this file for why this is a function and not a template.
      sentence(s) {
        const w = n => WORDS.en[n] || String(n);
        if (!s.approved) return s.pending ? 'Something new is waiting for you.'
                                          : 'No devices yet.';
        if (!s.online)   return s.approved === 1 ? 'Your device is offline.'
                                                 : 'Every device is offline.';
        const clauses = [];
        if (s.active)  clauses.push([s.active,  'listening']);
        if (s.playing) clauses.push([s.playing, 'playing music']);
        if (!clauses.length) {
          return s.online === 1 ? 'One device is ready.'
                                : `${cap(w(s.online))} devices are ready.`;
        }
        return clauses.map(([n, what], i) => {
          const subject = i === 0 ? (n === 1 ? 'One device' : `${cap(w(n))} devices`)
                                  : w(n);
          return `${subject} ${n === 1 ? 'is' : 'are'} ${what}`;
        }).join(', ') + '.';
      },

      // The exception line under it.
      exception(bits) {
        return bits.length ? bits.join(' · ') : 'Nothing needs attention';
      },
      offlineFor(name, duration) { return `${name} offline ${duration}`; },
      moreOffline(n) { return `${n} more offline`; },
      waitingForApproval(n) { return `${n} waiting for approval`; },
      // Track-neutral, because it now counts emOS updates too (#255): a
      // device whose firmware is current and whose emOS is not was being
      // described as "on older firmware", which is false and sends somebody
      // to the wrong button.
      withUpdates(n) { return `${n} with updates`; },
      updatesUnknownCount(n) {
        return `${n} ${n === 1 ? 'device' : 'devices'} could not be checked — `
             + `that is not the same as up to date.`;
      },
      updateTracks: { firmware: 'firmware', emos: 'emOS' },
      updatesWaiting(tracks) { return `Update available: ${tracks}`; },
      updatesUnreadable(tracks) {
        return `Could not read: ${tracks}. Unknown, not up to date.`;
      },
      updatesNoneWaiting: 'Everything on this device is current',
      behindCount(updates, total) {
        return `${updates} of ${total} ${total === 1 ? 'device' : 'devices'} `
             + `${updates === 1 ? 'is' : 'are'} on something older. `
             + 'An update reboots the device.';
      },
      // Inside a sentence rather than as a heading. English lowercases it;
      // German does not, because German capitalises nouns — so this cannot
      // be `t('volume').toLowerCase()`, which is what it was and which
      // rendered "pegel".
      volumeInline: 'volume',

      // "how long ago", against `since` below, which is "for how long".
      // Both exist because they answer different questions and read wrong in
      // each other's places: a device was last seen 10 days AGO and has been
      // offline FOR 14 minutes.
      ago: {
        seconds(n) { return `${n}s ago`; },
        minutes(n) { return `${n}m ago`; },
        hours(n)   { return `${n}h ago`; },
        days(n)    { return `${n}d ago`; },
      },

      since: {
        justNow: 'just now',
        minutes(n) { return `for ${n} minutes`; },
        hours(n)   { return `for ${n} hours`; },
        days(n)    { return `for ${n} days`; },
        unknown:   'for an unknown time',
      },
    },

    de: {
      settings: 'Einstellungen',
      signOut: 'Abmelden',
      controllerVersion: 'Controller',
      reload: 'neu laden',
      themeToLight: 'Zum hellen Modus wechseln',
      themeToDark: 'Zum dunklen Modus wechseln',
      densityToDense: 'Zur dichten Ansicht wechseln',
      densityToRoomy: 'Zur luftigen Ansicht wechseln',
      language: 'Sprache',

      online: 'Online',
      inConversation: 'Im Gespräch',
      playing: 'Wiedergabe',
      waiting: 'Wartet',
      devices: 'Geräte',
      waitingForYou: 'Wartet auf Freigabe',
      nameAndApprove: 'Benennen & freigeben',
      setUpADot: 'Echo Dot einrichten',
      noDevicesYet: 'Noch keine Geräte — schalte einen Revoice-Dot ein, dann erscheint er hier',
      nothingNeedsAttention: 'Nichts zu tun',
      addressUnknown: 'Adresse unbekannt',
      firstSeen: 'zuerst gesehen',
      lastKnownAddress: 'Zuletzt bekannte Adresse',

      device: 'Gerät',
      state: 'Zustand',
      volume: 'Pegel',
      latency: 'Latenz',
      firmware: 'Firmware',
      roundTrip: 'Umlaufzeit der Steuerverbindung',
      updateAvailable: 'Update verfügbar',

      statePending:   'Wartet auf Freigabe',
      stateOffline:   'Offline',
      stateMuted:     'Stumm',
      stateSpeaking:  'Antwortet',
      stateThinking:  'Denkt',
      stateListening: 'Hört zu',
      statePlaying:   'Spielt ab',
      stateIdle:      'Bereit',

      nowPlaying: 'Läuft gerade',
      firmwareSection: 'Firmware',
      checkForUpdates: 'Nach Updates suchen',
      checking: 'Suche…',
      deployToAll: 'Auf alle verteilen',
      everyDeviceLatest: 'Jedes Gerät hat die neueste Version.',
      noReleaseInfo: 'Keine Versionsinformation — der Controller hat GitHub nicht erreicht.',

      playingNow: 'Läuft gerade',
      source: 'Quelle',
      level: 'Pegel',
      ducking: 'Absenkung',
      duckingPauses: 'pausiert',
      playingNoTrackRow: 'Dieses Gerät spielt ab; es meldet nicht, was.',
      playingNoTrackPanel:
        'Dieses Gerät spielt ab. Seine Firmware meldet den Titel nicht, also '
        + 'ist hier noch nichts zu benennen.',

      unnamedDevice: 'Unbenanntes Gerät',
      actionRequired: 'Aktion nötig',
      approvePrompt: 'Benenne das Gerät unten und gib es frei, um es in die Flotte aufzunehmen.',
      approveHeading: 'Was die Freigabe bewirkt, in dieser Reihenfolge:',
      approveConfig: 'Es bekommt die Konfiguration der Flotte.',
      approveSatellite: 'Home Assistant bekommt dafür einen Sprachsatelliten und einen Media-Player.',
      approveEndpoints: 'Seine Endpunkte für Spotify, AirPlay und Sendspin werden erreichbar.',
      approveMic: 'Sein Mikrofon streamt zum Controller, sobald es das Wachwort hört.',

      checkingController: 'Controller wird geprüft…',
      readySignIn: 'Bereit — bitte anmelden',
      firstRunSetup: 'Ersteinrichtung',
      apiUnreachable: 'API nicht erreichbar',
      signingIn: 'Anmeldung läuft…',
      creatingAccount: 'Konto wird angelegt…',
      accountCreated: 'Konto angelegt',
      authInvalidCredentials: 'Benutzername und Passwort passen nicht zusammen.',
      authInvalidToken: 'Dieses Einrichtungs-Token gilt nicht.',
      authSetupComplete: 'Es gibt schon ein Konto — melde dich stattdessen an.',
      authInvalidInput: 'Sieh dir deine Eingabe noch einmal an.',
      authNoAccess: 'Dein Konto darf Revoice nicht benutzen.',
      authFailed: 'Die Anmeldung hat nicht geklappt. Versuch es noch einmal.',
      signedInViaHa: 'Über Home Assistant angemeldet',
      setupToken: 'Einrichtungs-Token',
      username: 'Benutzername',
      password: 'Passwort',
      createAdmin: 'Administrator-Konto anlegen',
      signIn: 'Anmelden',
      tokenInLogs: 'Das Einrichtungs-Token steht im Controller-Log:',
      haDidNotIdentify:
        'Home Assistant hat dich diesem Add-on nicht genannt. Lade das Panel neu '
        + 'oder nimm das Einrichtungs-Token aus dem Add-on-Log.',

      // -- Configuration (DeviceConfigForm) --
      cfgPlayback: 'Wiedergabe',
      cfgPlaybackDesc: 'Antwort-Audio: Home-Assistant-TTS → parametrischer EQ → Resampling → Lautsprecher des Geräts. Die Presets setzen die Fader; zieh einen Fader für eine eigene Kurve.',
      cfgSpeechBoost: 'Sprachanhebung',
      cfgSpeechBoostSub: 'Präsenzanhebung für Stimme',
      cfgDuckDepth: 'Absenkung',
      cfgAudioHoldoff: 'Audio-Nachlauf',
      cfgSpeakerProtection: 'Lautsprecherschutz',
      cfgSpeakerProtectionSub: 'hält Bass, den der Treiber nicht liefern kann, aus den Mitten heraus — eingeschaltet lassen',
      cfgWakeWord: 'Wachwort',
      scopeLabel: 'Geltung',
      controllerUpdateLabel: 'Controller-Update',
      cfgEqCustom: '· eigen',
      cfgRingCustomColours: 'Eigene Farben',
      cfgRingListening: 'Hört zu',
      cfgRingListeningSub: 'durchgezogener Ring während der Aufnahme',
      cfgRingThinking: 'Denkt',
      cfgRingThinkingSub: 'Kreisel während der Verarbeitung',
      // -- Device window: password field, turns, network, deploy --
      pwSet: 'gesetzt',
      pwNotSet: 'nicht gesetzt',
      pwNewPassword: 'neues Passwort',
      pwChange: 'Ändern',
      pwSetPassword: 'Passwort setzen',
      pwRemove: 'Entfernen',
      turnsState: 'Zustand',
      turnsLast50: 'Dialoge (letzte 50)',
      turnsSuccess: 'Erfolg',
      turnsMedianReply: 'Antwort im Mittel',
      turnsNearMisses: 'Beinahe-Treffer',
      turnsUnderruns: 'Aussetzer',
      turnsEmpty: 'Noch keine Sprachdialoge aufgezeichnet — die Historie beginnt, sobald das Gerät das nächste Mal benutzt wird.',
      turnsPlayAudio: 'Mikrofonaufnahme dieses Dialogs anhören',
      turnsStopAudio: 'Anhalten',
      turnsDownloadWav: 'WAV herunterladen',
      netCurrentConnection: 'Aktuelle Verbindung',
      netNetwork: 'Netzwerk',
      netSignal: 'Signal',
      waitingForDeviceStats: 'warte auf Gerätedaten…',
      netVisibleNetworks: 'Sichtbare Netzwerke',
      netScanning: 'suche…',
      netRescan: 'Neu suchen',
      netScan: 'Suchen',
      netNoNetworks: 'Keine Netzwerke gefunden.',
      netChangeNetwork: 'Netzwerk wechseln',
      netChangeBlurb: 'Das Gerät führt den Wechsel selbst aus und macht ihn automatisch rückgängig, wenn das neue Netzwerk nicht trägt — auch dann, wenn es sich zwar verbindet, diesen Controller aber nicht erreicht (falsches VLAN, isoliertes Gastnetz). Das bisherige Netzwerk wird erst verworfen, wenn sich das Gerät hier zurückmeldet.',
      netSsid: 'SSID',
      netSsidPlaceholder: 'Netzwerkname',
      netPassphrase: 'Passwort',
      netPassphrasePlaceholder: 'WPA-Passwort (leer = offen)',
      netHide: 'Verbergen',
      netShow: 'Zeigen',
      netSwitch: 'Wechseln…',
      netConfirmSwitch: 'Wechsel bestätigen',
      netCancel: 'Abbrechen',
      netBadChars: 'SSID und Passwort dürfen kein " und kein \\ enthalten.',
      netBadPassphrase: 'Das WPA-Passwort muss 8–63 Zeichen lang sein (für ein offenes Netz leer lassen).',
      netOfflineNotice: 'Gerät offline — erst verbinden, dann das Netzwerk wechseln.',
      deployTitle: 'An die Flotte verteilen',
      deployAllCurrent: 'Jedes verbundene Gerät ist bereits auf dieser Version.',
      deployStarting: 'wird gestartet…',
      deployCancel: 'Abbrechen',
      deploySkipped: 'übersprungen',
      deploySkipNotApproved: 'nicht freigegeben',
      deploySkipAlreadyCurrent: 'schon aktuell',
      deploySkipInProgress: 'Update läuft bereits',
      deployNothingToDo: 'Nichts zu tun.',
      deployAllUpdated: 'Alle Geräte aktualisiert.',
      deployBackground: 'Die Updates laufen im Hintergrund — dieses Fenster darf zu, über die Kopfzeile lässt es sich wieder öffnen.',
      deployDone: 'Fertig',
      deployCloseKeepsRunning: 'Schließen (läuft weiter)',
      deployFailed: 'Verteilen fehlgeschlagen',
      deployStatusUnknown: 'unbekannt',
      deployStatusUpdated: '✓ aktualisiert',
      deployStatusQueued: 'in der Warteschlange',
      deployStatusRebooting: 'startet neu…',
      deployStatusUpdating: 'aktualisiert…',
      deployTarget(v) {
        return `Ziel: ${v} · die Geräte aktualisieren über WLAN und fallen bei einem Fehlschlag automatisch zurück`;
      },
      deployAction(v) { return `${v} verteilen`; },
      deployWillUpdatePre: '',
      deployWillUpdatePost(n) { return ` Gerät${n === 1 ? '' : 'e'} werden aktualisiert:`; },
      deployFinishedFailed(n) {
        return n === 1
          ? 'Fertig — bei einem Gerät fehlgeschlagen (siehe Geräteprotokoll).'
          : `Fertig — bei ${n} Geräten fehlgeschlagen (siehe Geräteprotokolle).`;
      },
      // -- Device window --
      devTabStatus: 'Zustand',
      devTabTurns: 'Dialoge',
      devTabConfig: 'Konfiguration',
      devTabConsole: 'Konsole',
      devTabUpdates: 'Updates',
      devTabLogs: 'Protokolle',
      devSaving: 'speichert…',
      devSave: 'Speichern',
      devCancel: 'Abbrechen',
      devClickToRename: 'Zum Umbenennen klicken',
      wizClose: 'Schließen',
      wizResetState: 'Revoice-Zustand dieses Geräts zurücksetzen',
      wizResetStateSub: 'Entfernt Zertifizierungsstelle, Token, gemerkten Controller und Konsolenpasswort, mit denen dieses Echo eingerichtet wurde. Für den Fall, dass ein Gerät den Besitzer wechselt und der neue Controller mit „token mismatch" antwortet. emOS, Firmware und Endpunkt-Programme bleiben erhalten.',
      wizResetStateGo: 'Zugangsdaten löschen',
      wizResetDone: 'Gelöscht. Das Gerät wählt sich binnen Sekunden neu ein, legt keinen Token vor und erscheint auf diesem Controller als wartendes Gerät — dort freigeben.',
      wizAlreadyEmos: 'Auf diesem Echo läuft bereits emOS',
      wizAlreadyEmosSub: 'Direkt zur seriellen Konsole springen, um es in ein anderes Netz zu bringen — nach einem Umzug oder wenn es den Besitzer wechselt. Vom Gerät wird nichts gelesen und nichts darauf geschrieben, und die USB-Auswahl in Schritt 1 bliebe ohnehin leer: emOS hat kein adbd.',
      wizConsoleOnly: 'Nur Konsole und WLAN',
      wizSkippedToConsole: 'Springe zur Konsole — auf diesem Gerät läuft bereits emOS. Es wurde nichts davon gelesen und nichts darauf geschrieben.',
      wizWipeFirst: 'Vorher /data und /cache löschen',
      wizWipeFirstOn: 'Löscht /data und /cache in TWRP: WLAN, Einstellungen und alles Installierte. Nicht rückgängig zu machen.',
      wizWipeFirstOff: 'Aus: Das Gerät behält seine Daten.',
      wizConnectConsole: 'Konsole verbinden',
      wizRebootConnectConsole: 'Neu starten und Konsole verbinden',
      wizMigrateKeep: 'Auf emOS umstellen, Einstellungen behalten',
      wizKeepRecord: 'Neu einrichten, Eintrag behalten',
      wizThenWipes: 'Löscht danach /data und /cache.',
      // -- Einrichtungsassistent: alles, was das Fenster anzeigt --
      wizTitle: 'Ein Echo einrichten',
      wizReqs: 'Chrome oder Edge \u00b7 Micro-USB-Datenkabel \u00b7 entsperrtes Echo',
      wizRestored: 'Gerät wiederhergestellt. Abziehen und wieder einstecken, ohne eine Taste zu halten — es startet dann die Software, die es vor diesem Durchlauf hatte.',
      wizUpNext: 'Als Nächstes',
      wizWaiting: 'Warte auf das Gerät — das kann einige Minuten dauern und ist normal.',
      wizWorking: 'Arbeite an diesem Schritt\u2026',
      wizConnectDevice: 'Gerät verbinden',
      wizConnectTwrp: 'Mit TWRP verbinden',
      wizReconnectDevice: 'Gerät neu verbinden',
      wizRebootAndroid: 'Nach Android neu starten',
      wizOr: '\u2014 oder \u2014',
      wizPickOtherFile: 'ANDERE DATEI WÄHLEN',
      wizFlashMagisk: 'Magisk flashen',
      wizInstallLatest: 'Neueste von GitHub installieren',
      wizChecking: 'Prüfe\u2026',
      wizCheckRelease: 'Nach neuerer Version suchen',
      wizLatestOnGithub: 'Neueste auf GitHub:',
      wizPickOtherBuild: 'ANDEREN BUILD WÄHLEN (ARMv7)',
      wizOwnBinary: 'EIGENES REVOICE-SERVER-PROGRAMM (ARMv7)',
      wizInstallCustom: 'Eigenen Build installieren',
      wizBuildLatestEmos: 'Mit der neuesten emOS-Version bauen',
      wizPickOtherInit: 'ANDERES INIT WÄHLEN',
      wizOwnInit: 'EIGENES INIT-PROGRAMM (AARCH64, STATISCH)',
      wizBuildThisInit: 'Mit diesem Init bauen',
      wizFlashEmos: 'emOS flashen',
      wizFlashNote(target) {
        return `Schreibt das gebaute Image nach ${target}. Dein gesichertes `
             + 'Image spielt es in etwa zehn Sekunden zurück und lässt /data '
             + 'unangetastet.';
      },
      wizRestoreNote(target, md5) {
        return `Setzt ${target} auf das in Schritt 3 gesicherte Image `
             + `zurück${md5}. Wird danach gegen die Partition geprüft, und `
             + '/data bleibt unberührt — alles Installierte bleibt erhalten.';
      },
      wizNoEscrow(file) {
        return 'Diese Sitzung hat kein gesichertes Image — wähle die in '
             + `Schritt 3 heruntergeladene ${file}.`;
      },
      wizRestoreBoot: 'Gesichertes Boot-Image zurückspielen',
      wizBootPartition: 'die Boot-Partition',
      wizWhatYouDo: 'Was zu tun ist',
      wizBoot1: '1. Auf die Schaltfläche klicken. Das Echo startet nach emOS neu.',
      wizBoot2a: '2. Wähle ',
      wizBoot2b: ', wenn der Browser nach einem seriellen Anschluss fragt. Er erscheint, sobald der Ring sich zu füllen beginnt.',
      wizBootCable: 'Das Kabel stecken lassen: Es versorgt das Echo mit Strom.',
      wizTheRing: 'Der Ring',
      wizRingArc: 'Blauer Bogen, der wächst',
      wizRingArcD: 'startet.',
      wizRingTwo: 'Zwei blaue Segmente, die unten pulsieren',
      wizRingTwoD: 'gestartet, wartet auf WLAN (nächster Schritt). Nach zwei Minuten ohne WLAN werden sie rot. Das ist hier normal: weitermachen.',
      wizRingFull: 'Füllt sich bis nach oben, dann weiß',
      wizRingFullD: 'im Netz. Fertig.',
      wizRingAmber: 'Durchgehend bernsteinfarben',
      wizRingAmberD: 'spielt sein letztes funktionierendes Image zurück. In Ruhe lassen.',
      wizRingRed: 'Ein rotes Segment irgendwo auf dem Ring, unbewegt',
      wizRingRedD: 'eine Startstufe ist fehlgeschlagen. Behebbar, siehe unten.',
      wizRingOrbit: 'Ein Segment, das über eine Minute lang auf einem vollen blauen Ring kreist',
      wizRingOrbitD: 'emOS ist nie gestartet. Braucht dich, siehe unten.',
      wizOnlyTwo: 'Nur zwei davon brauchen dich',
      wizOnlyTwoRed: 'ein rotes Segment irgendwo auf dem Ring, unbewegt',
      wizOnlyTwoOr: ', oder ',
      wizOnlyTwoOrbit: 'ein Segment, das über eine Minute lang auf einem vollen blauen Ring kreist',
      wizOnlyTwoRest: '. Alles andere heißt, dass emOS noch startet; dann lass es zu Ende laufen. Ein behebbares Echo vom Strom zu nehmen ist das, was daraus einen Fall zum Gehäuseöffnen macht. ',
      wizRecoverDiscordA: 'In beiden Fällen: eingesteckt lassen und auf unserem ',
      wizRecoverDiscordB: ' fragen.',
      wizRecoverDotA: 'In beiden Fällen, auf einem Echo Dot 2. Generation: abziehen, ',
      wizRecoverDotB: ' nach firebreaks Standardentsperrung oder ',
      wizRecoverDotC: ' nach ',
      wizRecoverDotD: ' gedrückt halten und wieder einstecken, die Taste dabei halten, bis der Ring sich ändert. Hier neu verbinden und ',
      wizRecoverDotE: ' benutzen. Etwa zehn Sekunden, und /data bleibt unberührt.',
      wizWritingBoot: 'Schreibe die Boot-Partition. Kabel stecken lassen: Dieser Schritt lässt sich nicht abbrechen.',
      wizCancelStep: 'Schritt abbrechen',
      wizStepFailed: 'Dieser Schritt ist fehlgeschlagen',
      wizRetry: 'Erneut versuchen',
      wizReconnect: 'Neu verbinden',
      wizDownloadDiag: 'Diagnose herunterladen',
      wizDeleteFromController(id) { return `„${id}" vom Controller löschen`; },
      wizProvisioningDone: 'Einrichtung abgeschlossen. Das Gerät ist neu gestartet und erscheint binnen etwa 30 Sekunden als wartendes Gerät im Dashboard.',
      wizDoneBtn: 'Fertig',
      wizOutput: 'Ausgabe',
      wizOutputLines(n) { return ` \u2014 ${n} Zeilen`; },
      wizCopyLog: 'Protokoll kopieren',
      wizNoOutput: '\u2014 noch keine Ausgabe \u2014',
      // -- Timer: der Klang, mit dem ein abgelaufener Timer klingelt --
      cfgTimers: 'Timer',
      cfgTimersDesc: 'Der Klang, mit dem ein abgelaufener Timer klingelt. Mitgeliefert ist der von Home Assistant Voice PE, damit ein Echo wie die Hardware klingt, die man schon kennt. Eigene Datei hochladen, um ihn zu ersetzen \u2014 sie wird beim Hochladen einmal umgewandelt, und eine inzwischen gelöschte Datei fällt auf den mitgelieferten Klang zurück, statt stumm zu klingeln.',
      cfgTimerSound: 'Alarmton',
      cfgTimerSoundShipped: 'Mitgelieferter Klang (Home Assistant Voice PE)',
      cfgTimerSoundUpload: 'Klang hochladen',
      cfgTimerSoundPlay: 'Abspielen',
      cfgTimerSoundStop: 'Stopp',
      cfgTimerSoundDelete: 'Löschen',
      cfgTimerSoundMissing: 'gewählte Datei ist weg \u2014 klingelt mit dem mitgelieferten Klang',
      cfgTimerSoundHint(minS, maxS) {
        return `${minS}\u2013${maxS} s. Länger, und die 0,6-s-Pause zwischen den Tönen verschwindet darin.`;
      },
      cfgTimerSoundDeleteAsk(name) { return `Den Alarmton „${name}" löschen?`; },
      cfgTimerSoundOnEcho(label) { return `Auf ${label} abspielen`; },
      cfgTimerSoundOnEchoBusy: 'Spielt\u2026',
      cfgTimerSoundOnEchoHint:
        'Spielt den gew\u00e4hlten Klang auf dem Echo selbst ab, mit dessen '
        + 'Lautst\u00e4rke und in dessen Raum \u2014 die eine Frage, die der '
        + 'Browser nicht beantworten kann.',
      cfgTimerSoundOnEchoFleet:
        'Zum Anh\u00f6ren auf einem Echo dessen eigene Einstellungen \u00f6ffnen.',
      cfgTimerSoundOnEchoOffline:
        'Dieses Echo ist nicht verbunden und kann nichts abspielen.',
      cfgTimerSoundOnEchoDone: 'Abgespielt.',
      cfgTimerSoundOnEchoCut:
        'Abgebrochen \u2014 etwas anderes hat den Lautsprecher \u00fcbernommen.',
      cfgTimerSoundOnEchoFailed: 'Das Echo konnte den Klang nicht abspielen.',
      cfgTimerSoundOnEchoAdmin:
        'Nur ein Admin kann einen Klang auf einem Echo abspielen.',
      dlgCancel: 'Abbrechen',
      dlgConfirm: 'Weiter',
      dlgClose: 'Schließen',
      apiBadBody(status, statusText) {
        return `Der Controller hat mit ${status}${statusText ? ' ' + statusText : ''} `
             + 'geantwortet, ohne lesbaren Inhalt.';
      },
      apiBadStatus(status) { return `Der Controller hat mit ${status} geantwortet.`; },
      // -- Einrichtungsassistent: die Schritttabellen (beide Abläufe) --
      // Werden über Getter beim RENDERN aufgelöst, nie auf Modulebene: Die
      // Tabellen sind Konstanten auf Modulebene, und die Sprachumschaltung
      // bewegt sich unter ihnen.
      wsConnectDevice: 'Gerät verbinden',
      wsConnectDeviceFireos: 'Das Echo Dot per USB anschließen. Es soll eingeschaltet und in Android gestartet sein. Erscheint in der USB-Auswahl als „AEOBC". Läuft darauf schon emOS? Es hat kein adbd, die Auswahl bleibt dann leer — erst /init recovery auf seiner Konsole ausführen, dann hier verbinden.',
      wsConnectDeviceEmos: 'Das Echo per USB anschließen. Es darf in Android gestartet oder schon in TWRP sein. Erscheint in der USB-Auswahl als „AEOBC" oder „AEORD" (Android) oder „Echo" (TWRP). Läuft darauf schon emOS? Es hat kein adbd, die Auswahl bleibt dann leer — erst /init recovery auf seiner Konsole ausführen, dann hier verbinden.',
      wsConnectTwrp: 'Mit TWRP verbinden',
      wsConnectTwrpFireos: 'Warten, bis die TWRP-Wiederherstellung erscheint, dann neu verbinden. Erscheint in der USB-Auswahl als „Echo".',
      wsConnectTwrpEmos: 'Warten, bis das Gerät TWRP erreicht, dann neu verbinden — es erscheint in der USB-Auswahl als „Echo". Alles Weitere passiert dort.',
      wsPatchBoot: 'Boot-Image patchen',
      wsPatchBootD: 'SELinux-permissive-Patch anwenden und Dienste in die init.rc eintragen.',
      wsInstallMagisk: 'Magisk installieren',
      wsInstallMagiskD: 'Magisk 17.3 flashen, für dauerhaften Root-Zugriff.',
      wsPreseedDb: 'Root-Datenbank vorbereiten',
      wsPreseedDbD: 'Der ADB-Shell Root geben, ohne Rückfrage auf einem Bildschirm.',
      wsReboot: 'Nach Android neu starten',
      wsRebootD: 'Das Gerät nach Android neu starten.',
      wsReconnect: 'Neu verbinden',
      wsReconnectD: 'ADB neu verbinden, sobald das Gerät in der USB-Auswahl als „AEOBC" erscheint — es muss nicht fertig gestartet sein, das erledigt der nächste Schritt.',
      wsVerifyRoot: 'Root prüfen',
      wsVerifyRootD: 'Bestätigen, dass Magisk-Root funktioniert.',
      wsDisableAlexa: 'Alexa abschalten',
      wsDisableAlexaD: 'Den Amazon-Einrichtungsassistenten stummschalten und die Alexa-Sprachkette abschalten, bevor das Gerät überhaupt ins WLAN kommt.',
      wsDebloat: 'Entschlacken',
      wsDebloatD: 'Nicht benötigte Amazon-Pakete ausblenden und Hintergrunddienste stoppen (etwa 130 MB Arbeitsspeicher frei).',
      wsWifi: 'WLAN einrichten',
      wsWifiFireos: 'Das Gerät mit dem lokalen WLAN verbinden.',
      wsWifiEmos: 'Mit dem Funkmodul des Geräts selbst suchen und beitreten, dann warten, bis es sich beim Controller anmeldet.',
      wsInstallEm: 'Revoice installieren',
      wsInstallEmFireos: 'Server-Programm und Startskript auf das Gerät schieben.',
      wsInstallEmEmos: 'Server-Programm, Startskript und TLS-Zugangsdaten nach /data schieben, das das Schreiben der Boot-Partition überlebt.',
      wsInstallOww: 'Wakeword-Dateien',
      wsInstallOwwD: 'Die ONNX-Laufzeit und die Wakeword-Modelle (etwa 15 MB) für die Wakeword-Erkennung auf dem Gerät schieben.',
      wsEscrowBoot: 'Boot-Image sichern',
      wsEscrowBootD: 'Die originale Boot-Partition vom Gerät lesen und eine Kopie behalten. Diese eine Datei ist zugleich die Bauvorlage und deine Sicherung, falls wir zurück müssen.',
      wsBuildEmos: 'emOS bauen',
      wsBuildEmosD: 'Der Controller packt dein eigenes gesichertes Image mit dem emOS-Init neu und verwendet deinen Kernel und deine Gerätebäume weiter.',
      wsFlashVerify: 'Flashen und prüfen',
      wsFlashVerifyD: 'Das gebaute Image in die Boot-Partition schreiben und zurücklesen, um zu bestätigen, dass es angekommen ist.',
      wsRebootWatch: 'Neu starten und zusehen',
      wsRebootWatchD: 'Nach emOS neu starten und den ersten Start über die serielle USB-Konsole verfolgen, während der Ring sich füllt.',
      devLastSeenSuffix: '(zuletzt gesehen)',
      devUnknownVersion: 'unbekannt',
      devUpdateAvailable: 'Update verfügbar',
      // -- emOS (das System unter der Firmware), Updates-Tab --
      emosIntro: 'emOS ist das System unter der Firmware. Es wird getrennt '
        + 'aktualisiert und taucht in der Firmware-Prüfung oben bewusst nicht '
        + 'auf, weil beide verschiedene Release-Namensräume benutzen.',
      emosInstalled: 'Installiert',
      emosChecking: 'Frage das Gerät…',
      emosUnreachable: 'Der emOS-Zustand dieses Geräts war nicht lesbar. Das ist '
        + 'nicht dasselbe wie „ist aktuell" — Tab neu öffnen, um es erneut zu '
        + 'versuchen.',
      emosLatest: 'Neueste',
      emosUnknown: 'unbekannt',
      emosCurrentNote: 'Dieses Gerät hat das neueste emOS.',
      emosBehindNote: 'Ein neueres emOS ist verfügbar.',
      emosCannotTell: 'Lässt sich nicht sagen — eine der beiden Versionen war '
        + 'nicht lesbar. Das ist nicht dasselbe wie „ist aktuell".',
      emosReflash: 'emOS aktualisieren',
      emosReflashing: 'Läuft…',
      emosNotOffered: 'Nicht verfügbar:',
      emosFreePrefix: 'frei auf /data:',
      emosRollbackYes: 'Rücksetz-Abbild vorhanden.',
      emosRollbackNo: 'Kein Rücksetz-Abbild.',
      diagTitle: 'Diagnose',
      diag_ok: 'Namen lassen sich auflösen, und die Empfänger horchen.',
      diag_not_asked: 'Nichts gemessen — das Gerät hat nicht geantwortet.',
      diag_dns_no_socket: 'Dieses Gerät kann überhaupt keine Namen auflösen: '
        + 'emOS beantwortet den Auflösungs-Socket nicht. Jeder lokale Dienst, '
        + 'der ins Internet muss, scheitert hier — Spotify Connect zuerst. '
        + 'Ein emOS älter als 0.6.0 ist der übliche Grund.',
      diag_dns_unresolved: 'Die Auflösung läuft, und die Abfrage ist trotzdem '
        + 'gescheitert. Das ist der Resolver, nicht das Netz — der Controller '
        + 'wurde über dieselbe Verbindung erreicht.',
      diagDnsVia: 'gemessen über',
      diagDnsOld: 'den älteren Aufruf, den Amazons Werkzeuge nehmen — ein emOS '
        + 'vor 0.7.0-fx.1 hat ihn nie beantwortet, egal was sein Resolver tat',
      diag_dns_unknown: 'Ob Namen aufgelöst werden, war nicht messbar.',
      diag_endpoints_silent: 'Namen lassen sich auflösen, aber keiner der '
        + 'Empfänger horcht — es kann also niemand dieses Gerät finden, um '
        + 'darauf zu spielen.',
      diag_ap2_not_installed: 'AirPlay 2 ist eingeschaltet, die zugehörige '
        + 'Datei liegt aber nicht auf dem Gerät — es bedient also klassisches '
        + 'AirPlay. shairport-sync-ap2 und nqptp unter Streaming-Endpunkte '
        + 'installieren.',
      diag_ap2_without_clock: 'AirPlay 2 ist installiert, sein Uhren-Dienst '
        + 'aber nicht: Damit läuft nur klassisches AirPlay. nqptp unter '
        + 'Streaming-Endpunkte installieren.',
      diag_ap2_clock_not_running: 'AirPlay 2 ist installiert, sein '
        + 'Uhren-Dienst läuft nicht — die Wiedergabe bleibt dann nicht '
        + 'synchron.',
      diagDns: 'Namensauflösung',
      diagDns_ok: 'funktioniert',
      diagDns_no_socket: 'kein Auflösungs-Socket',
      diagDns_unresolved: 'Abfrage gescheitert',
      diagDns_no_tool: 'nicht testbar',
      diagDns_unknown: 'unbekannt',
      diagPorts: 'Horcht auf',
      diagNone: 'keine',
      diagClockOk: 'Uhr läuft',
      diagClockStopped: 'Uhr läuft NICHT',
      diagClockMissing: 'kein Uhren-Dienst',
      diagClockUnknown: 'Uhr nicht gemessen',
      diagAp2Idle: 'AirPlay 2 ist installiert und wurde nicht gewählt',
      diagPowerSave: 'WLAN-Stromsparen',
      diagPowerSave_off: 'aus',
      diagPowerSave_refused: 'der Treiber hat das Abschalten abgelehnt',
      diagPowerSave_no_tool: 'kein iwpriv vorhanden — Voreinstellung des Treibers',
      diagPowerSave_unknown: 'emOS hat etwas Unbekanntes gemeldet',
      diagPowerSaveSilent: 'keine Angabe — emOS älter als 0.10.0-fx.1, oder '
        + 'FireOS, wo Android das übernimmt',
      emosWarning: 'Das schreibt die Boot-Partition. Der Controller baut das '
        + 'Abbild aus DIESEM Gerät neu — dein eigener Kernel, nur der '
        + 'emOS-Teil wird ersetzt —, prüft es vor und nach dem Schreiben per '
        + 'Prüfsumme und startet nicht neu, wenn das Zurücklesen nicht passt. '
        + 'Erreicht das neue System das Netzwerk nicht, stellt emOS nach drei '
        + 'Startversuchen von selbst das alte Abbild wieder her.',
      emosConfirm(from_, to) {
        return `emOS ${to} auf dieses Gerät schreiben?\n\nEs läuft gerade `
          + `${from_}.\n\n`
          + 'Dabei wird die Boot-Partition neu geschrieben und das Gerät '
          + 'startet neu. Es wird vor und nach dem Schreiben geprüft, und '
          + 'emOS stellt das alte Abbild selbst wieder her, wenn das neue '
          + 'kein Netzwerk bekommt — aber die Boot-Partition ist das Einzige '
          + 'auf diesem Gerät ohne zweiten Platz.\n\nDas Gerät ist ein paar '
          + 'Minuten weg.';
      },
      diagAirplay(running, clock, note) {
        const what = running === 'ap2' ? 'AirPlay 2 läuft'
          : running === 'classic' ? 'klassisches AirPlay läuft'
          : running === 'none' ? 'kein Empfänger läuft'
          : 'nicht feststellbar, was läuft';
        return `AirPlay: ${what} (${clock})${note ? ' — ' + note : ''}`;
      },
      emosStarted: 'Gestartet. Es dauert ein paar Minuten und das Gerät '
        + 'startet am Ende neu — jeder Schritt steht im Geräteprotokoll.',
      emosFailed: 'emOS-Update konnte nicht gestartet werden',
      devDeleteDevice: 'Gerät löschen',
      devDeleteAsk: 'Löschen?',
      devDeleteConfirm: 'Bestätigen',
      devClose: 'Schließen',
      devPendingHeading: 'Neues Gerät — wartet auf Freigabe',
      devRowSerial: 'Seriennummer',
      devRowIp: 'IP',
      devRowFirstSeen: 'Zuerst gesehen',
      devLabel: 'Name',
      devLabelPlaceholder: 'z. B. Küche',
      devApproving: 'wird freigegeben…',
      devApproveAction: 'Freigeben & zur Flotte',
      devApproveNeedsLabel: 'Oben einen Namen eintragen, dann geht es weiter.',
      devPanelDevice: 'Gerät',
      devRowFirmware: 'Firmware',
      devRowWifiNetwork: 'WLAN-Netzwerk',
      devRowVoiceAssistant: 'Sprachassistent',
      devVaNoServer: 'Kein Satellitenserver',
      devRowStatus: 'Zustand',
      devOnline: 'Online',
      devRowVolume: 'Pegel',
      devRowLink: 'Verbindung',
      devRowFlashWear: 'Flash-Verschleiß',
      devRowLastBoot: 'Letzter Start',
      devLinkRefused: 'Abgewiesen',
      devLinkRefusedHint: 'Diesen Echo entfernen und erneut freigeben, um ihn zu koppeln.',
      devPairWants: 'Möchte koppeln. Nur freigeben, wenn du gerade seine Taste gehalten hast.',
      devPairCannotAsk: 'Nicht gekoppelt. Seine Firmware kann nicht fragen — also hier koppeln.',
      devPairing: 'Koppeln …',
      devApprovePairing: 'Kopplung freigeben',
      devPair: 'Koppeln',
      devLinkTls: 'wss (TLS)',
      devLinkPlain: 'ws ohne TLS',
      devRowConfig: 'Konfiguration',
      devConfigFleet: 'Flotte',
      devSecuring: 'sichert…',
      devSecureLink: 'Verbindung sichern',
      devChecking: 'prüft…',
      devInboundReachability: 'Erreichbarkeit von außen',
      devScanning: 'sucht…',
      devNetworkVisibility: 'Sichtbarkeit im Netz',
      devSpotifyConnect: 'Spotify Connect',
      devAirplay: 'AirPlay',
      devPortClosed: 'Wird angekündigt, aber der Controller bekommt keine Verbindung dorthin. Spotify Connect und AirPlay brauchen beide, dass dein Telefon das Gerät erreicht — so kann diesen Endpunkt nichts benutzen.',
      devPanelResources: 'Ressourcen',
      devStatStorage: 'Speicher',
      devStatLatency: 'Latenz',
      devStatTemp: 'Temperatur',
      devPanelBleProxy: 'Bluetooth-Proxy',
      devBleStreaming: 'sendet an HA',
      devBleConnectedNotSub: 'HA verbunden (nicht abonniert)',
      devBleWaiting: 'wartet auf HA',
      devBlePortDown: 'Port zu (Gerät offline)',
      devBleRowScanner: 'Scanner',
      devBleScanning: 'sucht',
      devBleStopped: 'gestoppt',
      devBleRowAdverts: 'Gesehene Pakete',
      devBleRowNearby: 'Geräte in der Nähe (5 Min.)',
      devBleRowAddress: 'BT-Adresse',
      devBleRowHa: 'Home Assistant',
      devBleRowForwarded: 'An HA weitergeleitet',
      devBleRowPort: 'ESPHome-Port',
      devBleRowErrors: 'HCI-Fehler / Neustarts',
      devPanelAudioEndpoints: 'Audio-Endpunkte',
      devRevertAllToFleet: 'Alles auf die Flotte zurücksetzen',
      devFollowingFleet: 'folgt der Flottenkonfiguration',
      devScopeHint: 'Einen Abschnitt unten auf „Gerät“ stellen, um nur diesen Teil anzupassen',
      devPushing: 'überträgt…',
      devPushConfig: 'Konfiguration übertragen',
      devConsoleOffline: 'Gerät offline — die Konsole ist nicht erreichbar',
      devNameHint(label) {
        return `Benennt das Ger\u00e4t \u00fcberall — im Dashboard und als \u201e${label} Voice Assistant\u201c in Home Assistant.`;
      },
      devVaHaConnected(at) { return `HA verbunden${at}`; },
      devVaWaiting(at)     { return `wartet auf HA${at}`; },
      devVaPortDown(at)    { return `Port zu${at}`; },
      devVaPort(p)         { return ` \u00b7 Port ${p}`; },
      devOfflineSince(ago) { return `Offline \u00b7 zuletzt gesehen ${ago}`; },
      devConfigOverride(n, total) { return `eigene Werte (${n} von ${total})`; },
      devOverridingList(list) {
        return `Eigene Werte: ${list} \u2014 alles andere folgt der Flotte`;
      },
      devOtherHostsAnswered(n) {
        return n === 1 ? '(ein anderer Host hat geantwortet)'
                       : `(${n} andere Hosts haben geantwortet)`;
      },
      cfgCustomModel: '+ Eigenes Modell',
      cfgCustomModelSub: '.onnx hochladen (oww_forge)',
      cfgSensitivity: 'Empfindlichkeit',
      cfgSensitivitySub: 'nötige Wachwort-Sicherheit — anheben, wenn gewöhnliches Reden den Echo weckt',
      cfgSensitivityLow: 'genau',
      cfgSensitivityHigh: 'bereitwillig',
      cfgWakeWordDesc: 'openwakeword bewertet den laufenden Mikrofonstrom auf dem Controller. Die Empfindlichkeit setzt die Erkennungsschwelle — Versuche, die knapp darunter bleiben, zählen als Beinahe-Treffer (Reiter Status).',
      cfgDeleteModel: 'Modell löschen',
      cfgSpeexDenoise: 'Speex-Rauschunterdrückung',
      cfgSpeexDenoiseSub: 'säubert das Audio vor der Bewertung — in lauten Räumen probieren',
      cfgBargeIn: 'Unterbrechen',
      cfgBargeInSub: 'das Wachwort unterbricht die Wiedergabe — vorher AEC einschalten',
      cfgBargeThreshold: 'Unterbrechungsschwelle',
      cfgBargeThresholdSub: 'nötige Wachwort-Sicherheit während der Wiedergabe — anheben, wenn sich eine Antwort selbst abschneidet',
      cfgArbitrationWindow: 'Schiedsfenster',
      cfgArbitrationWindowSub: 'Millisekunden, in denen der Echo, der dich zuerst hört, die anderen stumm stellt — ohne zusätzliche Verzögerung; 0 schaltet es ab',
      cfgWakeDetection: 'Wachwort-Erkennung',
      cfgMicrophones: 'Mikrofone',
      cfgMicrophonesDesc: 'Aufnahme über das 7-Mikrofon-Array. Die Presets steuern, welches Randmikrofon während eines Dialogs benutzt wird — fürs Wachwort hört immer das mittlere. Die Verstärkung hier ist die einzige im Wachwort-Pfad: sie setzt den Pegel, den alles danach zu hören bekommt.',
      cfgMicpga: 'MICPGA',
      cfgMicpgaSub: 'analoge Verstärkung, vor dem ADC',
      cfgDigitalGain: 'Digitale Verstärkung',
      cfgDigitalGainSub: 'digitale Verstärkung im ADC — wirkt auf Wachwort und Dialoge',
      cfgMicGain: 'Mikrofonverstärkung',
      cfgMicGainSub: 'feste Verstärkung auf der 24-Bit-Aufnahme, vor dem 16-Bit-Strom',
      cfgBeamAngle: 'Keulenwinkel',
      cfgBeamAngleSub: '-1 = automatisch (Auswahl nach Einsatzverhältnis)',
      cfgBeamforming: 'Beamforming',
      cfgBeamformingSub: 'Randmikrofon während eines Dialogs festhalten',
      cfgAec: 'Echokompensation (AEC)',
      cfgAecSub: 'zieht die eigene Wiedergabe des Geräts ab — Wachwort und Dialoge',
      cfgNoiseSuppression: 'Rauschunterdrückung',
      cfgNoiseSuppressionSub: 'DTLN-Entrauschung nur auf dem Audio für die Spracherkennung — hilft gegen Lüfter und Brummen, nicht gegen Sprache aus dem Fernseher',
      cfgAecDelay: 'AEC-Verzögerung',
      cfgAecTail: 'AEC-Filterlänge',
      cfgAecTailSub: 'Filterlänge — verbleibender Verzögerungsfehler plus Raumhall',
      cfgAecTailHw: 'fest auf 64 ms — dieses Gerät hat eine Echo-Referenz in Hardware',
      cfgWakeClips: 'Wakeword-Proben sichern',
      cfgWakeClipsSub: 'legt Ausschnitte zum Nachhören im Reiter „Aktivität" ab',
      cfgWakeClipsOff: 'geht nur, wenn das Wakeword auf dem Controller erkannt wird',
      cfgWakeClipScore: 'Mindestwert einer Probe',
      cfgWakeClipScoreSub: 'niedriger fängt mehr Beinahe-Treffer ein, aber auch mehr gewöhnliche Sprache',
      cfgWakeSound: 'Weckton',
      cfgWakeSoundSub: 'ein kurzer aufsteigender Ton, wenn der Echo das Wakeword hört',
      cfgNoWakeCue: 'braucht neuere Firmware auf diesem Echo',
      cfgWakeSoundLevel: 'Lautstärke des Wecktons',
      cfgLevelQuiet: 'Leise',
      cfgLevelMedium: 'Mittel',
      cfgLevelLoud: 'Laut',
      cfgEchoReference: 'Echo-Referenz',
      cfgSaveUtterances: 'Sprachaufnahmen sichern',
      cfgSaveUtterancesSub: 'behält das Mikrofon-Audio der letzten 10 Dialoge auf dem Server — unter Dialoge abspielen oder herunterladen',
      cfgRing: 'Ring',
      cfgRingDesc: 'Farben des LED-Rings während eines Gesprächs — der volle Ring beim Zuhören und der Denk-Läufer. Der rote Stummring und der cyanfarbene Lautstärkebogen ändern sich nie; Rot heißt immer, dass die Mikrofone aus sind.',
      cfgDecay: 'Abfall',
      cfgDecaySub: 'wie schnell er fällt — höher zeichnet einzelne Silben nach',
      cfgAttack: 'Anstieg',
      cfgAttackSub: 'wie schnell er bei einer Spitze steigt',
      cfgGamma: 'Gamma',
      cfgGammaSub: 'Kontrast — höher macht den Ausschlag sichtbarer',
      cfgFloor: 'Grundhelligkeit',
      cfgFloorSub: 'Helligkeit bei Stille; 0 = zwischen den Wörtern ganz dunkel',
      cfgReference: 'Bezugspegel',
      cfgReferenceSub: 'Lautsprecherpegel, der voller Helligkeit entspricht — niedriger = empfindlicher',
      cfgCurve: 'Kurve',
      cfgCurveSub: 'unter 1 holt leise Konsonanten ins Bild',
      cfgAdvanced: 'Erweitert',
      cfgAdvancedDesc: 'Alles hier wirkt nur auf begrenzte Dialoge per Tastendruck — außer der Einstellung zur Aktionstaste, die entscheidet, ob ein Tippen überhaupt einen Dialog startet. Dialoge per Wachwort streamen durchgehend: Home Assistants VAD setzt ihr Ende, und der Controller schließt versehentliche Weckrufe nach 5 s Stille gegenüber dem gemessenen Grundrauschen des Raums — keine dieser Einstellungen berührt also den Wachwort-Pfad.',
      cfgTapSendsEvent: 'Tippen sendet ein Ereignis',
      cfgMultiTapWindow: 'Mehrfachtipp-Fenster',
      cfgMultiTapWindowSub: '0 = aus. Fasst schnelle Tipper zu Doppel- und Dreifachtipp zusammen, um den Preis, jeden Tipp um diese Zeit zu verzögern. Braucht „Tippen sendet ein Ereignis“',
      cfgConsolePassword: 'Konsolen-Passwort',
      cfgConsoleIdleTimeout: 'Konsolen-Leerlaufzeit',
      cfgAgc: 'Automatische Aussteuerung (AGC)',
      cfgAgcSub: 'gleicht Sprache in Tastendruck-Dialogen aus; nie den Wachwortstrom',
      cfgThreshold: 'Schwelle',
      cfgThresholdSub: 'RMS darüber gilt als Sprache (Einheiten vor der Verstärkung)',
      cfgSpeechGate: 'Sprach-Tor',
      cfgSpeechGateSub: 'nötige Sprache zum Öffnen',
      cfgSilenceGate: 'Stille-Tor',
      cfgSilenceGateSub: 'nötige Stille zum Schließen',
      cfgBluetooth: 'Bluetooth',
      cfgBluetoothDesc: 'Macht das Gerät zu einem Bluetooth-Proxy für Home Assistant: es hört passiv auf BLE-Aussendungen (Anwesenheits-Beacons, Temperaturfühler) und reicht sie als eigenes ESPHome-Gerät an HA weiter — unabhängig vom Sprachassistenten. Das Einschalten schaltet den Bluetooth-Chip des Dots dauerhaft von Androids Stack weg (Koppeln als Bluetooth-Lautsprecher, von Revoice nie benutzt, ist danach nicht mehr möglich).',
      cfgBluetoothProxy: 'Bluetooth-Proxy',
      cfgBluetoothProxySub: 'passiver BLE-Scan → HA (Bermuda, BLE-Sensoren)',
      cfgBluetoothConnect: 'Verbindungen erlauben',
      cfgBluetoothConnectSub: 'Der Proxy geht in HA offline, bis du seinen Schlüssel einträgst',
      cfgBluetoothConnectNeedsFw: 'Braucht neuere Firmware auf diesem Echo',
      cfgStreaming: 'Streaming',
      cfgStreamingDesc: 'Protokolle, die der Echo selbst spricht, ohne Controller dazwischen. Die Musik erreicht den Lautsprecher direkt von der Quelle, läuft also über einen Neustart des Controllers hinweg weiter — und sie wird auf dem Gerät mit der Stimme gemischt, eine gesprochene Frage senkt sie also ab, statt sie anzuhalten. Eine Sprachanfrage über Home Assistant gewinnt immer: der Echo verlässt die Gruppe, spielt das Angefragte, und kehrt nicht von selbst zurück.',
      cfgSpotifyName: 'Spotify-Name',
      cfgAirplayName: 'AirPlay-Name',
      cfgSendspin: 'Sendspin',
      cfgSpotifyConnect: 'Spotify Connect',
      cfgAirplay: 'AirPlay',
      cfgAirplayVolume: 'AirPlay-Lautstärke steuert diesen Echo',
      cfgAirplayVolumeSub: 'der Regler am Telefon setzt die eigene Lautstärke des Echo und lässt den Ring aufleuchten, statt im AirPlay-Empfänger heruntergeregelt zu werden, wo es sonst niemand sieht. Beachte: dieser Echo hat EINE Lautstärke — drehst du AirPlay leiser, ist auch die nächste Antwort des Assistenten leiser. Wirkt, sobald AirPlay das nächste Mal startet',
      cfgSpotifyVolume: 'Spotify-Lautstärke steuert diesen Echo',
      cfgSpotifyVolumeSub: 'der Regler in der Spotify-App setzt die eigene Lautstärke des Echo und lässt den Ring aufleuchten, statt in librespot heruntergeregelt zu werden, wo es sonst niemand sieht. Beachte: dieser Echo hat EINE Lautstärke — drehst du Spotify leiser, ist auch die nächste Antwort des Assistenten leiser. Wirkt, sobald Spotify Connect das nächste Mal startet',

      // -- Configuration, capability reasons --
      cfgActionButton: 'Aktionstaste',
      cfgBothCompare: 'Beide (vergleichen)',
      cfgDeleteFailed: 'Löschen fehlgeschlagen',
      cfgUploadFailed: 'Hochladen des Modells fehlgeschlagen',
      cfgTurnProcessing: 'Dialogverarbeitung',
      cfgControllerAddress: 'Controller-Adresse',
      cfgEndpointsScoped: 'wird für die ganze Flotte im Flotten-Tab „Konfiguration" gesetzt',
      cfgEndpointsSub: 'für Echos, die diesen Controller nicht per mDNS finden — ein VLAN oder ein Tunnel. Der Reihe nach versucht, danach mDNS. Beim Speichern an verbundene Echos geschrieben, an die übrigen beim nächsten Verbinden; wirksam ab dem nächsten Verbindungsaufbau. Braucht Firmware v2.16.0 oder neuer.',
      cfgEndpointsNone: 'keine — nur mDNS',
      cfgEndpointHost: 'IP oder Hostname',
      cfgEndpointPort: 'Port',
      cfgEndpointTlsPort: 'TLS-Port',
      cfgEndpointTlsPortTitle: 'TLS-Port (0 = unverschlüsselt)',
      cfgStreamReply: 'Sprechen, während die Antwort entsteht',
      cfgStreamReplySub: 'schneller mit einem flotten Modell; ein langsames kann stocken',
      linkNow: 'jetzt',
      cfgUsbConsole: 'USB-Konsole',
      cfgMissingFile: 'Datei fehlt',
      cfgNotInstalled: 'nicht installiert',
      cfgPerDevice: 'pro Gerät',
      cfgNoAirplayRx: 'braucht neuere Firmware auf diesem Echo — er hat keinen AirPlay-Empfänger',
      cfgNoSendspin: 'braucht neuere Firmware auf diesem Echo — er hat keinen Sendspin-Client',
      cfgNoSpotify: 'braucht neuere Firmware auf diesem Echo — er hat keinen Spotify-Endpunkt',
      cfgNoTapEvent: 'braucht neuere Firmware auf diesem Echo — er hat kein Aktionstasten-Ereignis, das ein Tippen auslösen könnte',
      cfgNoOnDevice: 'braucht neuere Firmware auf diesem Echo — vorerst hört der Controller',
      cfgNoHwRef: 'braucht neuere Firmware auf diesem Echo — der Software-Abgriff ist seine einzige Quelle',
      cfgFireosFleet: 'jedes Gerät dieser Flotte läuft auf FireOS, das für den USB-Zugang adb benutzt — diese Einstellung würde nichts bewirken',
      cfgRefAuto: 'erkennt den Hardware-Rückweg und fällt sonst auf den Software-Abgriff zurück',
      cfgRefHwNote: 'nicht benutzt — dieses Gerät hat eine Hardware-Echo-Referenz',
      cfgRefHw: 'fest auf den Wiedergabe-Rückweg in der Mikrofonaufnahme — nichts zu kompensieren, aber ein Board ohne ihn kompensiert gar nichts',
      cfgRefSw: 'fest auf den Abgriff beim Schreiben zum Lautsprecher — nutzt die AEC-Verzögerung oben und konvergiert nach jeder Lautstärkeänderung neu',
      cfgAecDelaySub: 'Ausgleich der Latenz vom Schreiben bis zum Ohr',
      cfgOnDeviceOn: 'der Echo entscheidet — kein Netzwerksprung, bevor er dich hört, und es funktioniert über einen Neustart des Controllers hinweg weiter. Der Controller bewertet weiterhin mit, unter Dialoge siehst du also, ob beide einer Meinung waren',
      cfgOnDeviceShadow: 'der Echo bewertet neben dem Controller mit und meldet, was er gehört hätte, ohne danach zu handeln — vergleiche es unter Dialoge, bevor du dich darauf verlässt',
      cfgSpotifySub: 'der Echo erscheint in der Spotify-App als Lautsprecher und spielt direkt von dort, ohne Home Assistant dazwischen',
      cfgAirplaySub: 'der Echo erscheint in der AirPlay-Liste und spielt direkt von Telefon oder Mac',
      devAirplayFlavour: 'AirPlay-Fassung',
      devAirplayClassic: 'klassisches AirPlay',
      devAirplayFlavourPending: 'die Einstellung verlangt die andere; sie greift beim nächsten Neustart des Empfängers',
      devAirplayUnknownFlavour: 'der installierte Empfänger sagt nicht, welche er ist',
      devAirplay2Ok: 'AirPlay 2 — Uhr läuft',
      devAirplay2ClockDown: 'AirPlay 2 — UHR LÄUFT NICHT, der Ton wird nicht synchron. Startversuche',
      devAirplay2NoClock: 'AirPlay 2 — kein Uhren-Daemon, der Ton wird nicht synchron',
      devAirplay2ClockUnknown: 'AirPlay 2 — Uhrzustand unbekannt, noch keine Meldung',
      devAirplay2RxDown: 'AirPlay 2 ausgewählt — der Empfänger selbst läuft nicht',
      devAirplay2RxDownNoClock: 'AirPlay 2 ausgewählt — kein Uhren-Daemon, und der Empfänger selbst läuft nicht',
      cfgAirplay2: 'AirPlay 2 benutzen',
      cfgAirplay2Sub: 'etwa eine halbe Sekunde Verzögerung statt etwa zwei, Aufnahme in die Home-App und Synchronisation mit anderen AirPlay-2-Lautsprechern. Ein zweites Empfänger-Programm — zurückschalten kostet nichts. Bisher auf keiner echten Hardware gelaufen',
      cfgNoAirplay2: 'braucht neuere Firmware auf diesem Echo — er kann nur den klassischen Empfänger fahren',
      cfgAirplay2Coming: 'der Empfänger ist noch nicht auf diesem Echo — ihn zu holen ist genau das, was dieser Schalter auslöst. Bis dahin läuft klassisches AirPlay weiter',
      cfgAirplay2NeedsAirplay: 'erst AirPlay anschalten — dies wählt nur, welchen Empfänger es fährt',
      cfgAirplay2FireOS: 'unter FireOS nicht möglich: Jede AirPlay-2-Sitzung öffnet Ports, die erst zur Laufzeit feststehen, und FireOS blockt sie — die Sitzung kommt zustande und bleibt still. Braucht emOS',
      cfgNameScoped: 'pro Gerät setzen — zwei Echos, die denselben Namen ankündigen, machen die Auswahlliste unbrauchbar',
      cfgAirplayNameSub: 'wie DIESER Echo in der AirPlay-Liste heißt. Leer nimmt die Gerätebezeichnung',
      cfgSpotifyNameSub: 'wie DIESER Echo in der Spotify-App heißt. Leer nimmt die Gerätebezeichnung',
      cfgTapEventSub: 'ein Tippen löst das HA-Aktionstasten-Ereignis aus, statt einen Dialog zu starten — Halten löst weiterhin „long“ aus; die Taste kann eine Antwort dann nicht mehr abbrechen. Ein Tippen passiert leicht versehentlich, und die Taste ist nicht authentifiziert — hänge zerstörerische Automatisierungen deshalb an „long“',
      cfgConsolePasswordSub: 'fragt nach, bevor die serielle USB-Konsole eine Root-Shell herausgibt. Gilt nur für emOS-Geräte — FireOS benutzt adb. Flottenweit, und beim Speichern sofort an jedes verbundene Gerät geschickt; ein Gerät, das offline ist, holt es beim nächsten Verbinden nach. Es zu vergessen kostet ein Neuflashen, nicht das Gerät.',
      cfgConsoleTimeoutSub: 'Minuten ohne Tastendruck, bis sich die USB-Konsole abmeldet, 0–90. 0 = nie. Ein langer Befehl wird nicht unterbrochen — nur ein untätiger Prompt.',
      cfgSendspinSub: 'direkt Music-Assistant-Gruppen beitreten — synchronisiertes Multiroom, ohne Umweg über den Controller. Der Echo erscheint nach dem Einschalten als Lautsprecher in Music Assistant',

      // -- Configuration, remaining prose --
      cfgDuckDepthSub: 'wie weit die Musik unter einer Sprachantwort absinkt — sie läuft weiter, statt anzuhalten',
      cfgNoMix: 'braucht Firmware, die Musik und Stimme mischt (v2.10.0+)',
      cfgHoldoffSub: 'wie lange der HA-Sensor „Audio“ nach dem letzten Ton an bleibt — überbrückt die Lücke zwischen einer Antwort und der Ansage danach, damit ein darauf automatisierter Verstärker den Eingang nicht hin- und herschaltet',
      cfgNoAudioState: 'braucht Firmware, die meldet, was ihre Musikebene abspielt',
      cfgRefDetected: 'erkannt: nutzt den Hardware-Rückweg auf diesem Echo',
      cfgOwwControllerOnly: 'der Controller hört zu; der Echo streamt nur Audio',
      cfgVolumeNote: 'Die Lautstärke wird pro Gerät gemerkt und nach einem Neustart wiederhergestellt. Ändern kannst du sie über Home Assistant oder die Tasten am Gerät; der aktuelle Pegel steht im Reiter Status.',
      cfgBassGuardNote: 'Der Lautsprecher kann die tiefsten Frequenzen nicht wiedergeben, und sie hinzuschicken kostet Membranhub, der alles darüber verwäscht. Sie herauszunehmen ist das, was die Mitten sauber hält. Die Änderung ist absichtlich unauffällig, und es gibt keinen Grund, sie abzuschalten.',
      cfgJackBypass: 'Schutz am Klinkenausgang aussetzen',
      cfgJackBypassSub: 'aus, solange etwas eingesteckt ist — für Verstärker oder Aktivboxen',
      cfgNoJackBypass: 'braucht Firmware, die ihren Klang selbst formt, und ein Gerät mit Klinkenerkennung',
      cfgJackBypassNote: 'Der Lautsprecherschutz ist auf den kleinen Treiber im Echo abgestimmt und nimmt fast alles unter 160 Hz heraus: 28 dB bei 31,5 Hz, 19 dB bei 63 Hz. Mit einem Stecker in der Buchse liegt dieser Treiber gar nicht mehr im Signalweg, an einem richtigen Verstärker ist der Schutz also nur noch ein Filter — und das klingt nach Mitten ohne Tiefe. Standardmäßig aus, weil an der Hardware nicht bestätigt ist, dass der interne Treiber mit Stecker wirklich stumm ist; falls nicht, bekommt er ungefilterten Bass ab. Zum Einschalten zuerst die externen Boxen ausschalten und auf das Echo selbst hören: kommt daraus Bass, diese Einstellung wieder ausschalten.',
      cfgOwwRuntimeNote: 'Braucht die Wachwort-Laufzeit auf diesem Echo (Reiter Updates) — kostet im Betrieb etwa 0,4 eines Kerns.',
      cfgRingMeterNote: 'Während eine Antwort läuft, pulsiert der Ring mit dem aktuellen Lautsprecherpegel. Diese Werte bestimmen, wie stark er pulsiert — das Gerät zeichnet ihn selbst, Änderungen wirken also ab der nächsten Antwort ohne Neustart. Die Vorgaben sind auf Sprache abgestimmt; für einen kräftigeren Ring Abfall und Gamma anheben, für einen ruhigeren senken.',
      cfgLibrespotMissing: 'librespot ist auf diesem Echo nicht installiert',
      cfgShairportMissing: 'shairport-sync ist auf diesem Echo nicht installiert',

      // -- Settings shell --
      settingsTabConfig: 'Konfiguration',
      settingsTabUsers: 'Benutzer',
      settingsTabAccount: 'Konto',
      settingsTabSupport: 'Support',
      settingsTabSystem: 'System',
      saving: 'Speichern …',
      save: 'Speichern',
      saveWindow: 'Fenster speichern',
      savePushFleet: 'Speichern und an die Flotte schicken',
      revert: 'Verwerfen',
      loading: 'Lädt …',
      cfgAddEndpoint: 'Adresse hinzufügen',
      sysIntro: 'Einstellungen dieses Controllers. Nichts davon geht an ein Gerät.',
      sysUpdates: 'Updates',
      sysCheckGithub: 'Bei GitHub nach Updates sehen',
      sysHowOften: 'Wie oft',
      sysHours: 'Stunden',
      sysHowOftenSub: 'Wie lange der Controller zwischen zwei Abfragen wartet. Firmware, emOS und Controller-Releases kommen in einer einzigen Anfrage.',
      sysChecksOff: 'Der Controller baut keine Verbindung zu GitHub im Hintergrund auf, und es werden keine Release-Informationen angezeigt. „Jetzt prüfen" im Updates-Tab eines Geräts funktioniert weiterhin.',
      sysDevices: 'Geräte',
      sysApproval: 'Freigabe neuer Geräte',
      sysApprovalSub: 'Streng hält ein unbekanntes Gerät zurück, bis du es freigibst. Automatisch gibt alles frei, was sich verbindet.',
      sysApproveByHand: 'Von Hand freigeben',
      sysApproveAuto: 'Automatisch freigeben',
      sysSessions: 'Sitzungen',
      sysSignInExpiry: 'Anmeldung läuft ab nach',
      sysDays: 'Tagen',
      sysSignInExpirySub: 'Wie lange eine Dashboard-Anmeldung gilt. Bestehende Sitzungen behalten die Gültigkeit, mit der sie ausgestellt wurden.',
      sysReleaseSource: 'Release-Quelle',
      sysGithubRepo: 'GitHub-Repository',
      sysGithubRepoSub: 'Woher Firmware- und emOS-Releases geholt werden. Nur ändern, wenn du einen Fork betreibst.',
      listenNowPrivate: 'Jetzt: hört privat zu — nichts verlässt diesen Echo, bis er das Wakeword hört',
      listenNowButtonOnly: 'Jetzt: nur per Taste',
      listenNowStreaming: 'Jetzt: sendet dauerhaft an den Controller',
      listenNowDiagnostic: 'Jetzt: sendet dauerhaft (Diagnose)',
      listenNowStreamingWhy: 'Jetzt: sendet dauerhaft',
      listenNowStreamingShort: 'Jetzt: sendet',
      listenNowPrefix: 'Jetzt',
      listenNotReported: 'noch nichts gemeldet',
      fleetStreamsOne: 'von 1 Echo sendet dauerhaft',
      fleetStreamsMany: 'Echos senden dauerhaft',
      fleetNotReported: 'noch nichts gemeldet',
      settingsFleetBlurb: 'Standardkonfiguration für alle Geräte, sofern sie nicht pro Gerät überschrieben wird.',
      scopeController: 'Controller',
      scopeSpeaker: 'Lautsprecher',
      scopeDevice: 'Gerät',
      scopeButtonTurns: 'nur Tastendialoge',
      eqPresetFlat: 'Neutral',
      eqPresetSpeech: 'Sprache',
      eqPresetMusic: 'Musik',

      sentence(s) {
        const w = n => WORDS.de[n] || String(n);
        if (!s.approved) return s.pending ? 'Etwas Neues wartet auf dich.'
                                          : 'Noch keine Geräte.';
        if (!s.online)   return s.approved === 1 ? 'Dein Gerät ist offline.'
                                                 : 'Alle Geräte sind offline.';
        const clauses = [];
        if (s.active)  clauses.push([s.active,  'hört zu', 'hören zu']);
        if (s.playing) clauses.push([s.playing, 'spielt Musik', 'spielen Musik']);
        if (!clauses.length) {
          return s.online === 1 ? 'Ein Gerät ist bereit.'
                                : `${cap(w(s.online))} Geräte sind bereit.`;
        }
        // German drops the noun in the second clause to a bare pronoun —
        // "eines", "zwei davon" — where English drops it to a number. Same
        // idea, different word, which is exactly why this is not a template.
        return clauses.map(([n, one, many], i) => {
          if (i === 0) {
            return n === 1 ? `Ein Gerät ${one}` : `${cap(w(n))} Geräte ${many}`;
          }
          return n === 1 ? `eines ${one}` : `${w(n)} davon ${many}`;
        }).join(', ') + '.';
      },

      exception(bits) {
        return bits.length ? bits.join(' · ') : 'Nichts zu tun';
      },
      offlineFor(name, duration) { return `${name} offline ${duration}`; },
      moreOffline(n) { return `${n} weitere offline`; },
      waitingForApproval(n) { return `${n} wartet auf Freigabe`; },
      // Ohne Nennung einer Spur, weil hier jetzt auch emOS-Updates gezählt
      // werden (#255): ein Gerät mit aktueller Firmware und veraltetem emOS
      // wurde als „auf älterer Firmware" beschrieben, was falsch ist und zum
      // falschen Knopf schickt.
      withUpdates(n) { return `${n} mit Updates`; },
      updatesUnknownCount(n) {
        return `${n} ${n === 1 ? 'Gerät' : 'Geräte'} ${n === 1 ? 'konnte' : 'konnten'} `
             + `nicht geprüft werden — das heißt nicht, dass alles aktuell ist.`;
      },
      updateTracks: { firmware: 'Firmware', emos: 'emOS' },
      updatesWaiting(tracks) { return `Update verfügbar: ${tracks}`; },
      updatesUnreadable(tracks) {
        return `Nicht lesbar: ${tracks}. Unbekannt, nicht aktuell.`;
      },
      updatesNoneWaiting: 'Auf diesem Gerät ist alles aktuell',
      behindCount(updates, total) {
        return `${updates} von ${total} ${total === 1 ? 'Gerät' : 'Geräten'} `
             + `${updates === 1 ? 'läuft' : 'laufen'} auf einer älteren Version. `
             + 'Ein Update startet das Gerät neu.';
      },
      volumeInline: 'Pegel',

      ago: {
        seconds(n) { return `vor ${n} s`; },
        minutes(n) { return `vor ${n} min`; },
        hours(n)   { return `vor ${n} h`; },
        days(n)    { return `vor ${n} d`; },
      },

      since: {
        justNow: 'gerade eben',
        minutes(n) { return `seit ${n} Minuten`; },
        hours(n)   { return `seit ${n} Stunden`; },
        days(n)    { return `seit ${n} Tagen`; },
        unknown:   'seit unbekannter Zeit',
      },
    },
  };

  const SUPPORTED = ['en', 'de'];

  // The stored choice wins permanently once made, exactly as the theme does:
  // somebody who picks English at their desk does not want it flipping
  // because a different browser reports a different locale.
  function initialLang() {
    try {
      const saved = localStorage.getItem('em-lang');
      if (SUPPORTED.indexOf(saved) >= 0) return saved;
    } catch (e) { /* private mode */ }
    const nav = (global.navigator && (navigator.language || navigator.userLanguage)) || 'en';
    return nav.toLowerCase().indexOf('de') === 0 ? 'de' : 'en';
  }

  let current = initialLang();
  const subs = new Set();

  // A missing key falls back to English rather than rendering `undefined`,
  // because a half-translated build should show the English word and not a
  // gap — the gap is what ships unnoticed.
  //
  // And a key English has never heard of falls back to the key, because the
  // alternative is `undefined` and the caller usually does something to it.
  // On 2026-12-29 one reached `.toUpperCase()` in the device tile and blanked
  // the whole dashboard; the key is an ugly word on screen and nothing else.
  // Both languages are held to the same key set by
  // tests/fleet_summary.test.mjs, so this only fires when the HTML and the
  // bundle come from different builds — which is what an image overlay does.
  function t(key) {
    const v = STRINGS[current][key];
    if (v !== undefined) return v;
    const en = STRINGS.en[key];
    return en === undefined ? key : en;
  }

  global.EM_I18N = {
    get lang() { return current; },
    supported: SUPPORTED,
    t,
    strings() { return STRINGS[current]; },
    en() { return STRINGS.en; },
    set(lang) {
      if (SUPPORTED.indexOf(lang) < 0 || lang === current) return;
      current = lang;
      try { localStorage.setItem('em-lang', lang); } catch (e) { /* private mode */ }
      try { document.documentElement.setAttribute('lang', lang); } catch (e) {}
      subs.forEach(fn => { try { fn(lang); } catch (e) { console.error(e); } });
    },
    subscribe(fn) { subs.add(fn); return () => subs.delete(fn); },
  };

  try { document.documentElement.setAttribute('lang', current); } catch (e) {}
// `globalThis` rather than `this`: this file is loaded as a classic script
// in both pages, and ALSO imported by tests/fleet_summary.test.mjs, where
// module scope makes `this` undefined. Every DOM and storage access above
// is inside a try/catch for the same reason — off a page there is no
// document, and a ReferenceError is what that looks like.
})(typeof globalThis !== 'undefined' ? globalThis : this);
