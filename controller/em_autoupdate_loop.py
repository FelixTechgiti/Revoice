"""
Die automatische Firmware-Aktualisierung — die Schleife, nicht die Regel.

Die Entscheidung, ob ein Geraet jetzt aktualisiert werden darf, liegt in
`em_autoupdate` und ist rein. Hier steht, was sie jede Minute fragt: welche
Geraete es gibt, ob das Wartungsfenster offen ist, und das Anhalten, sobald
eine Aktualisierung fehlschlaegt.

Upstream hat diese Schleife beim Sync vom 2026-12-29 nicht; sie stand bei uns
in em_api.py, das upstream auf 300 Zeilen zerlegt hat. Eigene Datei aus dem
Grund, aus dem em_routes_fork eine ist: was upstream nicht kennt, fasst
upstream auch nicht an.
"""

from __future__ import annotations

import asyncio
import logging

import em_events
from typing import Optional
import time

import em_autoupdate
import em_db as db
import em_ota
import em_releases
import em_state

log = logging.getLogger("revoice.api")

# Fehler je Geraet, damit ein Fehlschlag nicht jede Minute wiederholt wird.
_update_errors: dict[str, str] = {}


# Duenne Huellen um upstreams neue Namen. Sie stehen hier, damit die
# Schleife unten genau die Namen benutzt, die tests/test_autoupdate_loop.py
# in seinen Stub-Namensraum legt — der Test fuehrt den QUELLTEXT dieser
# Funktionen aus, statt das Modul zu importieren (es zieht den ganzen
# Controller mit), und ein Test, der andere Namen stellt als der Code
# benutzt, prueft eine Reimplementierung statt des Ausgelieferten.

async def _get_cached_release():
    return await em_releases.cached_firmware()


async def _fetch_latest_release(force: bool = False):
    return await em_releases.fetch_firmware(force=force)


async def _run_update(device_id, release, *args, **kw):
    return await em_ota.run_update(device_id, release, *args, **kw)


def _live(device_id: str):
    return em_state.live(device_id)


def _live_items():
    return em_state.live_items()


# Last OTA failure per device, surfaced as `update_error` in /api/devices so
# the dashboard (fleet deploy modal + per-device update log) can show *why* a
# tile stopped progressing instead of sitting at "updating…" forever. Set by
# _update_failed on every _run_update/_run_rollback failure path; cleared when
# a new update starts and on confirmed success. In-memory by design — a
# controller restart clears stale errors along with the update tasks
# themselves.
_update_errors: dict[str, str] = {}

# How often the auto-update scheduler looks. Not the window's resolution:
# the window is checked at every tick, so a coarse tick only delays the FIRST
# device of the night. Five minutes because the thing being decided takes
# minutes to run and the alternative — a tight loop reading config and
# building a device list — costs the event loop that sends speaker periods.
AUTO_UPDATE_TICK_S = 300

# Stop-after-a-failure, for the length of one window. Walking a fleet into the
# same wall unattended is the specific failure this guards: the first device
# that does not come back is evidence about the BINARY, not about that device,
# and the remaining ones are worth more than the convenience of not waiting
# for a person.
_auto_update_halted: Optional[str] = None

def _auto_update_settings() -> tuple[bool, Optional[em_autoupdate.Window]]:
    """The two stored values, parsed. Read every tick, so a change takes
    effect without a restart — the same contract release_poll_loop has."""
    enabled = (db.get_config("auto_update_enabled", "0") or "0").strip() == "1"
    window = em_autoupdate.parse_window(db.get_config("auto_update_window", ""))
    return enabled, window

def _auto_update_device_view(row) -> em_autoupdate.DeviceView:
    """One database row plus its live object, as the decision sees it."""
    device_id = row["device_id"]
    live = _live(device_id)
    cfg = db.get_device_config(device_id)
    caps = set(getattr(live, "capabilities", None) or []) if live else set()
    return em_autoupdate.DeviceView(
        device_id=device_id,
        approved=bool(row["approved"]),
        online=live is not None,
        busy=bool(live is not None and getattr(live, "is_busy", lambda: False)()),
        audio_source=getattr(live, "local_audio_source", None) if live else None,
        audio_state_capable="audio_state" in caps,
        endpoints_enabled=bool(
            cfg.get("spotifyEnabled")
            or cfg.get("airplayEnabled")
            or cfg.get("sendspinEnabled")
        ),
        firmware_ver=row["firmware_ver"],
        updating=(device_id in em_ota.in_progress
                  or device_id in em_ota.queued),
    )

async def auto_update_loop() -> None:
    """
    Install firmware on idle devices, one at a time, inside the operator's
    window (#21).

    It does not bypass anything: it calls the same `_run_update` the button
    does, behind the same `_ota_lock`, and every refusal that endpoint makes
    still applies. What it adds is WHEN, and the answer to that is the whole
    feature — a voice assistant that reboots mid-sentence at 19:30 is worse
    than one that is a version behind.

    An update that happened while nobody watched has to be findable
    afterwards, so every start, outcome and halt is a log event on the device
    itself. The first sign of an unattended update must never be a version
    number nobody recognises.
    """
    await asyncio.sleep(60)  # let devices reconnect before judging them idle

    while True:
        try:
            await _auto_update_tick()
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001  one bad tick must not end the loop; the next window retries
            log.error(f"[api] Auto-update tick failed: {e}")
        await asyncio.sleep(AUTO_UPDATE_TICK_S)

async def _auto_update_tick() -> None:
    """One pass. Split out so it can be driven directly."""
    global _auto_update_halted

    loop = asyncio.get_event_loop()
    enabled, window = await loop.run_in_executor(None, _auto_update_settings)

    now_local = time.localtime()
    now_minutes = now_local.tm_hour * 60 + now_local.tm_min

    # Leaving the window clears the halt. A halt is about one night's
    # evidence, not a permanent verdict: the next window starts fresh, by
    # which time either a person has looked or the release has moved on.
    if window is None or not em_autoupdate.in_window(now_minutes, window):
        _clear_auto_update_halt()
        return
    if not enabled or _auto_update_halted:
        return

    release = await _get_cached_release()
    target = (release or {}).get("version")

    rows = await loop.run_in_executor(None, db.get_all_devices)
    views = [
        await loop.run_in_executor(None, _auto_update_device_view, row)
        for row in rows
    ]
    chosen, _skipped = em_autoupdate.next_candidate(
        enabled=enabled,
        window=window,
        now_minutes=now_minutes,
        target_version=target,
        devices=views,
    )
    if chosen is None:
        return

    device_id = chosen.device_id
    log.info(f"[api] [{device_id}] auto-update: installing {target}")
    await em_events.push_log(
        device_id, "info", "controller",
        f"Automatic update to {target} started (inside the update window)")

    await _run_update(device_id, release)

    # `_run_update` records its own failure; this reads the verdict rather
    # than repeating the work. A device that did not come back is evidence
    # about the binary, so the rest of the fleet waits for a person.
    err = _update_errors.get(device_id)
    if err:
        _auto_update_halted = device_id
        log.warning(f"[api] auto-update halted after {device_id}: {err}")
        await em_events.push_log(
            device_id, "error", "controller",
            f"Automatic update failed — no further devices will be updated "
            f"automatically until the next window: {err}")
    else:
        await em_events.push_log(
            device_id, "info", "controller",
            f"Automatic update to {target} finished")

def _clear_auto_update_halt() -> None:
    global _auto_update_halted
    if _auto_update_halted is not None:
        log.info("[api] auto-update halt cleared — window closed")
        _auto_update_halted = None
