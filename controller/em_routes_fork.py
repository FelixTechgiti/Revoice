"""
Die Routen, die es nur auf diesem Fork gibt.

Upstream hat em_api.py beim Sync vom 2026-12-29 von 9250 auf 300 Zeilen in 58
Module zerlegt. Elf Routen dieses Forks hatten darin kein Zuhause, und sie
liegen jetzt hier statt verstreut: der Shell-Exec, die drei Diagnosen
(mDNS-Scan, Netzdiagnose, Supervisor-Log), der Binaerspeicher fuer librespot
und shairport-sync, und die beiden emOS-Routen, die upstreams `emos_update`
nicht abdeckt.

**An einer Stelle, damit der naechste Sync billig bleibt.** Verteilt auf
upstreams Module waere jede davon eine Konfliktstelle in einer Datei, die
upstream selbst weiterentwickelt; hier ist es eine Datei, die upstream nicht
kennt und deshalb nie anfasst.

Die Helfer, die upstream inzwischen selbst hat, werden unten nur noch
aliasiert statt mitkopiert — zwei Implementierungen derselben Sache sind der
Fehler, den dieser Baum am haeufigsten beschreibt. Was upstream in der
Zwischenzeit uebernommen hat, ist deshalb NICHT hier: die emOS-Aktualisierung
(em_emos_ota), das Release-Polling (em_releases) und die Shell-Ebene
(em_shell, em_state, em_events).
"""

from __future__ import annotations

import asyncio
import logging
from typing import Optional
import os
import tempfile
import time

from aiohttp import web

import em_auth as auth
import em_db as db
import em_devicediag
import em_devicepaths
import em_emos_build
import em_emos_ota
import em_endpoint_bins
import em_endpoint_release
import em_endpoint_restart
import em_esphome
import em_events
import em_http
import em_mdnsscan
import em_netdiag
import em_netflash
import em_releases
import em_shell
import em_state
import em_tasks

log = logging.getLogger("revoice.api")


# ─── Was upstream jetzt besitzt ───────────────────────────────────────────────
#
# Aliase statt Kopien. Die Namen bleiben die des Forks, damit die portierten
# Rumpfe unveraendert gegen main lesbar sind — wer sie vergleicht, sieht die
# Portierung und nicht eine Umbenennung.

_ok          = em_http.ok
_error       = em_http.error
_json_body   = em_http.json_body
_require_str = em_http.require_str

_shell_run             = em_shell.run
_stream_file_to_device = em_shell.stream_file
_push_log_event        = em_events.push_log


def _live(device_id: str):
    """Die verbundene Device-Instanz, oder None. Upstream: em_state.devices."""
    return em_state.live(device_id)


@auth.require_admin
async def _post_device_net_diag(request: web.Request) -> web.Response:
    """
    POST /api/devices/{id}/net_diag

    Ask the device why nothing can reach IT, and push the answer into its
    log events where the Logs tab already shows it.

    **This closes the gap that let #77 run for weeks.** Every plane in this
    system is dialled BY the device, so nothing had ever tested the other
    direction, and the one measurement behind "the endpoint is reachable"
    had been taken on the device against its own loopback. From another host
    on the same subnet, both endpoints and ICMP were silent.

    Read-only — see em_netdiag for what each check rules out. Admin, and a
    POST rather than a GET, because it costs a shell session on the device.
    """
    device_id = request.match_info["id"]
    live = _live(device_id)
    if live is None:
        return _error("device_offline", f"Device not connected: {device_id}", 409)

    out = await _shell_run(live, em_netdiag.script(), timeout=45.0)
    text = (out or "").strip()
    if not text:
        # A shell that answered nothing is not a device with nothing to say,
        # and reporting an empty result as a finding is the conflation this
        # tree keeps having to correct.
        await _push_log_event(device_id, "warn", "controller",
            "Inbound reachability check returned nothing — the shell session "
            "did not answer, so this says nothing about the device.")
        return _ok({"text": "", "empty": True})

    await _push_log_event(device_id, "info", "controller",
                          "Inbound reachability:\n" + text)
    return _ok({"text": text, "empty": False})

@auth.require_admin
async def _post_fetch_supervisor_log(request: web.Request) -> web.Response:
    """
    POST /api/devices/{id}/supervisor_log

    Fetch the device's persistent log on demand and push it into that
    device's log events, where the Logs tab already shows it.

    The automatic fetch only fires when an UPDATE failed, and the fault this
    file exists for is wider than that: a device that finds no controller for
    twenty minutes, or whose speaker Android never released, is not a failed
    update and nothing was ever owed. So the evidence was written, kept
    through the power cycle, and then read by nobody — the same shape as the
    ambient-light status before it rode the register message.

    Admin, and a POST rather than a GET, because it costs a shell session on
    the device.
    """
    device_id = request.match_info["id"]
    live = _live(device_id)
    if live is None:
        return _error("device_offline", f"Device not connected: {device_id}", 409)

    # Twice what the automatic fetch takes, deliberately: that one runs
    # unattended and only has to carry the last failed start, while this one
    # was asked for by somebody looking at a specific fault and wants the
    # boots either side of it.
    out = await _shell_run(
        live,
        em_devicepaths.every_readable_command(
            SUPERVISOR_LOG_NAME, "busybox tail -c 8192"),
                           timeout=30.0)
    text = (out or "").strip()
    if not text:
        # Absence has two causes and they want different things from the
        # reader, so name both rather than reporting an empty file.
        await _push_log_event(device_id, "warn", "controller",
            "No supervisor log on the device — firmware and start_server.sh "
            "predating it, or it has not rebooted since they landed.")
        return _ok({"text": "", "empty": True})

    await _push_log_event(device_id, "info", "controller",
        "Supervisor log:\n" + text)
    return _ok({"text": text, "empty": False})

@auth.require_admin
async def _post_device_exec(request: web.Request) -> web.Response:
    """
    POST /api/devices/{id}/exec  {"cmd": "..."} → {"output": "..."}

    One shell command on the device, run to completion, output returned.

    # This grants nothing new

    `WS /api/devices/{id}/shell` already hands an admin a full interactive
    root shell on the device, and has since the dashboard had a console tab.
    This is the same capability in a shape a program can call: one request,
    one answer, no terminal to drive. The bar is therefore the SAME bar —
    admin — and it must stay there rather than becoming a lesser one on the
    grounds that it looks smaller than a terminal.

    # Why it exists

    Everything about diagnosing a device currently needs a person at a
    keyboard, driving a terminal, copying the output somewhere it can be
    read. That person is a bottleneck on their own hardware: they are the
    only path between what the device knows and anyone who could act on it,
    and they have to be awake. The Echo's own log now survives a power cycle;
    this is what makes the rest of the device answerable the same way.

    # What keeps it accountable

    **Every command is logged with the user who ran it**, at the same place
    and in the same shape as `Shell session opened by <user>` — because the
    owner of a device must be able to read back what was run on it, and an
    interactive session at least announces itself. A scriptable one that did
    not would be the quieter of the two, which is the wrong way round.

    Sequential per device, like every other shell user here: `_shell_run`
    takes the per-device lock, so this cannot interleave with an OTA transfer
    or a dashboard terminal.
    """
    device_id = request.match_info["id"]
    body = await _json_body(request)
    cmd = _require_str(body, "cmd").strip()
    if not cmd:
        return _error("invalid_param", "cmd must not be empty", 400)

    live = _live(device_id)
    if live is None:
        return _error("device_offline", f"Device not connected: {device_id}", 409)

    try:
        timeout = float(body.get("timeout", 30.0))
    except (TypeError, ValueError):
        return _error("invalid_param", "timeout must be a number", 400)
    timeout = max(1.0, min(timeout, 120.0))

    user = request["user"]["username"]
    await _push_log_event(device_id, "info", "controller",
                          f"exec by {user}: {cmd}")
    log.info(f"[api] exec on {device_id} by {user}: {cmd}")

    output = await _shell_run(live, cmd, timeout=timeout)
    return _ok({"output": output, "cmd": cmd})

async def _read_endpoint_status(live, k) -> dict | None:
    """
    Ask the device what is at the binary's path, in Report()'s own shape.

    This is a READ, not a claim. An install that assumed its own success
    would report a file as runnable on the strength of the controller's
    chmod having exited 0, and the executable bit is the entire gate — so
    the answer comes from the device, over the same shell plane the bytes
    went down.

    None means the shell said nothing we understand, and callers must leave
    the previous status alone rather than record "not installed": a verified
    transfer followed by an unreadable stat is a link problem, and writing a
    guess there would undo a successful install in the dashboard.
    """
    out = await _shell_run(live, em_endpoint_bins.stat_command(k), timeout=30.0)
    return em_endpoint_bins.parse_stat(out)

@auth.require_admin
async def _get_endpoint_binaries(request: web.Request) -> web.Response:
    """
    GET /api/endpoint_binaries — what the fleet store holds.

    Admin-only, like every other route that can put a program on a device:
    the response names sizes and md5s of executables, and the POST beside it
    is the install path.
    """
    store = em_endpoint_bins.scan()
    # What a release publishes, and how the store compares — the question
    # "is this the published build?" had no answer anywhere, which is how a
    # store holding a binary superseded months ago looked identical to one
    # holding the current one.
    release = await _fetch_latest_endpoints_release()
    prov = em_endpoint_release.read_provenance()
    tag = (release or {}).get("tag")
    return _ok({
        "store": store,
        "release": {"tag": tag} if release else None,
        "kinds": [
            {"kind": k.key, "label": k.label, "filename": k.filename,
             "dest": k.dest, "source": k.source,
             **em_endpoint_release.published_state(tag, prov, store, k.key,
                                                   _endpoint_digests)}
            for k in em_endpoint_bins.KINDS.values()
        ],
    })

@auth.require_admin
async def _post_endpoint_use_published(request: web.Request) -> web.Response:
    """
    POST /api/endpoint_binaries/{kind}/use_published — replace the stored
    binary with the one the latest release publishes, whatever is there now.

    **This is the half `needs_fetch` deliberately does not have.** The
    automatic fetch never overwrites a binary the controller cannot prove it
    wrote, because replacing somebody's patched build on a timer is help
    nobody asks for twice. The cost of that rule is that it also covers every
    store filled before provenance existed — which is all of them — so
    without this route the automatic install can never take over an existing
    installation, and the one device that most needs the published build is
    guaranteed not to get it.

    The two cases are indistinguishable from the data: the record that would
    separate a deliberate upload from a legacy one is the record that is
    missing. So the decision goes to the person, and this is them making it.
    Admin-only, like every route that can put a program on a device.

    The bytes are checked exactly as an upload is — a release asset is not
    more trustworthy than a person's file, and a host build that reached a
    release would otherwise reach a fleet.
    """
    k = em_endpoint_bins.kind(request.match_info["kind"])
    if k is None:
        return _error("unknown_kind", "No such endpoint binary", 404)

    release = await _fetch_latest_endpoints_release(force=True)
    if release is None:
        return _error(
            "no_release",
            "No published endpoints release was found. One is created by "
            "tagging endpoints-v<version>; until then the only source is an "
            "upload.", 409)

    asset = release["assets"][k.key]
    data = await em_releases.download(asset["url"])
    if not data:
        return _error("download_failed",
                      f"Could not download {k.filename} from {release['tag']}",
                      502)
    problem = em_endpoint_bins.elf_problem(data)
    if problem:
        return _error(
            "bad_binary",
            f"{release['tag']} publishes a {k.filename} that is {problem} — "
            f"refusing to store it", 502)

    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(None, _write_endpoint_store, k, data)
    except OSError as e:
        return _error("store_failed", f"Could not write the store: {e}", 500)

    # Record it as ours, so the automatic fetch keeps it current from here on
    # — which is the whole point of taking it, and is what turns a one-way
    # door back into a path.
    prov = await loop.run_in_executor(None, em_endpoint_release.read_provenance)
    kinds = dict(prov.get("kinds") or {})
    kinds[k.key] = {"md5": em_endpoint_bins.md5_hex(data), "size": len(data)}
    await loop.run_in_executor(
        None, em_endpoint_release.write_provenance,
        {"tag": release["tag"], "kinds": kinds})

    log.info(f"[api] {k.filename} replaced with the published build from "
             f"{release['tag']} ({len(data):,} bytes)")
    return _ok({
        "kind": k.key,
        "tag": release["tag"],
        "stored": em_endpoint_bins.stored(k),
    })

@auth.require_admin
async def _post_endpoint_binary_upload(request: web.Request) -> web.Response:
    """
    POST /api/endpoint_binaries/{kind} (multipart: field name "binary")

    Puts a cross-compiled binary in the fleet store. The file lands
    atomically (tmp + rename) so a concurrent install can never read a
    half-written one, and the ELF header is checked first — the likely
    mistake here is a host build, which is a plausible file with a plausible
    name that no device can exec.
    """
    k = em_endpoint_bins.kind(request.match_info["kind"])
    if k is None:
        return _error("unknown_kind", "No such endpoint binary", 404)
    try:
        reader = await request.multipart()
        field  = await reader.next()
        if field is None or field.name != "binary":
            return _error("invalid_upload", "Expected multipart field 'binary'", 400)
        data = await field.read()
        if not data:
            return _error("empty_upload", "Uploaded binary is empty", 400)
        if len(data) > em_endpoint_bins.MAX_BINARY_BYTES:
            return _error(
                "too_large",
                f"Binary is {len(data) / 1024 / 1024:.1f} MB, over the "
                f"{em_endpoint_bins.MAX_BINARY_BYTES // 1024 // 1024} MB limit",
                413,
            )
        problem = em_endpoint_bins.elf_problem(data)
        if problem:
            # Named rather than generic, and refused rather than stored: a
            # binary the device cannot exec presents as an endpoint that
            # enables, reports success and plays nothing, which is the
            # failure this codebase names most often.
            return _error("not_a_device_binary",
                          f"This is {problem}. Build it with {k.source}.", 400)

        directory = em_endpoint_bins.store_dir()
        directory.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            os.chmod(tmp_path, 0o755)
            os.replace(tmp_path, em_endpoint_bins.store_path(k))
        except BaseException:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

        entry = em_endpoint_bins.stored(k)
        log.info(f"[api] {k.label} binary uploaded: {len(data):,} bytes "
                 f"md5={entry['md5'][:8]}…")
        return _ok({"kind": k.key, "stored": entry}, status=201)
    except web.HTTPException:
        # aiohttp's own — HTTPRequestEntityTooLarge above all, raised by the
        # transport before this handler sees a byte. Same reason
        # _post_upload_binary re-raises it: swallowing it into a 500 turns a
        # size limit into "an internal error occurred".
        raise
    except Exception as e:
        log.error(f"[api] Endpoint binary upload error: {e}")
        return _error("upload_failed", str(e), 500)

@auth.require_admin
async def _get_device_endpoint_bins(request: web.Request) -> web.Response:
    """
    GET /api/devices/{id}/endpoint_binaries — per device, both kinds.

    Answers from the device's last reported status rather than opening a
    shell: this is polled while a panel is open, and a shell session per
    poll would cost the device a connection to say what it already told us
    on register. The install path re-reads it for real afterwards.
    """
    live = _live(request.match_info["id"])
    return _ok({
        "connected": live is not None,
        "endpoints": [em_endpoint_bins.device_state(k, live)
                      for k in em_endpoint_bins.KINDS.values()],
    })

# Waiters for `endpoint_restart_result`, keyed (device_id, kind).
#
# The device answers whether it ACTUALLY restarted something, and that answer
# is the one worth reporting: the decision below says what should happen, the
# reply says what did. They come apart when an endpoint stops between the
# health report and the message arriving — rare, and precisely the case where
# a confident sentence would be wrong.
_endpoint_restart_waiters: dict[tuple[str, str], asyncio.Future] = {}

# How long to wait for it. One control-plane round trip on a fleet whose
# measured idle RTT is milliseconds; long enough to absorb the excursions
# seen on this hardware, short enough that a device which ignored the message
# does not hold an HTTP request open.
ENDPOINT_RESTART_TIMEOUT_S = 5.0

async def _ask_endpoint_restart(live, kind: str) -> bool | None:
    """
    Ask the device to re-execute one endpoint; report what it says it did.

    None means it never answered, which is NOT False: a device that went
    quiet has not told us the old binary is still running, and saying so
    would be inventing the half of the story that is missing.
    """
    key = (live.device_id, kind)
    loop = asyncio.get_event_loop()
    fut = loop.create_future()
    _endpoint_restart_waiters[key] = fut
    try:
        await live.send_control({"type": "endpoint_restart", "kind": kind})
        return await asyncio.wait_for(fut, timeout=ENDPOINT_RESTART_TIMEOUT_S)
    except asyncio.TimeoutError:
        log.warning(f"[api] [{live.device_id}] endpoint_restart({kind}) "
                    f"went unanswered")
        return None
    except Exception as e:
        log.warning(f"[api] [{live.device_id}] endpoint_restart({kind}) "
                    f"failed: {e}")
        return None
    finally:
        _endpoint_restart_waiters.pop(key, None)

async def _restart_after_install(device_id: str, k) -> tuple[bool | None, str]:
    """
    Make the binary just installed the one that is RUNNING, or say why not.

    Shared by both install paths, and it exists because for a while only one
    of them did this. A rename replaces a directory entry, not the inode a
    process is executing, so an install over a running endpoint reports
    success, matches md5, and leaves the old code running indefinitely — and
    the only symptom is that the thing you installed it for still does not
    work. The hand-clicked install had the restart; the automatic on-connect
    sync did not, which is the path that installs on most devices most of the
    time.

    Measured on Studio 2026-09-11: shairport-sync 1.1.0 landed at 17:56 and
    the receiver was still 3h8m into the 1.0.0 inode afterwards, with the
    dashboard, the md5 and the device's own stat all reporting the new file.
    That is the failure `endpoint_restart` was built to end, arriving through
    the other door.

    Returns what the device said it did — never what we asked for. None means
    it did not answer, which is not False.
    """
    live = _live(device_id)
    health = (getattr(live, "endpoint_health", None) or {}) if live else {}
    decision = em_endpoint_restart.decide(
        kind=k.key,
        capable=bool(live and getattr(live, "endpoint_restart_capable", False)),
        health=health.get(k.key),
        audio_source=getattr(live, "local_audio_source", None) if live else None,
    )
    restarted = None
    if decision.restart and live is not None:
        restarted = await _ask_endpoint_restart(live, k.key)
        if restarted is False:
            # It had nothing to restart after all — something stopped between
            # the health report and the message. Not a failure, but the
            # sentence decision.reason carries would have been untrue.
            note = (f"{k.key} had already stopped, so the new binary will be "
                    f"used when it next starts.")
        elif restarted is None:
            note = (f"{k.key} did not answer the restart, so it may still be "
                    f"running the previous binary. Toggle it off and on.")
        else:
            note = decision.reason
    else:
        note = decision.reason
    await _push_log_event(device_id, "info", "controller", note)
    return restarted, note

@auth.require_admin
async def _post_device_endpoint_bin(request: web.Request) -> web.Response:
    """
    POST /api/devices/{id}/endpoint_binaries/{kind} — install it.

    Synchronous, unlike the firmware OTA: there is no reboot, no A/B slot
    and no rollback to narrate, so the request can simply carry the outcome
    — including the device's own re-read of the file, which is what turns
    the toggle from disabled to usable without waiting for a reconnect.

    **A running endpoint is restarted afterwards unless somebody is
    listening**, and the comment that used to sit here said the opposite.

    Replacing the file is a rename over a directory entry, so a running
    process keeps the inode it is executing and carries on with the OLD code
    indefinitely — the install reports success, the md5 matches, and the
    thing you installed it for still does not work. That reasoning was
    written about a PLAYING stream, where it is right: killing a receiver
    somebody is listening to, to update a file nobody asked to switch to
    yet, is the more surprising behaviour. It is wrong about the common
    case, where the endpoint is idle and doing nothing silently wastes the
    install.

    Telling those apart is the controller's knowledge — no frame of an
    endpoint's audio passes through here, which is why `audio_source` exists
    — so `em_endpoint_restart.decide` makes the judgement and the device
    gets the verb. The device then answers what it ACTUALLY did, and that is
    what the response reports.

    Synchronous, unlike the firmware OTA: there is no reboot, no A/B slot
    and no rollback to narrate, so the request can simply carry the outcome
    — including the device's own re-read of the file, which is what turns
    the toggle from disabled to usable without waiting for a reconnect.
    """
    device_id = request.match_info["id"]
    k = em_endpoint_bins.kind(request.match_info["kind"])
    if k is None:
        return _error("unknown_kind", "No such endpoint binary", 404)

    live = _live(device_id)
    refusal = em_endpoint_bins.refuse_install(k, live)
    if refusal:
        # 409 for every one of these: the request is well-formed and the
        # state is wrong, and the message is the part that matters — each
        # names something the operator can go and fix.
        return _error("cannot_install", refusal, 409)

    entry = em_endpoint_bins.stored(k)
    data  = em_endpoint_bins.store_path(k).read_bytes()

    log.info(f"[api] [{device_id}] installing {k.filename} "
             f"({len(data):,} bytes, md5={entry['md5'][:8]}…)")
    await _push_log_event(device_id, "info", "controller",
                          f"Installing {k.filename} ({len(data) / 1024 / 1024:.1f} MB)")

    result = await _stream_file_to_device(live, data, k.dest,
                                          mode="755", require_verify=True)
    if not result:
        await _push_log_event(device_id, "error", "controller",
                              f"{k.filename} install failed — {result}")
        log.error(f"[api] [{device_id}] {k.filename} install failed at "
                  f"stage {result.stage}: {result}")
        # str(result) is the STAGE's own detail text, which is the whole
        # point of TransferResult: "could not open a shell — no data was
        # sent" and "arrived corrupt" want different next steps, and one
        # message for both is what sent #121 looking at the wrong half.
        return _error("install_failed", str(result), 502)

    # The device is still live here in the ordinary case, but the transfer
    # took a shell session over a lossy link and the connection can have
    # gone in the middle. Re-fetch rather than reuse: assigning the status
    # onto a Device object that has since been replaced writes it where
    # nothing will read it, and the dashboard would show the toggle still
    # disabled after an install that genuinely worked.
    live = _live(device_id)
    status = await _read_endpoint_status(live, k) if live is not None else None
    if status is not None and live is not None:
        # MERGED, not assigned. nqptp's state lives inside the receiver's
        # status object, so writing the stat of /data/local/bin/nqptp over
        # `airplay_status` would report that file's size as shairport-sync's
        # and lose the flavour the whole AirPlay 2 path is gated on.
        setattr(live, k.status_attr,
                em_endpoint_bins.merged_status(
                    getattr(live, k.status_attr, None), k, status))

    log.info(f"[api] [{device_id}] {k.filename} installed, device reports "
             f"{status if status is not None else 'nothing readable'}")
    await _push_log_event(device_id, "info", "controller",
                          f"{k.filename} installed at {k.dest}")

    # Make the new binary the one running, or say why it is not.
    restarted, note = await _restart_after_install(device_id, k)

    return _ok({
        "kind":     k.key,
        "installed": entry,
        # What happened to the RUNNING endpoint, separately from the install.
        # True only when the device confirmed it; None when it never answered,
        # which is not the same as "no" — a device that went quiet has not
        # told us the old binary is still running.
        "restarted": restarted,
        "restart_note": note,
        # None when the stat could not be read. Reported as-is rather than
        # filled in, so the dashboard can say "installed, could not confirm"
        # instead of claiming a device state nobody read.
        "status":   status,
        "state":    em_endpoint_bins.device_state(k, live),
    })

_endpoint_release_cache: Optional[dict] = None

_endpoint_release_ts: float = 0.0

# {kind: {sha256: tag}} over every endpoints release seen, so a stored binary
# can be recognised as a published build without provenance and without
# downloading anything. Cached beside the selected release because both
# readers — the panel and the refresh — need it, and it is built from the
# FULL list that only the poll sees.
_endpoint_digests: dict = {}

ENDPOINT_POLL_TTL = 3600.0

async def _fetch_latest_endpoints_release(force: bool = False) -> Optional[dict]:
    """
    The newest `endpoints-v*` release carrying BOTH binaries.

    A separate function with a separate cache, for the reason
    `_fetch_latest_emos_release` is: the three selectors pick on opposite
    things, and one cache holding whichever kind was asked for last answers
    the wrong question half the time. The tag namespaces make it safe in
    every direction — `endpoints-v1.0.0` does not `startswith("v")`, so the
    firmware poller cannot see it either.
    """
    global _endpoint_release_cache, _endpoint_release_ts, _endpoint_digests
    if (not force and _endpoint_release_cache is not None
            and (time.monotonic() - _endpoint_release_ts) < ENDPOINT_POLL_TTL):
        return _endpoint_release_cache

    repo = db.get_config("github_repo", em_releases.DEFAULT_GITHUB_REPO)
    releases = await em_releases._github_releases(repo, "endpoint releases")
    if releases is None:
        # The PREVIOUS answer, not None. A failed poll is not evidence that the
        # release went away, and returning None here would make every network
        # blip look like "no binaries are published" to everything downstream.
        return _endpoint_release_cache

    # Built from the whole list rather than the selection: the case worth
    # recognising is a store holding an OLDER published build, which is
    # invisible if only the newest release is indexed.
    _endpoint_digests = em_endpoint_release.digest_index(releases)
    picked = em_endpoint_release.select(releases)
    if picked is not None:
        _endpoint_release_cache = picked
        _endpoint_release_ts = time.monotonic()
    return picked or _endpoint_release_cache

def _write_endpoint_store(k, data: bytes) -> None:
    """
    Put one binary into the store atomically. `.part` then rename, so a
    refresh interrupted half way cannot leave a truncated program where the
    install path will find one and push it to a device.
    """
    directory = em_endpoint_bins.store_dir()
    directory.mkdir(parents=True, exist_ok=True)
    dest = em_endpoint_bins.store_path(k)
    tmp = dest.parent / (dest.name + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, dest)

@auth.require_admin
async def _get_device_emos(request: web.Request) -> web.Response:
    """
    GET /api/devices/{id}/emos

    **Admin**, and it shipped with no decorator at all — found 2026-09-21 by
    reaching it unauthenticated through Home Assistant's ingress while every
    neighbouring route answered 401. It opens a shell on the device and runs
    a ~26s probe, and it returns the device's emOS version, free space,
    installed binaries and the init's own network log. Both halves of that
    are admin-shaped: it makes somebody else's hardware do work, and it
    reads an inventory. `_get_device_mdns_scan` is the nearest neighbour
    that also probes, and it was already admin.

    What emOS this device is on, what the newest release is, and whether a
    network reflash is on offer — everything the Updates tab needs to show the
    control or to say why there is none.

    Read-only and cheap: one shell round trip for the device's half, and the
    cached release poll for the other. Asked when the tab is open rather than
    carried on the register message, because that is when the only consumer
    needs it — the same rule that put `base_os` on register, applied to a
    question with a different consumer.

    **Absence is never reported as "up to date".** A device that is offline,
    a shell that did not answer, a GitHub poll that failed: each of those
    leaves `comparable` false, and the tab says it does not know. Telling
    somebody nothing is waiting, when the truth is that nobody looked, is the
    failure this whole panel exists to end — that is how a device sat on an
    emOS that could not resolve a hostname.
    """
    device_id = request.match_info["id"]
    live = _live(device_id)
    # A live report wins; offline it falls back to the value stored at the
    # device's last registration (schema v21). The panel's whole job is to
    # explain a device that is in trouble, and "which userspace is this"
    # vanishing exactly when the device goes away is the failure the stored
    # column exists to prevent.
    row = db.get_device(device_id)
    base_os = (getattr(live, "base_os", None) if live else None) \
              or (row["base_os"] if row else None)

    release = await em_releases.fetch_emos()
    latest = release["version"] if release else ""

    out = {
        "connected": live is not None,
        "baseOs": base_os,
        "current": "",
        "latest": em_netflash.strip_tag(latest),
        "comparable": False,
        "available": False,
        "goodImage": None,
        "freeMb": None,
        "eligible": False,
        "reason": None,
        "reasonText": None,
        # Present on every answer, including the ones that return before any
        # shell runs: a key that appears only sometimes is a key the panel
        # reads as "nothing wrong" when the truth is that nobody asked.
        "diag": None,
        "diagSummary": "not_asked",
    }

    # The base is answerable with no device at all, and it is the refusal that
    # matters most — a FireOS device must never be offered this button.
    refusal = em_netflash.base_refusal(base_os)
    if refusal is not None:
        out["reason"], out["reasonText"] = refusal.code, refusal.message
        return _ok(out)

    if live is None:
        out["reason"] = "device_offline"
        out["reasonText"] = ("This device is not connected, so neither its "
                             "emOS version nor its readiness can be read.")
        return _ok(out)

    # Both questions in ONE shell session. The round trip is ~26s of the ~26s
    # this endpoint costs, so a second one would double the wait for a tab
    # somebody is watching — and both answers are wanted at the same moment,
    # by somebody looking at a device whose endpoints are not working.
    probe = await _shell_run(
        live, em_netflash.probe_cmd() + "; " + em_devicediag.diag_cmd(),
        timeout=45.0)
    # What the device HAS, folded together with what this controller asked
    # of it. Either half alone accuses the wrong side: a missing AirPlay 2
    # binary is a fault only where somebody switched AirPlay 2 on.
    cfg = db.get_effective_device_config(device_id) or {}
    diag = em_devicediag.with_intent(
        em_devicediag.parse_diag(probe),
        airplay_on=bool(cfg.get("airplayEnabled")),
        airplay2_on=bool(cfg.get("airplay2Enabled")),
        spotify_on=bool(cfg.get("spotifyEnabled")))
    out["diag"] = diag
    out["diagSummary"] = em_devicediag.summary(diag)
    parsed = em_netflash.parse_probe(probe)
    if parsed is None:
        # The shell did not answer. NOT a refusal about the device — it is a
        # measurement that did not happen, and the two must not read alike.
        out["reason"] = "no_shell"
        out["reasonText"] = ("The device did not answer its shell, so nothing "
                             "could be read. Worth simply trying again.")
        return _ok(out)

    out["goodImage"] = parsed["good_image"]
    out["freeMb"] = parsed["free_mb"]
    out.update(em_netflash.update_status(parsed["emos_version"], latest))
    # update_status returns the stripped pair; keep the keys it owns.

    verdict = em_netflash.preview(base_os, parsed["good_image"],
                                  parsed["free_mb"])
    if verdict is not None:
        out["reason"], out["reasonText"] = verdict.code, verdict.message
        return _ok(out)

    # Eligible as far as anything readable from here can say. The boot header
    # and the kernel architecture are still checked by the reflash itself,
    # which is why this is `eligible` and not `willSucceed`.
    out["eligible"] = True
    return _ok(out)

@auth.require_admin
async def _post_emos_reflash(request: web.Request) -> web.Response:
    """
    POST /api/devices/{id}/emos_reflash

    **Admin**, and this one shipped undecorated too — the same omission as
    the GET above and by far the worse of the two, because it WRITES THE
    BOOT PARTITION. Every other route that can change a device (`_post_
    debloat`, `_post_pair`, `_post_oww_assets`, the OTA) was already
    admin; this one reflashes the device and was reachable by anyone who
    could reach the port.

    Write the latest released emOS to a device that is already on emOS, over
    the network. The counterpart to the wizard, for the case the wizard's own
    documentation called a detour: a device on emOS has no adbd, so a USB
    re-provision means reaching TWRP first.

    Returns as soon as the work is queued. Progress and every refusal land in
    the device log, because the transfer is minutes long and a request nobody
    is watching cannot report anything.
    """
    device_id = request.match_info["id"]
    live = _live(device_id)
    if live is None:
        return _error("device_offline", f"Device not connected: {device_id}", 409)

    # Refused HERE as well as in the steps, and server-side rather than by
    # greying out a control: this is a plain POST with a session token, so a
    # dashboard-only rule protects nobody who opens the network tab. The same
    # reasoning that put the Android check on `_post_debloat`, for a write
    # whose cost is higher.
    verdict = em_netflash.base_refusal(getattr(live, "base_os", None))
    if verdict is not None:
        return _error(verdict.code, verdict.message, 409)

    em_tasks.spawn(_emos_reflash_steps(live, device_id),
                   name=f"emos reflash {device_id}")
    return _ok({"started": True})

async def _tcp_reachable(host: str, port: int, timeout: float = 2.0):
    """
    Can this controller open a TCP connection to the advertised endpoint?

    True, False, or None when there was nothing to try. The controller is a
    second host on the same network, which is the whole point: a device can
    only ever tell you that it is listening, never that anybody can arrive.

    A refused connection counts as REACHABLE — the host answered, which is
    what this asks. Only a timeout or an unreachable route is a negative,
    because those are what a phone hitting a silent speaker experiences.
    """
    if not host or not port:
        return None
    try:
        fut = asyncio.open_connection(host, port)
        reader, writer = await asyncio.wait_for(fut, timeout=timeout)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass
        return True
    except ConnectionRefusedError:
        return True
    except (asyncio.TimeoutError, OSError):
        return False

@auth.require_admin
async def _get_device_mdns_scan(request: web.Request) -> web.Response:
    """
    GET /api/devices/{id}/mdns_scan — can anything else on the LAN see this
    Echo's streaming endpoints?

    **The controller is a second vantage point, and that is the whole
    point.** "My Echo is not in my AirPlay / Spotify Connect list" was
    answered wrong three times in one afternoon (2026-09-11) because every
    measurement available was taken ON the Echo — and a measurement taken
    there cannot tell "the records go out" from "the records exist and
    nobody ever hears them". The controller sits on the same network and
    already runs a zeroconf stack for its own advertising, so asking it to
    browse costs nothing and answers the question the device cannot.

    It is a READ. Nothing is pushed, nothing is restarted; the browse is
    passive and the device is not contacted at all. Admin-only because it
    reports addresses and instance names from the whole local network, not
    only ours.

    Every judgement is in `em_mdnsscan`, tested, because the mistakes were
    all judgements: chiefly reading "the scan found nothing" as "the device
    is silent", which are opposite conclusions.
    """
    device_id = request.match_info["id"]
    loop = asyncio.get_event_loop()
    row = await loop.run_in_executor(None, db.get_device, device_id)
    if row is None:
        return _error("device_not_found", f"No device: {device_id}", 404)

    try:
        seconds = min(15.0, max(1.0, float(request.query.get("seconds", 5))))
    except ValueError:
        seconds = 5.0

    # Lazy import — em_esphome imports em_api at module level, so the
    # top-level one would be circular. Same as _delete_device's.
    import em_esphome
    azc = em_esphome.get_zeroconf()
    if azc is None:
        # Degrade to a stated refusal rather than an empty result, which is
        # the very confusion this endpoint exists to remove.
        return _error("no_zeroconf",
                      "The controller's mDNS stack is not running, so this "
                      "scan would report nothing and mean nothing.", 503)

    from zeroconf.asyncio import AsyncServiceBrowser, AsyncServiceInfo

    found: dict[str, list] = {k: [] for k in em_mdnsscan.SERVICES}
    pending: list = []

    def _on_change(zeroconf, service_type, name, state_change, **kw):
        # Added AND Updated: a browse started while a record is already in
        # the cache reports it as an update, and dropping those loses exactly
        # the devices that were already there.
        if str(state_change) not in ("ServiceStateChange.Added",
                                     "ServiceStateChange.Updated"):
            return
        pending.append((service_type, name))

    # AirPlay 2's type rides along, browsed but never given a verdict — see
    # em_mdnsscan.AIRPLAY2_TYPE. Without it the one property that explains an
    # Echo which is advertised, reachable and still absent from somebody's
    # AirPlay picker is invisible from here.
    types = [t for t, _ in em_mdnsscan.SERVICES.values()]
    types.append(em_mdnsscan.AIRPLAY2_TYPE)
    browser = AsyncServiceBrowser(azc.zeroconf, types, handlers=[_on_change])
    try:
        await asyncio.sleep(seconds)
    finally:
        await browser.async_cancel()

    key_for = {t: k for k, (t, _) in em_mdnsscan.SERVICES.items()}
    # Counted rather than collected: the only question asked of it is how many
    # OTHER hosts offer AirPlay 2, and keeping the records would invite a
    # second, unasked verdict about them.
    airplay2_others: set[str] = set()
    for service_type, name in pending:
        info = AsyncServiceInfo(service_type, name)
        try:
            if not await info.async_request(azc.zeroconf, 2000):
                continue
        except Exception:
            continue
        addrs = info.parsed_scoped_addresses() or []
        v4 = next((a for a in addrs if ":" not in a), "")
        txt = {}
        for k, v in (info.properties or {}).items():
            try:
                txt[k.decode() if isinstance(k, bytes) else str(k)] = (
                    v.decode() if isinstance(v, bytes) else ("" if v is None else str(v)))
            except Exception:
                continue
        key = key_for.get(service_type)
        if key is None:
            if service_type == em_mdnsscan.AIRPLAY2_TYPE and v4:
                airplay2_others.add(v4)
            continue
        found[key].append(em_mdnsscan.Finding(
            service=key, name=name, address=v4, port=info.port or 0,
            target=(info.server or ""), txt=txt))

    cfg = await loop.run_in_executor(
        None, db.get_effective_device_config, device_id)
    live = _live(device_id)
    # `row` is a sqlite3.Row, which indexes but has no .get — see the guard
    # in tests/test_deploy.py. Prefer the live device's address: the stored
    # one is whatever it last registered from, and DHCP moves.
    stored_ip = row["ip"] or ""
    device_ip = (getattr(live, "ip", "") or stored_ip) if live else stored_ip

    verdicts = []
    for key in em_mdnsscan.SERVICES:
        enabled = bool(cfg.get(f"{key}Enabled"))
        # A disconnected device runs no endpoints at all — they are started
        # by the config push — so "not seen" then has nothing to do with the
        # network. Passed in rather than inferred downstream, because the
        # verdict is the only place that judgement belongs.
        v = em_mdnsscan.verdict(key, found[key], device_ip, enabled,
                                connected=live is not None)
        note = None
        mine = [f for f in found[key] if f.address and f.address == device_ip]
        compared = None
        port_open = None
        if mine:
            note = em_mdnsscan.txt_note(mine[0].txt)
            if key == "airplay":
                # Which GENERATION this is, and how the network compares. Our
                # own address is excluded because this build never advertises
                # the type at all — counting ourselves would be impossible
                # rather than merely wrong.
                gen = em_mdnsscan.airplay_generation_note(
                    len(airplay2_others - {device_ip}))
                note = f"{note} {gen}" if note else gen
            # What the OTHER receivers on this network say that we do not.
            # Same browse, same instant, same LAN — which is what makes this
            # worth more than a comparison against documentation. Collected
            # already; it used to be reduced to a count and thrown away.
            compared = em_mdnsscan.describe_comparison(
                em_mdnsscan.txt_compare(
                    mine[0].txt,
                    [f.txt for f in found[key]
                     if f.address and f.address != device_ip]))
            # **Advertised is not reachable, and nothing here had ever
            # checked.** Every plane in this system is dialled BY the
            # device, so "the endpoint answers" rested on a measurement
            # taken on the device against its own loopback — while from
            # another host on the same subnet both endpoints were silent
            # (#77, 2026-09-12). Spotify Connect and AirPlay both need the
            # phone to call the speaker, so an advertisement nobody can
            # connect to is the whole fault, and it rendered as success.
            port_open = await _tcp_reachable(mine[0].address, mine[0].port)
        verdicts.append({
            "service": v.service, "enabled": v.enabled,
            "reachable": v.reachable, "visible": v.visible,
            "running": v.running,
            "port_open": port_open,
            "detail": v.detail, "note": note, "compared": compared,
            "advertised": [f._asdict() for f in mine],
        })

    return _ok({
        "device_id": device_id,
        "device_ip": device_ip,
        "seconds": seconds,
        "summary": em_mdnsscan.summarise(
            [em_mdnsscan.Verdict(d["service"], d["enabled"], d["reachable"],
                                 d["visible"], d["detail"], d["running"])
             for d in verdicts]),
        "services": verdicts,
        # The count of OTHER hosts answering is what makes a negative mean
        # anything, so it is reported rather than left implicit.
        "others_seen": {k: len({f.address for f in v if f.address
                                and f.address != device_ip})
                        for k, v in found.items()},
    })

# Supervisor decisions kept on the device, surviving the reboot that /tmp does
# not. Must match SUP_LOG in device_payloads/start_server.sh.
# The device's persistent log, by name only. The DIRECTORY is no longer a
# single answer — a rename moved it and firmware in the field still reads the
# old one — so every read goes through em_devicepaths, which tries each in
# turn. Keeping the filename here means there is still exactly one place that
# says what the file is called.
SUPERVISOR_LOG_NAME = "supervisor.log"



# The boot partition this reads back and writes. Named, because every
# number in the reflash is checked against it.
BOOT_PARTITION_BYTES = 16 * 1024 * 1024


async def _emos_restore_good(live, device_id: str, say, verdict: str,
                             got: str) -> None:
    """Put the device's own rollback image back after a write that did not
    verify, and say plainly what state the partition is in.

    **This is the one repair emOS cannot make for itself.** Its rollback
    restores `boot-good.img` after three unconfirmed boots — from the init
    INSIDE the image that was just overwritten, so a partition holding half
    of something never reaches the code that would undo it. The device is
    still running, still reachable and still holding the good image at this
    moment; that window closes at the next power cut, and the next power cut
    is the thing nobody schedules.

    Two failing verdicts arrive here and they are not the same fault:

    - `different` — the partition holds something other than what was sent.
      The write is the suspect and the restore is the point.
    - `unreadable` — the read-back produced no digest at all, so nothing is
      known about the partition. That is not evidence of a bad write, but it
      is also not permission to leave an unverified boot partition in place:
      the previous image is the one this device is known to boot, so it goes
      back and the message says the verification, not the write, is what
      failed.

    Every outcome ends with a sentence about what happens at the next boot,
    because that is the only question the person reading this has.
    """
    trouble = ("does not hold what was sent" if verdict == "different"
               else f"could not be read back (the device said: {got[:120]})")
    say(f"The boot partition {trouble}. Putting the previous image back "
        f"before anything reboots.", "error")

    good = em_netflash.good_image(
        await _shell_run(live, em_netflash.good_image_cmd(), timeout=60.0))
    if good is None:
        say("Could not read the rollback image to restore it. DO NOT power "
            "the device off — it is still running the old emOS from RAM, and "
            "the next boot would come from a partition nothing here can "
            "vouch for. Reflashing again is the safe move; a cable and TWRP "
            "are the fallback.", "error")
        return

    out = await _shell_run(live, em_netflash.restore_cmd(), timeout=300.0,
                           idle=300.0)
    wrote = em_netflash.wrote_bytes(out)
    if wrote == 0:
        say(f"The restore did not run — the device said: {out.strip()[:300]}. "
            f"DO NOT power the device off; try the reflash again.", "error")
        return

    back = await _shell_run(live, em_netflash.read_back_cmd(good["size"]),
                            timeout=300.0, idle=300.0)
    verdict2, got2 = em_netflash.read_back_verdict(back, good["md5"])
    if verdict2 == "ok":
        say("The previous image is back and verified — the device is where it "
            "started, and its next boot is the emOS it is running now. "
            "Nothing is lost by trying the update again.")
    else:
        say(f"The restore did not verify either ({verdict2}: {got2[:120]}). DO "
            f"NOT power the device off. Ask for the reflash again while it is "
            f"still up; a cable and TWRP are the fallback.", "error")


async def _emos_reflash_steps(live, device_id: str) -> None:
    """Re-flash a device's emOS image over the network. No USB, no TWRP.

    The sequence, and why it is this one:

      1. Ask the device about itself — base, rollback image, free space.
      2. Read its own boot image off p10. The kernel and device trees in it
         are the device's and are reused verbatim; nothing else knows them.
      3. Build the new image HERE, with the packer the wizard uses. Doing it
         on the device would mean a second packer in shell, against the one
         whose byte-exactness is tested.
      4. Push it to /data, verified.
      5. Write it, read back exactly as many bytes as were written, compare.
      6. Reboot.

    **If this leaves a bad image, emOS repairs it without us.** init confirms
    a boot only when the network comes up and restores boot-good.img after
    three that were not confirmed. So the worst outcome of a wrong image here
    is an amber ring and the previous emOS, which is the outcome that makes
    doing this over the network defensible at all.

    Everything is written to the device log rather than returned, because the
    caller is a button that returns immediately: a transfer of this size
    outlives any request somebody is willing to watch.
    """
    def say(msg: str, level: str = "info") -> None:
        log.info(f"[reflash] {device_id}: {msg}")
        db.log_device(device_id, level, "reflash", msg)

    say("Network reflash requested.")

    # ── 1. What the device says about itself ─────────────────────────────────
    # `em_netflash.probe_cmd` is the same string the Updates tab sends to
    # decide whether to offer this at all, and asking it here rather than
    # keeping a second copy is what stops the panel and the flash it offers
    # from disagreeing about one device. The copy it replaces read free space
    # out of `awk '$4'`, which on this device's df layout is the BLOCK SIZE —
    # so the free-space refusal parsed nothing and had never run on the
    # hardware the whole feature is for.
    parsed = em_netflash.parse_probe(
        await _shell_run(live, em_netflash.probe_cmd(), timeout=30.0))
    if parsed is None:
        say("Could not ask the device anything — no shell session. Nothing "
            "has been written.", "error")
        return
    good, free_mb = parsed["good_image"], parsed["free_mb"]

    # ── 2. The device's own boot image ───────────────────────────────────────
    # The header first, so the length is known before megabytes move.
    head, why = await em_shell.pull_file(live, em_netflash.BOOT_DEV, 64)
    if head is None:
        say(f"Could not read the boot partition header: {why}. Nothing has "
            f"been written.", "error")
        return

    # arch is None, not "": it has not been ASKED yet. The sniffer needs the
    # kernel, and the kernel is the eleven megabytes this check exists to
    # avoid moving for a device we are going to refuse.
    verdict = em_netflash.preflight(
        getattr(live, "base_os", None), good, free_mb, head, None)
    if verdict is not None:
        say(verdict.message, "error")
        return

    length = em_emos_build.boot_image_len(head) or BOOT_PARTITION_BYTES
    say(f"Reading {length // 1024}KB of the boot partition "
        f"({'from its header' if length != BOOT_PARTITION_BYTES else 'the whole partition — the header was not readable'}).")
    reference, why = await em_shell.pull_file(live, em_netflash.BOOT_DEV, length)
    if reference is None:
        say(f"Could not read the boot image: {why}. Nothing has been written.",
            "error")
        return

    # Asked of the image rather than assumed, and re-run now that the whole
    # image is here: the architecture sniffer needs the kernel, not the header.
    arch = em_emos_build.reference_kernel_arch(reference)
    verdict = em_netflash.preflight(
        getattr(live, "base_os", None), good, free_mb, reference, arch)
    if verdict is not None:
        say(verdict.message, "error")
        return

    # ── 3. Build ─────────────────────────────────────────────────────────────
    init_bin, sbin, version, err = await em_emos_ota.fetch_payload(
        arch, getattr(live, "board", None))
    if err is not None:
        say("Could not get an emOS init for this device's kernel from the "
            "latest release. Nothing has been written.", "error")
        return
    # `arch` is NOT passed: build_emos_image reads it off the reference itself,
    # for the reason split_reference gives — the device's own image is the only
    # thing that knows. `sbin` is emOS's WiFi userspace, which _fetch_emos_
    # payload returns populated only for a 32-bit kernel and empty otherwise,
    # so a FireOS 5 device is not moved off Amazon's working supplicant as a
    # side effect of an unrelated update.
    try:
        built = await asyncio.get_event_loop().run_in_executor(
            None, em_emos_build.build_emos_image, reference, init_bin, version,
            "", sbin)
    except em_emos_build.BuildError as e:
        say(f"Could not build an image from this device's own boot partition: "
            f"{e}. Nothing has been written.", "error")
        return
    image, want = built["image"], built["md5"]
    say(f"Built {version} for this device's {arch} kernel "
        f"({built['size']} bytes, md5 {want}).")

    # ── 4. Push ──────────────────────────────────────────────────────────────
    # 644: this is data that dd reads, not something anything execs. The
    # default 755 would work and would also be the only executable boot image
    # on the device, which is the kind of detail that misleads later.
    sent = await _stream_file_to_device(live, image, em_netflash.STAGE_IMG,
                                        mode="644", require_verify=True)
    if not sent:
        say(f"Could not stage the image on the device: {sent}. Nothing has "
            f"been written to the boot partition.", "error")
        return

    staged = em_netflash.stage_size(
        await _shell_run(live, em_netflash.stage_size_cmd(), timeout=30.0))
    if staged != len(image):
        say(f"The staged image is {staged} bytes where {len(image)} were sent, "
            f"so it is not what we built. Nothing has been written to the boot "
            f"partition.", "error")
        return

    # ── 5. Write, and check the bytes rather than the blocks ─────────────────
    #
    # Both writes run with a long `idle`: dd says nothing until it is done, so
    # the default five-second silence budget would return an empty string
    # while the device was still writing a boot partition.
    say("Writing the boot partition.")
    out = await _shell_run(live, em_netflash.flash_cmd(), timeout=300.0,
                           idle=300.0)
    # dd's own account of the write, which used to be discarded. It is the
    # only thing on this path that can name a cause, and its absence is what
    # made the first two failures unattributable — the device had said
    # exactly what was wrong, into a variable nobody read.
    wrote = em_netflash.wrote_bytes(out)
    if wrote == 0:
        say(f"The write did not run — the device said: {out.strip()[:300]}. "
            f"Nothing has been written to the boot partition.", "error")
        return
    if wrote is not None and wrote != len(image):
        say(f"dd wrote {wrote} bytes of {len(image)}. The device said: "
            f"{out.strip()[:300]}", "error")
    elif wrote is None:
        say(f"dd reported nothing recognisable: {out.strip()[:300]}. Reading "
            f"the partition back to find out what happened.")

    back = await _shell_run(live, em_netflash.read_back_cmd(len(image)),
                            timeout=300.0, idle=300.0)
    verdict, got = em_netflash.read_back_verdict(back, want)
    if verdict != "ok":
        await _emos_restore_good(live, device_id, say, verdict, got)
        return
    say(f"Verified. Rebooting into {version}; if it cannot reach the network, "
        f"emOS restores the previous image by itself after three boots.")

    # ── 6. Reboot ────────────────────────────────────────────────────────────
    # Amazon's /system/bin/reboot cannot reboot an emOS device — it talks to a
    # property service that is not running and fails with ENOENT naming a
    # socket. busybox's goes through the syscall.
    await _shell_run(live, "busybox reboot || reboot", timeout=15.0)


def register(app: web.Application) -> None:
    """Die elf Fork-Routen. Reihenfolge wie in em_api.create_app frueher."""
    # Diagnose
    app.router.add_post("/api/devices/{id}/supervisor_log", _post_fetch_supervisor_log)
    app.router.add_post("/api/devices/{id}/net_diag",       _post_device_net_diag)
    app.router.add_post("/api/devices/{id}/exec",           _post_device_exec)
    app.router.add_get("/api/devices/{id}/mdns_scan",       _get_device_mdns_scan)

    # Binaerspeicher fuer die Streaming-Endpunkte (#16)
    app.router.add_get("/api/endpoint_binaries",            _get_endpoint_binaries)
    app.router.add_post("/api/endpoint_binaries/{kind}",    _post_endpoint_binary_upload)
    # Die veroeffentlichte Fassung nehmen, ueber allem schon Gespeicherten.
    # Der automatische Abgleich tut das absichtlich nie: er kann eine bewusste
    # Handablage nicht von einem Speicher unterscheiden, der vor der Provenienz
    # gefuellt wurde — also entscheidet das der Mensch, und zwar hier.
    app.router.add_post("/api/endpoint_binaries/{kind}/use_published",
                        _post_endpoint_use_published)
    app.router.add_get("/api/devices/{id}/endpoint_binaries",
                       _get_device_endpoint_bins)
    app.router.add_post("/api/devices/{id}/endpoint_binaries/{kind}",
                        _post_device_endpoint_bin)

    # emOS: der Zustand und das Neu-Flashen. Die Aktualisierung selbst liegt
    # bei upstream (em_routes_updates -> em_emos_ota).
    app.router.add_get("/api/devices/{id}/emos",            _get_device_emos)
    app.router.add_post("/api/devices/{id}/emos_reflash",   _post_emos_reflash)
