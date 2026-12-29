"""
Fill the fleet's endpoint store from the published release, and give each
device the binaries its own toggles ask for.

Its own module rather than part of em_routes_fork, because em_reconcile calls
it on every connect and a route module may not be imported from below
(tests/test_layering.py). The routes import it too, for the panel and the
hand-clicked "use the published build".

The rules behind every line here are in controller/CLAUDE.md under "And it
fills itself" — in particular that the fetch is gated on the DEVICE'S OWN
TOGGLE rather than on a release existing, that the controller replaces only
what the controller wrote, and that the transfer is serialised under the
firmware OTA's own queue because three concurrent ones were measured stalling
the event loop for 11.1 seconds.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import Optional

import em_db as db
import em_endpoint_bins
import em_endpoint_release
import em_endpoint_restart
import em_events
import em_ota
import em_releases
import em_shell
import em_state

log = logging.getLogger("revoice.api")

# How long one endpoint binary may hold the update queue. Same shape as
# em_ota.MAX_HOLD_S and smaller, because there is no reboot to wait out:
# `await ws.send(line)` in the base64 loop is the one step that is not itself
# wait_for-bounded, so a device that stops reading would hold the whole
# fleet's queue rather than only stalling itself.
ENDPOINT_MAX_HOLD_S = 300.0

_endpoint_store_lock = asyncio.Lock()
_endpoint_store_ts: float = 0.0


ENDPOINT_POLL_TTL = 3600.0


_endpoint_digests: dict = {}


_endpoint_release_ts: float = 0.0


_endpoint_release_cache: Optional[dict] = None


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
    out = await em_shell.run(live, em_endpoint_bins.stat_command(k), timeout=30.0)
    return em_endpoint_bins.parse_stat(out)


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

    repo = await asyncio.get_event_loop().run_in_executor(
        None, db.get_config, "github_repo", em_releases.DEFAULT_GITHUB_REPO)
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
    live = em_state.live(device_id)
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
    await em_events.push_log(device_id, "info", "controller", note)
    return restarted, note


async def _refresh_endpoint_store(force: bool = False) -> None:
    """
    Fill `endpoint_bins/` from the published release, if it is not already
    what that release published.

    Best-effort throughout: every failure leaves the store exactly as it was
    and logs. The store having an older binary is a working device on an
    older endpoint; the store being emptied by a failed refresh is a device
    with no endpoint at all, so nothing here ever removes anything.

    **Never overwrites a binary the controller did not write.** The decision
    is `em_endpoint_release.needs_fetch` against the provenance record — a
    stored md5 that is not the one we recorded belongs to whoever uploaded
    it, and replacing a patched build on a timer with nothing said is the
    kind of help nobody asks for twice.
    """
    global _endpoint_store_ts
    async with _endpoint_store_lock:
        now = time.monotonic()
        if not force and _endpoint_store_ts and (now - _endpoint_store_ts) < ENDPOINT_POLL_TTL:
            return
        _endpoint_store_ts = now

        release = await _fetch_latest_endpoints_release(force=force)
        if release is None:
            return

        loop = asyncio.get_event_loop()
        prov = await loop.run_in_executor(None, em_endpoint_release.read_provenance)
        store = await loop.run_in_executor(None, em_endpoint_bins.scan)
        wanted = em_endpoint_release.needs_fetch(release["tag"], prov, store,
                                                 _endpoint_digests)
        if not wanted:
            return

        kinds = dict((prov.get("kinds") or {}))
        changed = False
        for key in wanted:
            k = em_endpoint_bins.KINDS[key]
            asset = release["assets"][key]
            log.info(f"[api] fetching {k.filename} from {release['tag']}")
            data = await em_releases.download(asset["url"])
            if not data:
                continue
            # The same header check the upload endpoint applies. A release
            # asset is not more trustworthy than a person's upload — the
            # workflow that built it can be edited, and a host build that
            # reached a release would otherwise be installed on every device
            # in the fleet automatically, which is strictly worse than one
            # somebody had to click.
            problem = em_endpoint_bins.elf_problem(data)
            if problem:
                log.error(f"[api] {release['tag']} published a {k.filename} "
                          f"that is {problem} — not storing it")
                continue
            digest = em_endpoint_bins.md5_hex(data)
            try:
                await loop.run_in_executor(None, _write_endpoint_store, k, data)
            except OSError as e:
                log.warning(f"[api] could not store {k.filename}: {e}")
                continue
            kinds[key] = {"md5": digest, "size": len(data)}
            changed = True
            log.info(f"[api] stored {k.filename} {len(data):,} bytes "
                     f"md5={digest[:8]}… from {release['tag']}")

        if changed:
            await loop.run_in_executor(
                None, em_endpoint_release.write_provenance,
                {"tag": release["tag"], "kinds": kinds})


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

def notify_endpoint_restart_result(device_id: str, kind: str,
                                   restarted: bool) -> None:
    """Called by em_control_handlers when a device answers an
    endpoint_restart. Without it every ask times out at
    ENDPOINT_RESTART_TIMEOUT_S and reports "no answer", which the install
    then has to render as "cannot tell" for a restart that worked."""
    fut = _endpoint_restart_waiters.get((device_id, kind))
    if fut is not None and not fut.done():
        fut.set_result(bool(restarted))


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
    except Exception as e:  # noqa: BLE001  the device's answer is advisory; no answer is reported as None rather than raised
        log.warning(f"[api] [{live.device_id}] endpoint_restart({kind}) "
                    f"failed: {e}")
        return None
    finally:
        _endpoint_restart_waiters.pop(key, None)


async def _sync_endpoint_bins(live, device_id: str) -> None:
    """
    On connect: give a device the endpoint binaries its own toggles ask for.

    The fourth reconcile payload, and the one that removes the last manual
    step from Spotify Connect and AirPlay. It refreshes the fleet store from
    the published release first — cheap after the first time, and it is the
    only place that ever needs to — then installs per kind.

    Quiet when there is nothing to do, which is the ordinary case on a fleet
    that reconnects often: one shell round trip per enabled endpoint and no
    log line.
    """
    loop = asyncio.get_event_loop()
    effective = await loop.run_in_executor(
        None, db.get_effective_device_config, device_id)
    # The toggle-and-capability gate lives in em_endpoint_bins and is shared
    # with install_needed. It used to be spelled out here too, and the two
    # disagreed about a kind with no toggle: `effective.get(None)` is falsy,
    # so the resolver shim was dropped before install_needed — which knows
    # about toggle-less kinds — was ever asked.
    wanted = [k for k in em_endpoint_bins.KINDS.values()
              if em_endpoint_bins.wants_install(
                  k, getattr(live, "capabilities", None), effective)]
    if not wanted:
        return

    try:
        await _refresh_endpoint_store()
    except Exception as e:  # noqa: BLE001  a store that could not be refreshed is the store it was, which is very often right
        # A store that could not be refreshed is a store with whatever it had
        # before, which is very often the right binary already. Carry on.
        log.warning(f"[api] endpoint store refresh failed ({e}) — using what "
                    f"is already stored")

    for k in wanted:
        live_now = em_state.live(device_id)
        if live_now is None:
            return
        live = live_now
        # The status read is cheap and stays OUTSIDE the lock: it is one shell
        # round trip, and the common answer is "nothing to do", which must not
        # queue behind another device's transfer.
        status = await _read_endpoint_status(live, k)
        why = em_endpoint_bins.install_needed(
            k, getattr(live, "capabilities", None), effective, status)
        if why is None:
            continue

        # SERIALISED under the firmware OTA's own lock, one kind at a time.
        # This is the same work in the same cost class — ~9MB of base64 over
        # the shell plane, CPU-bound in this process — and three concurrent
        # firmware OTAs were measured stalling the event loop for 11.1s, which
        # is the loop that sends speaker periods and LED frames. The automatic
        # path makes that MORE likely rather than less: a controller restart
        # reconnects the whole fleet at once, so every device would reach this
        # within the same second. Per kind rather than per device, so a
        # hand-clicked firmware update can interleave between the two binaries
        # instead of waiting for both.
        em_ota.queued.add(device_id)
        try:
            await em_ota.queue.acquire()
        finally:
            em_ota.queued.discard(device_id)
        try:
            await asyncio.wait_for(
                _install_endpoint_locked(device_id, k, why),
                timeout=ENDPOINT_MAX_HOLD_S)
        except asyncio.TimeoutError:
            log.warning(f"[api] [{device_id}] {k.filename} install abandoned "
                        f"after {ENDPOINT_MAX_HOLD_S:.0f}s so the queue could "
                        f"continue")
            await em_events.push_log(device_id, "warn", "controller",
                                  f"{k.filename} install timed out")
        finally:
            em_ota.queue.release()


async def _install_endpoint_locked(device_id: str, k, why: str) -> None:
    """
    One endpoint binary onto one device, with `_ota_lock` already held.

    Split out for `_run_update_locked`'s reason: the hold has to be bounded,
    and `await ws.send(line)` in the base64 loop is the one step in the
    transfer that is not itself `wait_for`-bounded — a device that stops
    reading applies backpressure and hangs there, which before the lock stalled
    one device and now would hold the queue.

    The live Device is re-fetched here rather than passed in, because the
    transfer takes a shell session over a link measured at 5-7% packet loss and
    the connection can go in the middle: assigning the status onto a Device
    that has since been replaced writes it where nothing reads it, and the
    dashboard then shows the toggle disabled after an install that worked.
    """
    live = em_state.live(device_id)
    if live is None:
        return
    entry = em_endpoint_bins.stored(k)
    if entry is None:
        return
    log.info(f"[api] [{device_id}] installing {k.filename}: {why}")
    await em_events.push_log(device_id, "info", "controller",
                          f"Installing {k.filename} "
                          f"({entry['size'] / 1024 / 1024:.1f} MB)")
    data = await asyncio.get_event_loop().run_in_executor(
        None, em_endpoint_bins.store_path(k).read_bytes)
    result = await em_shell.stream_file(live, data, k.dest,
                                          mode="755", require_verify=True)
    if not result:
        # str(result) is the STAGE's own detail: "could not open a shell — no
        # data was sent" and "arrived corrupt" want different next steps, and
        # one message for both is what sent #121 looking at the wrong half.
        log.warning(f"[api] [{device_id}] {k.filename} install failed at "
                    f"stage {result.stage}: {result}")
        await em_events.push_log(device_id, "warn", "controller",
                              f"{k.filename} install failed — {result}")
        return
    live = em_state.live(device_id)
    if live is None:
        return
    fresh = await _read_endpoint_status(live, k)
    if fresh is not None:
        setattr(live, k.status_attr, fresh)
    await em_events.push_log(device_id, "info", "controller",
                          f"{k.filename} installed at {k.dest}")
    # Same restart as the hand-clicked install, and for longer the stronger
    # case: this path runs on connect, so it is how most devices get most of
    # their binaries, with nobody watching the answer.
    await _restart_after_install(device_id, k)
