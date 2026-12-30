"""
The timer alarm sound somebody chose, and the ways that choice goes wrong.

The shipped Voice PE sound stays the default and becomes the fallback. What
is new is that a config key can point somewhere else, which creates a class
of failure the old code could not have: a file that was there when it was
chosen and is not there when the timer finishes.

`em_timers` states the old rule — no fallback, a missing sound is a broken
build — and it is right about a file that ships in the image. It cannot
survive a user-supplied one, so the rule now splits, and these tests pin
which half applies where.
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import em_sounds  # noqa: E402


# ── names ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("given, want", [
    ("beep.mp3",        "beep.flac"),
    ("beep.FLAC",       "beep.flac"),
    ("my-alert_2.wav",  "my-alert_2.flac"),
    ("a.opus",          "a.flac"),
])
def test_an_accepted_name_is_stored_as_flac(given, want):
    """
    The file is converted on the way in, so the stored name says what it IS
    rather than what it arrived as. `beep.mp3` holding FLAC is a name that
    lies to the next person who opens the directory.
    """
    assert em_sounds.safe_sound_filename(given) == want


@pytest.mark.parametrize("bad", [
    ".hidden.wav",              # leading dot
    "no-extension",
    "script.sh",                # not audio
    "beep.exe",
    "",
    "x" * 80 + ".wav",          # over the stem bound
])
def test_a_name_that_is_not_audio_or_is_exotic_is_refused(bad):
    assert em_sounds.safe_sound_filename(bad) is None


@pytest.mark.parametrize("given", [
    "../../etc/passwd.wav",
    "/etc/passwd.wav",
    "sub/dir/beep.wav",
    "..\\windows\\beep.wav",
])
def test_a_path_never_becomes_one(given):
    """
    A browser sends whatever the file was called, and on some platforms that
    has included a path. Two safe answers, and which one you get depends on
    the separator: a POSIX path is reduced to its basename (what
    `em_oww_models` does — the stored name is built, not trusted), and a
    Windows one is refused outright, because a backslash is an ordinary
    character here so the stem fails the character rule.

    Both are safe and the test says so rather than picking one, because the
    property that matters is the same either way: nothing that comes back
    can be joined to the store and land outside it.
    """
    got = em_sounds.safe_sound_filename(given)
    if got is None:
        return
    assert got == os.path.basename(got)
    assert "/" not in got and "\\" not in got
    assert not got.startswith(".")
    assert got.endswith(".flac")


# ── resolve: every way of ending up with nothing ────────────────────────────

def test_an_empty_value_means_the_shipped_sound(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    assert em_sounds.resolve("") is None
    assert em_sounds.resolve(None) is None


def test_a_chosen_file_that_is_gone_resolves_to_nothing(tmp_path, monkeypatch):
    """
    The case the old no-fallback rule could not survive: somebody uploads a
    sound, selects it, and later deletes it. A ringing timer cannot act on
    the difference between this and never having chosen one.
    """
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    assert em_sounds.resolve("deleted.flac") is None


def test_a_stored_file_resolves_inside_the_store(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    d = em_sounds.sounds_dir()
    d.mkdir(parents=True)
    (d / "beep.flac").write_bytes(b"not really flac, but present")
    got = em_sounds.resolve("beep.flac")
    assert got is not None and got.name == "beep.flac"
    assert got.parent == d.resolve()


def test_resolve_refuses_to_leave_the_store(tmp_path, monkeypatch):
    """
    The value comes out of the database, which an admin writes — so this is
    defence in depth rather than the only check. It is still stated where
    the path is built, because that is where it can be read.
    """
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    outside = tmp_path / "secret.flac"
    outside.write_bytes(b"x")
    for attempt in ("../secret.flac", "/" + str(outside), "..%2Fsecret.flac"):
        assert em_sounds.resolve(attempt) is None


def test_resolve_never_raises_on_a_hostile_value(tmp_path, monkeypatch):
    """It is consulted while an alarm is trying to start."""
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    for attempt in ("\x00.flac", "." * 300 + ".flac", "\n.flac"):
        assert em_sounds.resolve(attempt) is None


# ── length ──────────────────────────────────────────────────────────────────

def test_duration_is_computed_from_the_wire_format():
    one_second = em_sounds.SOUND_RATE * em_sounds.SOUND_CHANNELS * 2
    assert em_sounds.duration_seconds(one_second) == pytest.approx(1.0)


def test_a_click_is_refused_because_it_rings_for_fifteen_minutes():
    why = em_sounds.length_problem(0.05)
    assert why and "minimum" in why


def test_a_track_is_refused_because_the_gap_disappears_into_it():
    why = em_sounds.length_problem(30.0)
    assert why and "maximum" in why


def test_an_ordinary_alert_length_passes():
    for ok in (0.3, 1.0, 2.5, 9.9):
        assert em_sounds.length_problem(ok) is None


def test_the_bounds_sit_either_side_of_the_shipped_sound():
    """
    The shipped Voice PE sound has to satisfy the rule applied to uploads, or
    the bounds reject the one file everybody already rings with.
    """
    import em_timers
    import subprocess
    # shutil.which first: a missing ffmpeg raises FileNotFoundError out of
    # Popen, BEFORE any returncode exists to check — so the returncode guard
    # below never ran on a machine without it. CI has no ffmpeg (the image
    # does, which is what matters for the feature).
    _ffmpeg_or_skip()
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
         "-i", em_timers.ALARM_SOUND_FILE, "-f", "s16le", "-acodec",
         "pcm_s16le", "-ar", str(em_sounds.SOUND_RATE), "-ac", "1", "-"],
        capture_output=True)
    if out.returncode != 0:
        pytest.skip("ffmpeg unavailable")
    seconds = em_sounds.duration_seconds(len(out.stdout))
    assert em_sounds.length_problem(seconds) is None, (
        f"the shipped sound is {seconds:.2f}s and would be refused on upload")


# ── the transcode ───────────────────────────────────────────────────────────

def test_the_transcode_normalises_to_the_wire_format():
    args = em_sounds.transcode_args("in.mp3", "out.flac")
    assert "-ar" in args and str(em_sounds.SOUND_RATE) in args
    assert "-ac" in args and str(em_sounds.SOUND_CHANNELS) in args
    # Cover art is a video stream; without -vn ffmpeg writes something that
    # is not audio and the ring path plays nothing.
    assert "-vn" in args
    # Never read stdin: this runs under the event loop.
    assert "-nostdin" in args


def test_the_store_sits_beside_the_database(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "sub" / "revoice.db"))
    assert em_sounds.sounds_dir() == (tmp_path / "sub" / "sounds").resolve()


def test_scan_is_empty_rather_than_raising_without_a_store(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    assert em_sounds.scan() == []


def test_scan_reports_newest_first_and_ignores_strays(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "revoice.db"))
    d = em_sounds.sounds_dir()
    d.mkdir(parents=True)
    (d / "old.flac").write_bytes(b"a")
    (d / "new.flac").write_bytes(b"b")
    (d / "leftover.upload").write_bytes(b"c")   # a crashed upload
    (d / "notes.txt").write_bytes(b"d")
    os.utime(d / "old.flac", (1_000_000, 1_000_000))
    os.utime(d / "new.flac", (2_000_000, 2_000_000))
    names = [e["file"] for e in em_sounds.scan()]
    assert names == ["new.flac", "old.flac"]


# ── the fallback, which is where the old rule splits ────────────────────────
#
# em_alarm imports the aiohttp/esphome stack, so these are shape guards on
# the shipped source — the approach the rest of this suite takes for the
# modules the test environment cannot import.

def _alarm_src() -> str:
    import _sources
    return _sources.def_source("alarm_sound_path")


def test_a_chosen_sound_that_is_gone_rings_with_the_shipped_one():
    src = _alarm_src()
    assert "em_sounds.resolve" in src, (
        "alarm_sound_path must go through em_sounds.resolve, which is the "
        "one place that treats every way of having no file as the same")
    assert "em_timers.ALARM_SOUND_FILE" in src, (
        "the fallback is the shipped sound; silence is the worst possible "
        "answer to a timer that finished")


def test_the_decoded_cache_is_keyed_by_file():
    """
    A single cached slot would serve whichever sound rang first to every
    device for the life of the process. The symptom is an Echo that keeps
    playing the sound you just replaced, which reads as a save that did not
    take.
    """
    src = (Path(__file__).resolve().parents[1] / "em_alarm.py").read_text()
    assert '_alarm_pcm_cache: "dict[str, bytes]" = {}' in src, (
        "the alarm PCM cache is not keyed by path")


def test_the_sound_is_mirrored_onto_the_device_not_read_at_ring_time():
    """
    `db.get_effective_device_config` is a blocking read, and the rule is that
    no coroutine calls `db.*` (tests/test_db_off_loop.py). Putting one in
    front of the first burst would also delay an alert whose whole job is to
    be prompt — so the value rides the same mirror the barge threshold does.
    """
    import _sources
    src = _sources.def_source("_ring_timer_alarm")
    assert "device.timer_sound" in src, (
        "the ring loop no longer reads the mirrored value")
    assert "get_effective_device_config" not in src, (
        "the ring path reads the database; mirror the key instead")


# ── the transcode, actually run ─────────────────────────────────────────────
#
# THE regression. `test_the_transcode_normalises_to_the_wire_format` above
# checks the argument list and never runs ffmpeg, and that is exactly how
# much it was worth: the arguments were right about rate, channels and cover
# art, and the command could not produce a file at all.
#
# ffmpeg picks the output CONTAINER from the destination's extension. The
# upload writes to a temp file ending `.flac.tmp` so the rename into place is
# atomic, `.tmp` is not a format ffmpeg knows, and it refused every upload
# with "Error opening output files: Invalid argument" — which reached the
# person as "this file cannot be used as an alert", blaming their file for a
# fault in the command. Found by running the endpoint, with the whole suite
# green.
#
# So this one runs the real thing, into a destination with the real suffix.

def _ffmpeg_or_skip():
    import shutil
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg unavailable")


def _tone(path, seconds=1.0, rate=44100, channels=2):
    """A real encoded file, in a format that is NOT the stored one."""
    import subprocess
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
         "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
         "-ar", str(rate), "-ac", str(channels), "-y", str(path)],
        capture_output=True)
    assert r.returncode == 0, r.stderr.decode()


def test_the_transcode_writes_to_a_temp_suffix_the_upload_actually_uses(tmp_path):
    """
    The destination ends `.flac.tmp`, as `em_routes_sounds` creates it. A
    test that passes a plain `.flac` destination proves nothing about the
    path that runs.
    """
    _ffmpeg_or_skip()
    import subprocess
    src = tmp_path / "in.mp3"
    _tone(src)
    dst = tmp_path / "out.flac.tmp"
    r = subprocess.run(em_sounds.transcode_args(str(src), str(dst)),
                       capture_output=True)
    assert r.returncode == 0, (
        "the transcode cannot write to the suffix the upload uses: "
        + r.stderr.decode(errors="replace").strip())
    assert dst.exists() and dst.stat().st_size > 0


def test_the_stored_file_is_the_wire_format_whatever_went_in(tmp_path):
    """
    The claim the ring path depends on: `em_alarm` decodes with no resample,
    which is only true if the store holds 48 kHz mono.
    """
    _ffmpeg_or_skip()
    import subprocess
    src = tmp_path / "in.mp3"
    _tone(src, seconds=1.2, rate=44100, channels=2)
    dst = tmp_path / "out.flac.tmp"
    subprocess.run(em_sounds.transcode_args(str(src), str(dst)), check=True,
                   capture_output=True)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_name,sample_rate,channels", "-of", "default=nw=1",
         str(dst)], capture_output=True)
    if probe.returncode != 0:
        pytest.skip("ffprobe unavailable")
    out = probe.stdout.decode()
    assert "codec_name=flac" in out
    assert f"sample_rate={em_sounds.SOUND_RATE}" in out
    assert f"channels={em_sounds.SOUND_CHANNELS}" in out


def test_the_container_is_forced_and_not_left_to_the_extension():
    """
    The argument-level half of the regression, so the reason survives even
    where ffmpeg is not installed.
    """
    args = em_sounds.transcode_args("in.mp3", "out.flac.tmp")
    assert "-f" in args and args[args.index("-f") + 1] == "flac", (
        "without an explicit -f, ffmpeg reads the container off the "
        "destination extension, and the upload's destination is a temp file")


# ── hearing it on the Echo (#449) ───────────────────────────────────────────
#
# The browser preview answers "is this the file I meant". Only the Echo
# answers "how does this sound in that room at that volume", which is the
# question somebody is really asking when they pick an alert for a device
# they are not standing next to.
#
# Two properties carry the feature and both are easy to lose in a refactor
# that looks like a tidy-up: it DECLINES rather than taking the speaker, and
# it does NOT fall back to the shipped sound.

import asyncio  # noqa: E402
import json  # noqa: E402

pytest.importorskip("aiohttp")
from aiohttp.test_utils import make_mocked_request  # noqa: E402

import em_alarm  # noqa: E402
import em_routes_sounds as sroutes  # noqa: E402
import em_timers  # noqa: E402


class _FakeEcho:
    """Only what the handler reads. A real Device needs the voice pipeline."""

    def __init__(self, *, link_down=False, busy=False, ringing=False,
                 speaker_held=False):
        self.device_id = "G090TEST"
        self.link_down = link_down
        self.timer_alarm_ringing = ringing
        self._busy = busy
        self.speaker_turn = asyncio.Lock()
        if speaker_held:
            # Taken without awaiting: the handler only asks whether it is
            # held, and an un-awaited acquire would need a running loop.
            self.speaker_turn._locked = True

    def is_busy(self):
        return self._busy


def _preview(monkeypatch, echo, body, *, store=None):
    """Drive the real handler. Returns (status, parsed body, played_calls)."""
    played = []

    async def _play(device, pcm):
        played.append((device, len(pcm)))
        return True

    monkeypatch.setattr(sroutes.em_playback, "play_standalone", _play)
    monkeypatch.setattr(sroutes.em_state, "devices",
                        {} if echo is None else {"G090TEST": echo})
    if store is not None:
        monkeypatch.setattr(em_sounds, "sounds_dir", lambda *a, **k: store)
    req = make_mocked_request("POST", "/api/devices/G090TEST/sounds/preview",
                              match_info={"id": "G090TEST"})

    async def _json():
        return dict(body)
    req.json = _json
    resp = asyncio.run(sroutes._post_sound_preview.__wrapped__(req))
    return resp.status, json.loads(resp.text), played


@pytest.mark.parametrize("state, code", [
    ({"ringing": True},      "alarm_ringing"),
    ({"speaker_held": True}, "speaker_busy"),
    ({"busy": True},         "device_busy"),
])
def test_a_busy_echo_is_declined_rather_than_interrupted(monkeypatch, state, code):
    """
    The alarm takes the speaker; the preview does not, and that asymmetry is
    the decision. An alert interrupts because somebody in that room is being
    told something. A preview is a convenience on a config page, usually
    opened from another room, and cutting off a reply or somebody's music to
    answer "how loud is this in there" is a trade nobody asked for.
    """
    status, body, played = _preview(monkeypatch, _FakeEcho(**state), {"sound": ""})
    assert status == 409 and body["code"] == code, body
    assert not played, "the speaker was taken from whatever had it"


def test_an_idle_echo_plays_the_shipped_sound_for_an_empty_choice(monkeypatch):
    """
    The empty string is what "no choice" stores, so it is also what the
    panel sends when the shipped sound is selected. The browser cannot
    preview that one — it has no store entry to fetch — which makes the Echo
    the only way to hear the default at all.
    """
    # This one decodes the real file, so it needs the real ffmpeg. CI has
    # none, and a missing binary reaches the handler as an ordinary refusal
    # rather than an error — the same shape that made the upload tests above
    # need this guard, one release later and one function along.
    _ffmpeg_or_skip()
    status, body, played = _preview(monkeypatch, _FakeEcho(), {"sound": ""})
    assert status == 200, body
    assert body["file"] == os.path.basename(em_timers.ALARM_SOUND_FILE)
    assert body["played"] is True and body["seconds"] > 0
    assert len(played) == 1 and played[0][1] > 0


def test_the_preview_never_falls_back_to_the_shipped_sound(monkeypatch, tmp_path):
    """
    THE property. `em_alarm.alarm_sound_path` answers a chosen file that has
    gone with the shipped sound, which is right for a timer that has
    finished and wrong here: a preview that quietly plays something else
    reports success about the one thing it was asked to verify, and the
    person concludes their upload is fine.
    """
    status, body, played = _preview(monkeypatch, _FakeEcho(),
                                    {"sound": "gone.flac"}, store=tmp_path)
    assert status == 404 and body["code"] == "not_found", body
    assert not played, "it played the shipped sound in place of the chosen one"


def test_a_blipped_echo_says_so_rather_than_reading_as_absent(monkeypatch):
    """
    A device inside the control-plane reconnect grace is present and
    unreachable, which is not the same statement as "there is no such Echo"
    (#354) — and the two want different things said to whoever clicked.
    """
    status, body, _ = _preview(monkeypatch, _FakeEcho(link_down=True), {"sound": ""})
    assert status == 409 and body["code"] == "link_down", body

    status, body, _ = _preview(monkeypatch, None, {"sound": ""})
    assert status == 404 and body["code"] == "device_offline", body


def test_every_refusal_has_words(monkeypatch):
    """
    `_REFUSAL_TEXT` is looked up with no default, so a code added to
    preview_refusal without a message is a KeyError in front of somebody
    rather than an empty line. This is the cheaper way to find out.
    """
    import ast
    import _sources
    tree = ast.parse(_sources.def_source("preview_refusal"))
    returned = {n.value.value for n in ast.walk(tree)
                if isinstance(n, ast.Return) and isinstance(n.value, ast.Constant)
                and isinstance(n.value.value, str)}
    assert returned, "no refusal codes found — did the function change shape?"
    assert returned <= set(sroutes._REFUSAL_TEXT), (
        "refusal codes with no message: "
        f"{sorted(returned - set(sroutes._REFUSAL_TEXT))}")
    assert all(sroutes._REFUSAL_TEXT.values())


def test_the_decoder_reports_why_rather_than_substituting(tmp_path):
    """
    `decode_sound` is shared by the ring path and the preview, so it must
    decide nothing about what a failure means. The ring answers an unusable
    file by ringing with the shipped sound; the preview answers it by saying
    so. One decoder and one cache serve both, which is what keeps a preview
    from warming a parallel copy that can drift.
    """
    pcm, why = asyncio.run(em_alarm.decode_sound(str(tmp_path / "nope.flac")))
    assert pcm == b"" and why == "the file is not there"

    # Separately, because without ffmpeg every answer below is "ffmpeg is
    # not available" — which is true, is not what this is asking, and would
    # pass whatever the decoder did with the bytes.
    _ffmpeg_or_skip()
    junk = tmp_path / "junk.flac"
    junk.write_bytes(b"this is not audio" * 64)
    pcm, why = asyncio.run(em_alarm.decode_sound(str(junk)))
    assert pcm == b"" and why, "a file that will not decode needs a reason"
    assert "ffmpeg is not available" not in why


def test_the_ring_path_still_falls_back_where_the_preview_does_not(
        tmp_path, monkeypatch):
    """
    The split must not have cost the ring its fallback: silence is still the
    worst possible answer to a timer that finished.
    """
    _ffmpeg_or_skip()
    monkeypatch.setattr(em_sounds, "sounds_dir", lambda *a, **k: tmp_path)
    shipped = asyncio.run(em_alarm._alarm_burst_pcm(""))
    assert shipped, "the shipped sound no longer decodes"
    assert asyncio.run(em_alarm._alarm_burst_pcm("gone.flac")) == shipped
