"""
The controller's own health readout, and what it must do when a reading is
not available.

Every figure here is optional by design: this runs under an add-on, under
plain Docker and on a developer's laptop, and the three disagree about what
procfs, cgroups and glibc offer. The rule the whole module follows is that a
reading nobody could take is ABSENT — never zero, and never an exception out
of a support bundle, which is collected exactly when something is already
wrong.

The failure branches are therefore most of the behaviour, and on a machine
that has everything they never run. So they are driven here.
"""
import builtins
import logging
import os
import shutil

import em_process_stats as ps
import em_recordings


def test_every_optional_reading_is_absent_rather_than_zero(monkeypatch):
    # A host with no procfs, no cgroup, no load average, no disk usage and
    # no database file: the stats still come back, and say nothing they did
    # not measure.
    def no_open(*a, **k):
        raise OSError("no procfs here")

    def no_load():
        raise OSError("no load average")

    def no_usage(_p):
        raise OSError("no such filesystem")

    monkeypatch.setattr(builtins, "open", no_open)
    monkeypatch.setattr(os, "getloadavg", no_load)
    monkeypatch.setattr(shutil, "disk_usage", no_usage)
    monkeypatch.setattr(em_recordings, "recordings_dir",
                        lambda: (_ for _ in ()).throw(OSError("none")))

    stats = ps.controller_stats()

    for absent in ("mem_total_mb", "mem_available_mb", "mem_limit_mb",
                   "rss_mb", "load_1", "data_used_mb", "data_free_mb",
                   "recordings_mb"):
        assert absent not in stats, f"{absent} was reported without a reading"
    # What never depends on the host is still there.
    assert stats["python"] and stats["platform"]
    assert "loop_lag_peak_ms" in stats
    assert stats["uptime_s"] >= 0


def test_an_unset_cgroup_limit_is_not_a_limit(monkeypatch):
    # v1 writes a sentinel near 2^63 when nothing is capped. Reporting it
    # would show a container with 8 exabytes of headroom, which reads as a
    # real measurement.
    monkeypatch.setattr(ps, "_read_first_line", lambda p: str(2 ** 63 - 1))
    stats = ps.controller_stats()
    assert "mem_limit_mb" not in stats


def test_max_is_not_a_limit_either(monkeypatch):
    # cgroup v2 spells "no limit" as the word.
    monkeypatch.setattr(ps, "_read_first_line", lambda p: "max")
    stats = ps.controller_stats()
    assert "mem_limit_mb" not in stats


def test_a_real_cgroup_limit_is_reported(monkeypatch):
    monkeypatch.setattr(ps, "_read_first_line", lambda p: str(512 * 1048576))
    stats = ps.controller_stats()
    assert stats["mem_limit_mb"] == 512.0


def test_the_first_seconds_of_a_run_report_no_lifetime_cpu(monkeypatch):
    # startup cost divided by almost nothing reads as 1147% and looks like a
    # controller on fire. Omitted rather than reported wrong.
    monkeypatch.setattr(ps, "PROCESS_START", ps.time.time())
    assert "cpu_pct_life" not in ps.controller_stats()


def test_a_settled_run_reports_lifetime_cpu(monkeypatch):
    monkeypatch.setattr(ps, "PROCESS_START", ps.time.time() - 600.0)
    stats = ps.controller_stats()
    assert "cpu_pct_life" in stats
    assert stats["uptime_s"] >= 600


def test_the_log_ring_is_attached_to_the_root_logger():
    root = logging.getLogger()
    before = list(root.handlers)
    try:
        ps.install_log_ring("%(levelname)s %(message)s")
        assert ps.log_ring in logging.getLogger().handlers
        logging.getLogger("em.test").warning("a line a bundle should carry")
        assert any("a line a bundle should carry" in ln
                   for ln in ps.log_ring.tail())
    finally:
        root.handlers[:] = before


def test_sampling_cpu_costs_one_reading_and_never_raises():
    # It rides em_controller's 1s ticker, so an exception here would take the
    # ticker with it.
    ps.sample_cpu()
    ps.sample_cpu()


def test_releasing_memory_is_a_no_op_where_libc_has_no_malloc_trim(monkeypatch):
    # musl and macOS have none. A missing symbol must not reach the caller,
    # which is a worker thread nobody is watching.
    monkeypatch.setattr(ps.ctypes.util, "find_library", lambda _n: None)
    ps.release_freed_memory()

    class NoTrim:
        def __getattr__(self, _name):
            raise AttributeError("no malloc_trim")

    monkeypatch.setattr(ps.ctypes.util, "find_library", lambda _n: "c")
    monkeypatch.setattr(ps.ctypes, "CDLL", lambda _n: NoTrim())
    ps.release_freed_memory()
