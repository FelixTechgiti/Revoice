"""
Config sections — the unit of fleet-vs-device scoping.

A device used to be all-or-nothing: `use_global_config` was one boolean, so
you either inherited the entire fleet config or overrode every key of it.
That got unwieldy as the config grew — wanting a device-specific ring scene
meant forking its mic gain, wake threshold and EQ too, and they then stopped
tracking fleet changes forever.

Scoping is now per section. A device stores the SET of sections it overrides;
its effective config is the fleet config with the device's own values layered
over it for those sections only. Everything else keeps following the fleet.

This module is the single source of truth for which key belongs to which
section. `controller/static/dashboard.jsx` carries a mirror of SECTIONS for
rendering, and tests/test_config_sections.py fails if the two drift or if any
config key ends up belonging to no section.
"""

# Section id → (display label, config keys). Ids are stored in the DB, so
# they are API surface: renaming one needs a migration. Labels are display
# only and must match the dashboard Stage titles.
SECTIONS: dict[str, dict] = {
    "playback": {
        "label": "Playback",
        "keys": ["eqBands", "eqLoudness", "duckDb", "responseLevel",
                 "limiterEnabled", "limiterThreshold", "limiterRelease",
                 "bassGuardEnabled", "bassGuardDb", "bassGuardJackBypass",
                 "audioHoldoffMs", "streamReply", "volumeButtonSound"],
    },
    "wakeword": {
        "label": "Wake word",
        "keys": [
            "owwModel", "owwThreshold", "owwModel2", "owwThreshold2", "owwSpeexNs",
            "bargeInEnabled", "bargeInThreshold", "wakeArbitrationMs",
            "owwOnDevice", "wakeSound", "wakeSoundLevel", "followUpTimeoutS",
            "wakeClipCapture", "wakeClipMinScore", "wakeClipKeep",
        ],
    },
    "microphones": {
        "label": "Microphones",
        "keys": [
            "adcMicpga", "adcDigitalGain", "micGainDb",
            "beamformingEnabled", "beamAngle", "wakeMic",
            "aecEnabled", "aecDelayMs", "aecTailMs", "aecRefSource", "nsAsr",
            "saveUtterances",
        ],
    },
    "ring": {
        "label": "Ring",
        "keys": [
            "ledScene", "ledListenColor", "ledThinkColor",
            "ledFestive", "remoteVolumeArc",
            "meterAttack", "meterDecay", "meterFloor",
            "meterGamma", "meterRef", "meterCurve",
        ],
    },
    "advanced": {
        "label": "Advanced",
        "keys": [
            "agcEnabled", "vadThreshold", "vadSpeechMs", "vadSilenceMs",
            # Already the button-turn section; these decide whether they happen.
            "buttonSingleTapEvent", "buttonMultiTapMs",
            # Fleet-level in practice: a per-device console password would be a
            # management problem with no upside. It sits in a section like
            # every other key because the partition has to stay total.
            "consolePassword", "consoleTimeoutMin",
            # Fleet-only (FLEET_KEYS): shown here, never overridden per device.
            "controllerEndpoints",
        ],
    },
    # Its own section rather than a line in playback, on playback's own
    # stated boundary: playback is how audio sounds once it arrives, and
    # this is WHAT is played. One key today; the alarm's other numbers
    # (MAX_RING_S, BURST_GAP_S) are deliberately not settings.
    "timers": {
        "label": "Timers",
        "keys": ["timerSound"],
    },
    "bluetooth": {
        "label": "Bluetooth",
        "keys": ["bleProxyEnabled", "bleProxyConnections"],
    },
    "sendspin": {
        "label": "Sendspin",
        "keys": ["sendspinEnabled", "sendspinUnpaired"],
    },
    # Streaming protocols the DEVICE speaks for itself, with no controller
    # hop. Its own section rather than a line in playback: playback is about
    # how audio sounds once it arrives, and this is about where it comes
    # from — and a device overriding one has no reason to override the
    # other.
    "streaming": {
        "label": "Streaming",
        "keys": ["spotifyEnabled", "spotifyName",
                 "airplayEnabled", "airplay2Enabled", "airplayName",
                 "airplayVolumeControl", "spotifyVolumeControl"],
    },
}

# Keys that live in the config dict but are NOT user-facing settings, and so
# belong to no section and are never fleet-inherited.
#
# startupVolume is persisted device STATE wearing a config key's clothes: the
# controller writes it automatically from every volume_state report, and the
# device re-applies it via SeedVolume on the first config push per run. That
# round trip is what makes volume survive a reboot, so the key has to stay —
# but it is not something you set, and it was never meaningfully editable
# (SeedVolume ignores later pushes, so the old dashboard slider did nothing
# until the device restarted and was overwritten by any real volume change).
# Fleet default 85 still does one real job: the starting point for a device
# that has never reported.
# idleRing/idleRingBrightness are the same shape one step further along: the
# ring's resting colour is set from Home Assistant's light entity and written
# back here so it survives a restart, exactly as a volume change is. Not
# fleet-inherited, for the reason volume is not — "every Echo in the house
# turns the same colour when one of them is told to" is not a fleet default,
# it is a bug — and deliberately not on a dashboard Stage: two controls owning
# one value is how they drift.
STATE_KEYS: frozenset[str] = frozenset({
    "startupVolume", "idleRing", "idleRingBrightness", "idleEffect",
})

# Keys that ARE user-facing settings but can never be inherited from the
# fleet, because their whole job is to tell two devices apart.
#
# A Spotify or AirPlay name is what the Echo calls itself in somebody's app.
# Set one at fleet level and every Echo in the house announces the SAME name,
# which does not make the picker ambiguous so much as useless — and it is not
# an edge case, it is what happens the moment a second device exists. The
# section they live in (`streaming`) is still the right home for the toggles
# beside them: whether an Echo runs Spotify Connect at all is exactly the kind
# of thing a fleet decides together.
#
# Distinct from STATE_KEYS on purpose, though the merge treats them the same.
# STATE_KEYS are not settings at all — they are hardware state the device
# writes back, and no dashboard control owns them. These are settings somebody
# types, and the dashboard must show them as device-scoped rather than
# silently ignoring a fleet value that was entered in good faith.
DEVICE_ONLY_KEYS: frozenset[str] = frozenset({"spotifyName", "airplayName"})

# Keys that belong to a section for display but are never overridden per
# device: every device takes the fleet's value, whatever its scoping.
#
# controllerEndpoints is where Echos look for THIS controller. One device
# holding a different list is a device that goes somewhere else when its link
# drops, and nobody reading the fleet setting would know.
FLEET_KEYS: frozenset[str] = frozenset({"controllerEndpoints"})

# The opposite: keys that are ONLY ever one device's, set on that device by
# name and never inherited from the fleet, whatever the fleet holds. SSH is
# remote root on one Echo, so a fleet value must never be able to turn it on
# everywhere. Written only by POST /api/devices/{id}/ssh; a device without
# its own value gets DEVICE_KEY_DEFAULTS, which is off. wakeClipUpload sends
# audio from before each wake, so it too is one Echo's, by name
# (POST /api/devices/{id}/wake_clip).
DEVICE_KEY_DEFAULTS: dict = {"sshEnabled": False, "sshAuthorizedKeys": "",
                             "wakeClipUpload": False}
DEVICE_KEYS: frozenset[str] = frozenset(DEVICE_KEY_DEFAULTS)

SECTION_IDS: tuple[str, ...] = tuple(SECTIONS)


def keys_for(section_ids) -> set[str]:
    """Every config key a device overriding these sections may set. Unknown
    ids ignored; FLEET_KEYS are never included."""
    out: set[str] = set()
    for sid in section_ids or ():
        section = SECTIONS.get(sid)
        if section:
            out.update(section["keys"])
    return out - FLEET_KEYS


def storable_keys(section_ids) -> set[str]:
    """
    Every key a DEVICE may hold a value of its own for.

    Three sets, and they are here together because a write path that takes
    only two of them silently discards the third. `keys_for` is the scoped
    part; STATE_KEYS are hardware state the device writes back whatever the
    scoping says; DEVICE_ONLY_KEYS exist precisely because they can never be
    inherited, so gating them on a section is the one thing that must not
    happen to them.

    `merge` already applies all three on the way OUT. It was the way IN that
    applied two — in two places — and the missing third is why a device whose
    Streaming section follows the fleet could not be given a Spotify or
    AirPlay name at all (#332): the POST kept only in-scope keys, the scoping
    write pruned what was left, and nothing reported either.

    Anything deciding what a device's stored config may CONTAIN calls this,
    rather than assembling the union again. A migration that has already run
    keeps whatever expression it ran with.
    """
    # DEVICE_KEYS kam mit dem Sync vom 2026-12-29 dazu (sshEnabled,
    # sshAuthorizedKeys, wakeClipUpload) und gehoert in dieselbe Menge:
    # auch sie koennen nie geerbt werden, also ist ein Abschnitts-Gate
    # genau das, was ihnen nicht passieren darf.
    return keys_for(section_ids) | STATE_KEYS | DEVICE_ONLY_KEYS | DEVICE_KEYS


def normalise(section_ids) -> list[str]:
    """
    Filter to known section ids, in canonical SECTIONS order.

    Stored values survive a controller downgrade/upgrade, so an id we no
    longer recognise must be dropped rather than propagated — otherwise a
    stale id would silently widen or narrow an override.
    """
    if not section_ids:
        return []
    given = set(section_ids)
    return [sid for sid in SECTION_IDS if sid in given]


def merge(global_cfg: dict, device_cfg: dict, section_ids) -> dict:
    """
    Effective config: fleet, with the device's values layered over it for the
    sections it overrides.

    STATE_KEYS always come from the device when present, whatever the section
    scoping says — they are that device's own hardware state, and inheriting
    one from the fleet would mean a device coming back at another room's
    volume.
    """
    effective = dict(global_cfg)
    overridden = keys_for(section_ids)
    for key in overridden:
        if key in device_cfg:
            effective[key] = device_cfg[key]
    for key in STATE_KEYS:
        if key in device_cfg:
            effective[key] = device_cfg[key]
    # DEVICE_ONLY_KEYS never come from the fleet, in EITHER direction (#332):
    # the device's own value applies whether or not it overrides the section,
    # and a device without one gets the empty string rather than the fleet's.
    # Both halves matter — inheriting a name would have every unnamed Echo in
    # the house answering to one name in the Spotify and AirPlay pickers.
    for key in DEVICE_ONLY_KEYS:
        effective[key] = device_cfg.get(key, "")
    for key, default in DEVICE_KEY_DEFAULTS.items():
        effective[key] = device_cfg.get(key, default)
    return effective


def summarise(section_ids) -> str:
    """Dashboard-facing one-liner for the Status panel's Config row."""
    n = len(normalise(section_ids))
    if n == 0:
        return "Fleet"
    return f"Local override ({n} of {len(SECTION_IDS)})"
