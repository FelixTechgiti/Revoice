"""
The timer alarm sound: upload one, list them, delete one, hear one.

The store is `sounds/` beside the SQLite database, the third thing to live
there after `oww_models/` and `endpoint_bins/`, and for their reason: it is
inside the data volume, so it survives an image update, and it is fleet-level
because the file is the fleet's while which Echo rings with it is a config
key.

**Everything is proved before anything is stored.** The upload is decoded by
ffmpeg and written out as 48 kHz mono FLAC in the same pass — so a file that
cannot decode is refused with the reason, and a file that can is already in
the format the ring path wants. `em_alarm` then reads it with no resample,
which is the property `em_timers` documents about the shipped sound and the
reason a conversion at ring time was not an option: that path is in front of
an alert whose whole job is to be prompt.

Admin-only, every one. Anything that can change what an Echo plays unprompted
in somebody's house is.
"""

from __future__ import annotations

import asyncio
import logging
import os
import tempfile

from aiohttp import web

import em_alarm
import em_auth as auth
import em_db as db
import em_http
import em_playback
import em_sounds
import em_state
import em_timers

log = logging.getLogger("revoice.api")


def register(app: web.Application) -> None:
    app.router.add_get("/api/sounds",              _get_sounds)
    app.router.add_post("/api/sounds/upload",      _post_sound_upload)
    app.router.add_get("/api/sounds/{file}",       _get_sound_file)
    app.router.add_delete("/api/sounds/{file}",    _delete_sound)
    app.router.add_post("/api/devices/{id}/sounds/preview", _post_sound_preview)


@auth.require_auth
async def _get_sounds(request: web.Request) -> web.Response:
    """
    GET /api/sounds

    What is in the store, plus the shipped sound as the always-present
    default. `value` is what goes in the `timerSound` config key; the shipped
    one is the empty string, because that is what "no choice" stores.
    """
    loop = asyncio.get_running_loop()
    items = await loop.run_in_executor(None, em_sounds.scan)
    return em_http.ok({
        "shipped": {
            "value": "",
            "file": os.path.basename(em_timers.ALARM_SOUND_FILE),
            "builtin": True,
        },
        "sounds": items,
        "limits": {
            "maxBytes":   em_sounds.MAX_SOUND_BYTES,
            "minSeconds": em_sounds.MIN_SOUND_SECONDS,
            "maxSeconds": em_sounds.MAX_SOUND_SECONDS,
        },
    })


@auth.require_admin
async def _post_sound_upload(request: web.Request) -> web.Response:
    """
    POST /api/sounds/upload (multipart: field name "sound")

    Decodes, bounds the length, converts to 48 kHz mono FLAC, and renames
    into place. Nothing is stored until all three have passed.
    """
    try:
        reader = await request.multipart()
        field = await reader.next()
        if field is None or field.name != "sound":
            return em_http.error("invalid_upload",
                                 "Expected multipart field 'sound'", 400)
        fname = em_sounds.safe_sound_filename(field.filename or "")
        if fname is None:
            return em_http.error(
                "invalid_filename",
                "Needs a simple name (letters, digits, _ - .) and one of: "
                + ", ".join(em_sounds.ALLOWED_SUFFIXES), 400)
        data = await field.read()
        if not data:
            return em_http.error("empty_upload", "The file is empty", 400)
        if len(data) > em_sounds.MAX_SOUND_BYTES:
            return em_http.error(
                "too_large",
                f"Over the {em_sounds.MAX_SOUND_BYTES // (1024 * 1024)} MB limit",
                413)

        directory = em_sounds.sounds_dir()
        directory.mkdir(parents=True, exist_ok=True)

        # Two temp files in the store's own directory: the upload as it
        # arrived, and what ffmpeg makes of it. In the store rather than
        # /tmp so the final step is a rename within one filesystem, which
        # is what makes it atomic — a half-written alert is a file the ring
        # path would happily try to play.
        fd_in, src = tempfile.mkstemp(dir=directory, suffix=".upload")
        fd_out, dst = tempfile.mkstemp(dir=directory, suffix=".flac.tmp")
        os.close(fd_out)
        try:
            with os.fdopen(fd_in, "wb") as f:
                f.write(data)
            problem = await _convert(src, dst)
            if problem:
                log.info(f"[api] Timer sound refused: {fname}: {problem}")
                return em_http.error(
                    "invalid_sound",
                    f"This file cannot be used as an alert: {problem}.", 400)
            seconds = await _duration(dst)
            if seconds is None:
                return em_http.error(
                    "invalid_sound",
                    "This file cannot be used as an alert: its length could "
                    "not be measured.", 400)
            why = em_sounds.length_problem(seconds)
            if why:
                log.info(f"[api] Timer sound refused: {fname}: {why}")
                return em_http.error(
                    "invalid_sound",
                    f"This file cannot be used as an alert: {why}.", 400)
            os.replace(dst, directory / fname)
            dst = ""  # renamed; nothing left to clean up
        finally:
            for leftover in (src, dst):
                if not leftover:
                    continue
                try:
                    os.unlink(leftover)
                except OSError:
                    pass

        log.info(f"[api] Timer sound installed: {fname} ({seconds:.2f}s)")
        entry = next((s for s in em_sounds.scan() if s["file"] == fname), None)
        return em_http.ok({"sound": entry}, status=201)
    except Exception as e:  # noqa: BLE001  the handler answers rather than 500s blind
        log.error(f"[api] Timer sound upload error: {e}")
        return em_http.error("upload_failed", str(e), 500)


@auth.require_auth
async def _get_sound_file(request: web.Request) -> web.Response:
    """
    GET /api/sounds/{file}

    The stored FLAC, so the dashboard can play it before somebody commits a
    fleet to it. A sound you cannot hear until a timer finishes is one you
    set by trial, on a device in another room.
    """
    path = em_sounds.resolve(request.match_info["file"])
    if path is None:
        return em_http.error("not_found", "No such sound", 404)
    return web.FileResponse(path, headers={"Content-Type": "audio/flac"})


@auth.require_admin
async def _delete_sound(request: web.Request) -> web.Response:
    """
    DELETE /api/sounds/{file}

    Refuses while any device or the fleet still rings with it. Unlike a wake
    model this would not fail loudly — `em_alarm` falls back to the shipped
    sound — so without the check the file disappears, the timer still rings,
    and the panel quietly stops showing the choice somebody made.
    """
    path = em_sounds.resolve(request.match_info["file"])
    if path is None:
        return em_http.error("not_found", "No such sound", 404)
    name = path.name

    loop = asyncio.get_running_loop()
    users = await loop.run_in_executor(None, _devices_using, name)
    if users:
        return em_http.error(
            "in_use",
            "Still in use by: " + ", ".join(users)
            + ". Point them at another sound first.", 409)
    try:
        os.unlink(path)
    except OSError as e:
        return em_http.error("delete_failed", str(e), 500)
    log.info(f"[api] Timer sound deleted: {name}")
    return em_http.ok({"deleted": name})


@auth.require_admin
async def _post_sound_preview(request: web.Request) -> web.Response:
    """
    POST /api/devices/{id}/sounds/preview  {"sound": "<file>" | ""}

    Play one alert on one Echo, outside any timer. The browser preview
    answers "is this the file I meant"; only the Echo answers "how does this
    sound in that room at that volume", which is the question somebody is
    really asking when they pick an alert for a device they are not standing
    next to.

    **It does not fall back.** `em_alarm.alarm_sound_path` sends a chosen
    file that has gone to the shipped sound, which is right for a timer that
    has finished and wrong here: a preview that quietly plays a different
    file reports success about the one thing it was asked to verify. An
    empty value is the shipped sound because that is what the config key
    stores, and anything else must resolve or this answers 404.
    """
    device_id = request.match_info["id"]
    live = em_state.live(device_id)
    if live is None:
        # Two different answers, and em_state's own docstring is why they
        # are told apart here: a device inside the control-plane reconnect
        # grace is present and unreachable, which is not the same statement
        # as "there is no such Echo" (#354). `held` is the named escape
        # hatch for reporting that state; nothing is sent to what it returns.
        if em_state.held(device_id) is not None:
            return em_http.error("link_down", _REFUSAL_TEXT["link_down"], 409)
        return em_http.error("device_offline",
                             "That Echo is not connected", 404)

    body = await em_http.json_body(request)
    if not isinstance(body, dict):
        return em_http.error("invalid_json",
                             "Request body must be a JSON object", 400)
    value = str(body.get("sound") or "")
    if value:
        resolved = em_sounds.resolve(value)
        if resolved is None:
            return em_http.error("not_found", "No such sound", 404)
        path, name = str(resolved), resolved.name
    else:
        path = em_timers.ALARM_SOUND_FILE
        name = os.path.basename(path)

    refusal = em_sounds.preview_refusal(
        busy=live.is_busy(),
        ringing=live.timer_alarm_ringing,
        speaker_held=live.speaker_turn.locked(),
    )
    if refusal:
        return em_http.error(refusal, _REFUSAL_TEXT[refusal], 409)

    pcm, problem = await em_alarm.decode_sound(path)
    if not pcm:
        log.warning(f"[api] Preview of {name} on {device_id} refused: {problem}")
        return em_http.error(
            "invalid_sound",
            f"This sound cannot be played: {problem}.", 409)

    log.info(f"[api] Previewing {name} on {device_id}")
    played = await em_playback.play_standalone(live, pcm)
    return em_http.ok({
        "file": name,
        "seconds": round(em_sounds.duration_seconds(len(pcm)), 2),
        # Whether it was heard to the end. False is not an error: something
        # took the speaker mid-clip, or the link went down between the
        # refusal check and the first frame, and the panel says so rather
        # than claiming a preview that did not finish.
        "played": played,
    })


# Why a preview was declined, in the words the panel shows. Keyed on
# em_sounds.preview_refusal's codes so adding one there fails here loudly
# rather than rendering an empty message.
_REFUSAL_TEXT = {
    "link_down":     "That Echo cannot be reached right now",
    "alarm_ringing": "A timer is ringing on that Echo",
    "speaker_busy":  "That Echo is already playing something",
    "device_busy":   "That Echo is in a conversation or playing music",
}


def _devices_using(name: str) -> list[str]:
    """Fleet and per-device configs that name this sound. Blocking: executor."""
    out: list[str] = []
    try:
        if (db.get_global_device_config() or {}).get("timerSound") == name:
            out.append("the fleet")
    except Exception:  # noqa: BLE001  a missing fleet row is not a user of it
        pass
    try:
        rows = db.get_all_devices() or []
    except Exception:  # noqa: BLE001  nothing to check against
        return out
    for row in rows:
        did = row["device_id"] if isinstance(row, dict) else row[0]
        try:
            cfg = db.get_effective_device_config(did) or {}
        except Exception:  # noqa: BLE001  one unreadable device blocks nothing
            continue
        if cfg.get("timerSound") == name:
            out.append(str(did))
    return out


async def _convert(src: str, dst: str) -> str | None:
    """Run the transcode. Returns why it failed, or None."""
    try:
        proc = await asyncio.create_subprocess_exec(
            *em_sounds.transcode_args(src, dst),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        _, err = await proc.communicate()
    except FileNotFoundError:
        return "ffmpeg is not available on the controller"
    if proc.returncode != 0 or not os.path.getsize(dst):
        detail = err.decode(errors="replace").strip().splitlines()
        return detail[-1][:160] if detail else "it does not decode as audio"
    return None


async def _duration(path: str) -> float | None:
    """
    Seconds, measured by decoding rather than by reading a header.

    A container's declared duration is a claim; what the ring path will
    actually play is what comes out of the decoder, and the two differ for
    exactly the malformed files this check exists to catch.
    """
    try:
        proc = await asyncio.create_subprocess_exec(
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
            "-i", path, "-f", "s16le", "-acodec", "pcm_s16le",
            "-ar", str(em_sounds.SOUND_RATE),
            "-ac", str(em_sounds.SOUND_CHANNELS), "-",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        pcm, _ = await proc.communicate()
    except FileNotFoundError:
        return None
    if proc.returncode != 0 or not pcm:
        return None
    return em_sounds.duration_seconds(len(pcm))
