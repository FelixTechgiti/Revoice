"""
The sound a finished timer makes, when somebody has chosen their own.

The shipped alert is Home Assistant Voice PE's (`em_timers.ALARM_SOUND_FILE`,
CC BY 4.0), and it stays the default and the fallback. This module is the
store for a replacement: where it lives, what a name may be, and what a file
has to satisfy before it is allowed to become the thing an Echo plays at
06:00 in somebody's kitchen.

Pure, like `em_oww_models`: paths, names and arithmetic, no subprocess and no
aiohttp, so the test environment can import it. The one step that needs
ffmpeg -- proving the file decodes, and converting it once -- is
`transcode_args` here and `asyncio.create_subprocess_exec` at the call site.

**Converted ONCE, at upload.** The ring path reads a local file and decodes
it; a stored file that is already 48 kHz mono means that decode is a straight
read with no resample, which is the property `em_timers` documents about the
shipped sound. Doing it at ring time instead would put a format conversion in
front of an alert whose whole job is to be prompt.

**A missing file falls back to the shipped sound**, and that is a change from
the rule `em_timers` states. "No fallback, a missing sound is a broken build"
is right about a file that ships in the image and wrong about one a person
uploaded and later deleted: the first is a build nobody should run, the
second is a Tuesday. The fallback is resolved in `em_alarm`, which says so at
the call site, and the dashboard reports which sound is actually ringing.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

SOUNDS_SUBDIR = "sounds"

# A stem of letters, digits, underscore, hyphen and dot -- the rule
# em_oww_models uses, for its reason: rewriting an exotic name is how a
# filename stops matching the config value that points at it.
_STEM_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

# What may be uploaded. Containers people actually have, all of which ffmpeg
# decodes. The extension is a hint only -- `problem()` below is what decides,
# because a .wav that is really something else is the ordinary case for a file
# that came off a phone.
ALLOWED_SUFFIXES = (".flac", ".wav", ".mp3", ".ogg", ".opus", ".m4a", ".aac")

# 20 MB, as for a wake model. A 10-second alert is well under 2 MB in any of
# the formats above; the headroom is for somebody uploading a lossless file
# they already had rather than one they prepared.
MAX_SOUND_BYTES = 20 * 1024 * 1024

# What the ring path expects, and what the file is converted to.
SOUND_RATE = 48000
SOUND_CHANNELS = 1

# Length bounds, and both ends are about the ring rather than about the file.
#
# `em_timers.BURST_GAP_S` (0.6 s) is the silence BETWEEN bursts, so a sound
# longer than a few seconds stops being a burst and becomes a track: the gap
# disappears into it and the alert reads as continuous. 10 s is generous for
# an alert and still leaves the gap audible.
#
# The floor is there because a 50 ms click repeated every 0.6 s for up to
# `MAX_RING_S` (15 minutes) is not an alert, it is a fault nobody can place.
MIN_SOUND_SECONDS = 0.2
MAX_SOUND_SECONDS = 10.0


def sounds_dir(db_path: str | None = None) -> Path:
    """
    `sounds/` beside the SQLite DB, as `oww_models/` and `endpoint_bins/`
    are. Absolute, so a stored config value stays valid whatever the
    process cwd is.
    """
    if db_path is None:
        db_path = os.environ.get("DB_PATH", "revoice.db")
    return Path(db_path).resolve().parent / SOUNDS_SUBDIR


def safe_sound_filename(filename: str) -> str | None:
    """
    The sanitised basename an upload is stored under, or None.

    Always ends `.flac`: the file is transcoded on the way in, so the stored
    name states what the file now IS rather than what it arrived as. A
    `beep.mp3` that is stored as FLAC and still called `.mp3` is a file whose
    name lies to the next person who looks in the directory.
    """
    base = os.path.basename(filename or "")
    stem, ext = os.path.splitext(base)
    if ext.lower() not in ALLOWED_SUFFIXES:
        return None
    if not _STEM_RE.match(stem):
        return None
    return stem + ".flac"


def resolve(value: str | None, db_path: str | None = None) -> Path | None:
    """
    The stored `timerSound` value as a path inside the store, or None for
    "use the shipped sound".

    None for an empty value, for a name that would not have been accepted on
    upload, and for a file that is not there -- the three ways somebody ends
    up with a config pointing at nothing, and all three mean the same thing
    to a ringing timer. Never raises: this is consulted while an alarm is
    trying to start.
    """
    if not value:
        return None
    base = os.path.basename(value)
    stem, ext = os.path.splitext(base)
    if ext.lower() != ".flac" or not _STEM_RE.match(stem):
        return None
    directory = sounds_dir(db_path)
    # Containment stated where the path is built, not merely implied by the
    # stem rule above (CodeQL py/path-injection).
    root = os.path.realpath(directory)
    real = os.path.realpath(os.path.join(root, base))
    if not real.startswith(root + os.sep) or not os.path.isfile(real):
        return None
    return Path(real)


def transcode_args(src: str, dst: str) -> list[str]:
    """
    The ffmpeg invocation that proves a file decodes AND normalises it.

    One pass does both: a file that will not decode fails here, before
    anything is stored, which is the same posture `em_oww_check` takes for a
    wake model. `-vn` drops cover art, which is otherwise a video stream that
    makes ffmpeg write something that is not audio.
    """
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
        "-i", src,
        "-vn",
        "-ar", str(SOUND_RATE), "-ac", str(SOUND_CHANNELS),
        # `-f flac` as well as the codec, because the OUTPUT is a temp file
        # and ffmpeg infers the container from the extension. A destination
        # ending `.flac.tmp` is an unknown format and ffmpeg refuses with
        # "Error opening output files: Invalid argument" — which arrives at
        # the caller looking exactly like a file that would not decode, so
        # every upload was rejected with a message blaming the upload. The
        # rename to `.flac` happens after this, deliberately, so the stated
        # format is the only thing that can be right.
        "-f", "flac", "-c:a", "flac",
        "-y", dst,
    ]


def duration_seconds(pcm_bytes: int) -> float:
    """Seconds of 16-bit mono at SOUND_RATE, from a decoded byte count."""
    return pcm_bytes / float(SOUND_RATE * SOUND_CHANNELS * 2)


def length_problem(seconds: float) -> str | None:
    """
    Why this length is not usable as an alert, or None.

    Returns prose because it reaches a person in a dialog, and the number
    they need is the one they have: the length of the file they just chose.
    """
    if seconds < MIN_SOUND_SECONDS:
        return (f"it is {seconds:.2f} s long, under the {MIN_SOUND_SECONDS:g} s "
                f"minimum — a click repeated for up to 15 minutes is not an "
                f"alert")
    if seconds > MAX_SOUND_SECONDS:
        return (f"it is {seconds:.1f} s long, over the {MAX_SOUND_SECONDS:g} s "
                f"maximum — the 0.6 s gap between bursts disappears into a "
                f"sound that long and the alert stops sounding like one")
    return None


def scan(db_path: str | None = None) -> list[dict]:
    """
    What is in the store, newest first. `value` is what goes in `timerSound`.
    """
    directory = sounds_dir(db_path)
    out: list[dict] = []
    try:
        entries = sorted(directory.iterdir())
    except OSError:
        return out
    for p in entries:
        if not p.is_file() or p.suffix.lower() != ".flac":
            continue
        try:
            st = p.stat()
        except OSError:
            continue
        out.append({
            "file": p.name,
            "value": p.name,
            "bytes": st.st_size,
            "mtime": int(st.st_mtime),
        })
    out.sort(key=lambda e: e["mtime"], reverse=True)
    return out


def preview_refusal(*, busy: bool, ringing: bool,
                    speaker_held: bool) -> str | None:
    """
    Why this Echo may not play a preview right now, or None.

    **A preview declines; the alarm interrupts.** That asymmetry is the
    decision, and it is the one thing about this feature worth arguing over.
    An announcement or a chime takes the speaker unconditionally because
    somebody in that room is being told something; a preview is a
    convenience on a config page, usually opened from another room entirely,
    and cutting off a reply or somebody's music to answer "how loud is this
    in there" is a trade nobody asked for. Waiting is not the third option:
    a button that goes quiet and plays a sound in another room two minutes
    later is worse than one that says no.

    **A device that cannot be reached is not asked here at all**, because
    em_state.live already answers that and a second copy of the rule is a
    second truth: the branch would be unreachable from the one caller, and
    an unreachable branch is how a policy quietly stops being enforced.

    Pure so the suite can enumerate it — the live predicates it is fed come
    from Device, which a test cannot build without the voice pipeline.
    """
    if ringing:
        return "alarm_ringing"
    if speaker_held:
        return "speaker_busy"
    if busy:
        return "device_busy"
    return None
