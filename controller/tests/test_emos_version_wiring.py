"""
The emOS version's path from the image to the fleet list, at its five seams.

`em_updates` is unit-tested on its own; what cannot be unit-tested is whether
anything CARRIES the value, because the suite cannot import em_controller or
the firmware. That is the half worth guarding, and every seam here fails
SILENTLY when it breaks: the version simply reads as unknown, which is the
answer a device with no emOS also gives, so nothing goes red and no panel
looks wrong — it just stops being able to tell anyone that an update exists.

Which is the state this feature was added to end (#255).
"""

import re
from pathlib import Path

import apisrc
import em_platform

ROOT = Path(__file__).resolve().parents[2]
CONTROLLER = (ROOT / "controller" / "em_controller.py").read_text()
# Seit dem Upstream-Sync vom 2026-12-29 ist em_api 300 Zeilen gross; die
# Routen liegen in em_routes_*, die Geraetesicht in em_device_view.
API = apisrc.source()
DB = (ROOT / "controller" / "em_db.py").read_text()
DASHBOARD = (ROOT / "controller" / "static" / "dashboard.jsx").read_text()
PLATFORM_GO = (ROOT / "device" / "internal" / "platform" / "platform.go").read_text()
CONTROL_GO = (ROOT / "device" / "internal" / "client" / "control.go").read_text()
BUILD_SH = (ROOT / "emos" / "build.sh").read_text()


def test_the_wire_key_matches_at_both_ends():
    """
    A typo here is a version that is never reported, on every device, for
    ever — and it looks exactly like firmware that is too old to say. Same
    reasoning as the capability-string mirroring.
    """
    assert em_platform.VERSION_REGISTER_KEY == "emos_ver"
    assert f'"{em_platform.VERSION_REGISTER_KEY}": platform.Ver()' in CONTROL_GO


def test_the_firmware_reads_the_field_emos_actually_stamps():
    """
    `emos/build.sh` writes the os-release, `platform.Version` reads it. Two
    programs, one format, and nothing else connects them — a rename on either
    side is a value that silently stops being found.
    """
    assert "VERSION_ID=" in BUILD_SH
    assert 'strings.HasPrefix(line, "VERSION_ID=")' in PLATFORM_GO


def test_it_rides_the_register_message_and_not_the_stats_tick():
    """
    A static property of the boot, like `base_os` beside it — which shipped
    on the stats report for exactly one commit and cost 240s of OTA timeouts
    because its consumer asked ~30s earlier than the answer arrived.

    Pinned by proximity: the two keys are emitted from the same literal, so a
    later move of one past the other is caught here rather than in the field.
    """
    reg = CONTROL_GO.split('"base_os": platform.Base(),')
    assert len(reg) == 2, "base_os is no longer emitted where this test expects"
    assert '"emos_ver": platform.Ver()' in reg[1][:2000]


def test_the_controller_stores_it():
    assert "ALTER TABLE devices ADD COLUMN emos_ver TEXT" in DB
    assert "def set_device_emos_ver" in DB
    assert "em_dbwriter.submit(db.set_device_emos_ver, device_id, _ver)" in CONTROLLER


def test_a_falsy_value_never_overwrites_a_stored_one():
    """
    FireOS reports an empty string and old firmware reports nothing, and
    writing that NULL would erase the last known version of a device whose
    `base_os` already says it is not on emOS today. A stale version beside a
    corrected base is harmless; an erased one cannot be recovered without the
    device being on emOS again.
    """
    block = CONTROLLER.split("device._emos_ver = _ver")[1][:300]
    assert re.search(r"if _ver:\s*\n\s*em_dbwriter\.submit\(db\.set_device_emos_ver", block), (
        "the store is no longer guarded on a truthy value"
    )


def test_the_api_serves_the_stored_value_when_the_device_is_offline():
    """
    The whole point of storing it. A fleet is mostly offline at any moment,
    so a live-only answer would make the aggregated indicator go blank
    exactly when somebody looks at a fleet they have not touched in a week.
    """
    assert '"emosVer"' in API
    assert 'row["emos_ver"] if "emos_ver" in row.keys() else None' in API


def test_the_devices_list_never_fetches_the_release():
    """
    `/api/devices` is polled continuously by every open dashboard, so a fetch
    there is one outbound GitHub request per poll per user — the background
    traffic the update-check interval exists to bound. This fork paced it
    with a cache keyed on the last SUCCESS, which meant no gate at all while
    the fetch kept failing (#409).

    Upstream removed the call instead: the view reads
    `em_releases.emos_latest_version()`, a stored value. A read cannot be
    rate-limited, so the fault is gone by construction rather than by a
    timer, and this pins the property that makes that true.
    """
    view = (ROOT / "controller" / "em_device_view.py").read_text()
    assert "em_releases.emos_latest_version()" in view
    for forbidden in ("fetch_emos(", "_github_releases("):
        assert forbidden not in view, (
            f"em_device_view calls {forbidden} — /api/devices runs on every "
            "dashboard poll")


def test_a_failed_poll_does_not_evict_a_good_answer():
    """
    `_github_releases` returns None for a network blip, and treating that as
    "no release exists" flips every device to unknown on one dropped request
    — an indicator that flickers is one people learn to ignore.

    The remembered tag is only ever overwritten by a real one, and the read
    falls through to the stored config row, so neither a failed poll nor a
    controller restart can blank it.
    """
    src = (ROOT / "controller" / "em_releases.py").read_text()
    fn = src.split("def _remember_emos")[1].split("\ndef ")[0]
    assert re.search(r"if tag and tag != _emos_latest:", fn), (
        "the remembered tag is written unconditionally, so a failed poll "
        "clears it")
    reader = src.split("def emos_latest_version")[1].split("\nasync def ")[0]
    assert 'db.get_config("latest_emos_version"' in reader, (
        "the read does not fall back to the stored value, so a restart "
        "blanks every device's emOS indicator")


def test_the_dashboard_reads_the_answer_rather_than_re_deriving_it():
    """
    The row used to compare `device.firmware_ver` against the release itself,
    which is a second copy of a rule the server now owns — so the row and the
    device's own Updates tab were free to disagree about one device.
    """
    summary = DASHBOARD.split("function fleetSummary(")[1].split("\n}")[0]
    assert "d.updates?.state === 'available'" in summary
    assert "firmware_ver" not in summary, (
        "fleetSummary compares versions again — em_updates owns that rule"
    )


def test_the_badge_has_a_distinct_mark_for_unknown():
    """
    The one collapse that would undo the feature. Blank is what "current"
    looks like, so rendering an unreadable version as blank tells somebody
    nothing is waiting on a device nobody could ask.
    """
    badge = DASHBOARD.split("function updateBadge(")[1].split("\n}\n")[0]
    assert "u.state === 'unknown'" in badge
    assert "updatesUnreadable" in badge

def test_the_devices_list_actually_carries_the_tracks():
    """
    Something must CALL em_updates. Every other test here covers the module,
    the wire key or the dashboard's not re-deriving — and all of them passed
    through the one release where nothing called it at all.

    The 2026-12-29 sync moved the device payload out of em_api into
    em_device_view and left the `updates` field behind. `/api/devices` then
    carried no tracks, `updateBadge` returned null for every device, and the
    fleet list said nothing about a waiting firmware or emOS update — #255,
    undone, with a green suite. Reported from a running fleet on 2026-12-30
    as emOS updates being findable only one device at a time.

    So this asserts the CALL, not the module: that the payload has the key,
    that its value comes from em_updates rather than from a second comparison
    here, and that em_updates is imported where the payload is built.
    """
    import _sources

    path, _ = _sources.find_def("merge_device")
    src = _sources.code_only(_sources.source(path))
    # code_only unparses, so the key comes back single-quoted.
    assert "'updates':" in src, (
        f"{path.name} serves no `updates` key — the fleet list has no way to "
        "show that a device is behind")

    tracks = _sources.code_only(_sources.def_source("_update_tracks"))
    assert "em_updates.device_summary" in tracks and \
           "em_updates.device_tracks" in tracks, (
        "the tracks must come from em_updates, never from a comparison "
        "written again here")

    assert "import em_updates" in _sources.source(path), \
        f"{path.name} does not import em_updates"


def test_em_updates_is_not_dead_code():
    """
    A module nothing imports is a feature nothing runs. Cheap to assert and
    it is the shape that went unnoticed for a release: the unit tests kept
    em_updates green while the product had lost it.
    """
    import _sources

    callers = [m.name for m in _sources.MODULES
               if m.name != "em_updates.py"
               and "em_updates" in _sources.code_only(_sources.source(m))]
    assert callers, "no controller module imports em_updates"
