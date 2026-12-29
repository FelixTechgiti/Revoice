"""
`_collect_crash_log` is the one step of the connect-time reconcile that reads
a file off the device and then writes a marker saying it has been read, and
every way it can be wrong is silent.

A marker written after a probe that was never answered loses that boot's
kernel log for good. One written after a read that was cut short loses it the
same way, and the panel then shows the device as having booted cleanly —
which is the opposite of what the log said. A marker never written reports
the same crash on every reconnect for the life of the device.

None of that raises, and the device is the only place the evidence exists.
"""
import asyncio

import em_crashlog
import em_dbwriter
import em_events
import em_reconcile
import em_shell
import em_state


class Live:
    boot_id = 7


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def _shell(monkeypatch, answers, calls):
    """Answer each run() in order; a string short of OK_MARK is a silent shell."""

    async def run(live, cmd, timeout=None):
        calls.append(cmd)
        return answers.pop(0) if answers else ""

    monkeypatch.setattr(em_shell, "run", run)

    async def nap(_s):
        return None

    monkeypatch.setattr(asyncio, "sleep", nap)
    return calls


def _quiet(monkeypatch):
    """Nothing reaches the database or the event log unless a test looks."""
    pushed, written = [], []

    async def push_log(device_id, level, source, msg):
        pushed.append((device_id, level, source, msg))

    monkeypatch.setattr(em_events, "push_log", push_log)
    monkeypatch.setattr(em_dbwriter, "submit", lambda *a, **k: written.append(a))
    return pushed, written


MD5 = "0" * 32
OK = em_shell.OK_MARK
KMSG = em_crashlog.KMSG_PATH
SEEN = em_crashlog.SEEN_PATH


def test_a_silent_shell_writes_no_marker(monkeypatch):
    # Two attempts, neither answered. Writing the marker here would retire a
    # kernel log nobody has read.
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": live})
    calls = _shell(monkeypatch, ["", ""], [])
    _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert len(calls) == 2, "the probe is retried once"
    assert not any(f"> {SEEN}" in c for c in calls), \
        "wrote the handled-marker for a probe the device never answered"


def test_a_device_replaced_between_attempts_is_left_alone(monkeypatch):
    # The reconnect that replaced it brings its own reconcile; carrying on
    # here would run against a shell plane that belongs to somebody else.
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": Live()})
    calls = _shell(monkeypatch, ["", f"{MD5}  {KMSG}\n{OK}"], [])
    _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert len(calls) == 1, "kept going after the device was replaced"


def test_a_copy_already_handled_is_not_read_again(monkeypatch):
    # The marker file holds the same md5, so the probe's output carries it
    # twice. Reading the log again would report the same crash on every
    # reconnect for the life of the device.
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": live})
    calls = _shell(monkeypatch, [f"{MD5}  {KMSG}\n{MD5}\n{OK}"], [])
    _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert len(calls) == 1, "read the kernel log for a copy already handled"


def test_nothing_saved_is_not_an_error(monkeypatch):
    # A cold boot, or an init that predates the copy: the probe answers with
    # no digest at all.
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": live})
    calls = _shell(monkeypatch, [f"{OK}"], [])
    pushed, _ = _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert len(calls) == 1
    assert not pushed


def test_a_truncated_read_writes_no_marker(monkeypatch):
    # The probe answered, the read did not finish. The marker would retire a
    # log this controller has only half of.
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": live})
    calls = _shell(monkeypatch, [f"{MD5}  {KMSG}\n{OK}", "half a log, no mark"], [])
    pushed, written = _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert len(calls) == 2
    assert not any(f"> {SEEN}" in c for c in calls), \
        "retired a kernel log that was never read whole"
    assert not pushed and not written


def test_an_unclean_boot_is_reported_and_then_marked(monkeypatch):
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": live})
    log = "Unable to handle kernel NULL pointer dereference\n"
    calls = _shell(monkeypatch, [f"{MD5}  {KMSG}\n{OK}", log + OK], [])
    pushed, written = _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert pushed, "an unclean previous boot reached no log event"
    device_id, level, source, msg = pushed[0]
    assert (device_id, level, source) == ("D", "error", "kernel")
    assert msg
    assert written, "this boot's row was not told the previous one was unclean"
    assert written[0][1:3] == ("D", 7), "the verdict landed on another boot's row"
    assert written[0][3] is False
    assert calls[-1] == f"echo {MD5} > {SEEN}", \
        "the copy was read and not marked — it will be reported again"


def test_a_clean_boot_is_marked_without_an_event(monkeypatch):
    # The log is there and says nothing went wrong. Still marked, or it is
    # re-read on every reconnect; no event, or every restart looks like a
    # fault.
    live = Live()
    monkeypatch.setattr(em_state, "devices", {"D": live})
    calls = _shell(monkeypatch,
                   [f"{MD5}  {KMSG}\n{OK}", "reboot: Restarting system\n" + OK], [])
    pushed, written = _quiet(monkeypatch)

    _run(em_reconcile._collect_crash_log(live, "D"))

    assert not pushed, "a clean restart was reported as a crash"
    assert written and written[0][3] is True
    assert calls[-1] == f"echo {MD5} > {SEEN}"
