"""The GitHub hold-off: what a refusal asks for, and what a failure costs.

Written from the two specifications rather than from the one response that
was measured. `Retry-After` is RFC 9110 section 10.2.3 — delay-seconds or an
HTTP-date — and GitHub documents `x-ratelimit-remaining` with
`x-ratelimit-reset` for its primary limit, `retry-after` for its secondary
one, and neither for a secondary limit it does not care to explain.

The case that produced this module is the LAST of those: ten 403s in fifteen
seconds on 2026-12-29, none of them carrying a header, and a controller that
went straight back out each time.
"""

import email.utils
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import em_ghthrottle as gh


NOW = 1_700_000_000.0


# ── What a response asks for ──────────────────────────────────────────────

def test_retry_after_in_seconds_is_taken_literally():
    assert gh.retry_after_seconds({"Retry-After": "42"}, NOW) == 42.0


def test_retry_after_is_matched_whatever_its_case():
    # aiohttp hands back a case-insensitive multidict, a test or another
    # caller may hand back a plain dict, and GitHub sends it lowercase.
    for name in ("Retry-After", "retry-after", "RETRY-AFTER"):
        assert gh.retry_after_seconds({name: "7"}, NOW) == 7.0


def test_retry_after_accepts_the_http_date_form_the_rfc_also_allows():
    when = email.utils.formatdate(NOW + 120, usegmt=True)
    got = gh.retry_after_seconds({"Retry-After": when}, NOW)
    assert got == pytest.approx(120.0, abs=1.0)


def test_a_retry_after_date_in_the_past_is_zero_rather_than_negative():
    when = email.utils.formatdate(NOW - 300, usegmt=True)
    assert gh.retry_after_seconds({"Retry-After": when}, NOW) == 0.0


def test_a_junk_retry_after_falls_through_to_the_rate_limit_headers():
    headers = {"Retry-After": "soon",
               "x-ratelimit-remaining": "0",
               "x-ratelimit-reset": str(NOW + 90)}
    assert gh.retry_after_seconds(headers, NOW) == pytest.approx(90.0)


def test_the_reset_is_read_only_when_the_budget_is_actually_spent():
    # A reset time is present on EVERY response, including the successful
    # ones. Reading it without checking `remaining` would hold off for the
    # rest of the hour after a 404.
    headers = {"x-ratelimit-remaining": "57", "x-ratelimit-reset": str(NOW + 1800)}
    assert gh.retry_after_seconds(headers, NOW) is None


def test_a_reset_already_past_is_zero_rather_than_negative():
    headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(NOW - 5)}
    assert gh.retry_after_seconds(headers, NOW) == 0.0


def test_no_headers_at_all_is_not_an_answer():
    assert gh.retry_after_seconds({}, NOW) is None
    assert gh.retry_after_seconds(None, NOW) is None


# ── What that becomes as a delay ──────────────────────────────────────────

def test_a_refusal_that_explains_nothing_still_costs_the_default():
    # The measured case. GitHub's own guidance for an unheadered secondary
    # limit is to wait at least a minute; retrying at once is what turned a
    # burst into a stream.
    assert gh.throttle_delay(403, {}, NOW) == gh.DEFAULT_RETRY_S


def test_a_long_reset_is_capped_rather_than_honoured_whole():
    headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(NOW + 3600)}
    assert gh.throttle_delay(403, headers, NOW) == gh.MAX_RETRY_S


def test_both_statuses_github_uses_count_as_a_throttle():
    assert gh.is_throttle(403)
    assert gh.is_throttle(429)


def test_an_ordinary_failure_is_not_a_throttle():
    # A 404 is a repository that moved or a name typed wrong, and holding
    # every poll off for a minute would hide that behind a wait.
    for status in (404, 422, 500, 502):
        assert not gh.is_throttle(status)


# ── The shared gate ───────────────────────────────────────────────────────

def test_the_gate_starts_open():
    assert gh.Gate().blocked_for(NOW) == 0.0
    assert gh.Gate().reason == ""


def test_a_refusal_closes_the_gate_for_what_it_asked():
    gate = gh.Gate()
    assert gate.record_refusal(NOW, 403, {"Retry-After": "45"}, now_epoch=NOW) == 45.0
    assert gate.blocked_for(NOW) == 45.0
    assert gate.blocked_for(NOW + 44) == pytest.approx(1.0)
    assert gate.blocked_for(NOW + 45) == 0.0
    assert gate.blocked_for(NOW + 600) == 0.0


def test_a_non_throttle_failure_leaves_the_gate_open():
    gate = gh.Gate()
    assert gate.record_refusal(NOW, 500, {}, now_epoch=NOW) == 0.0
    assert gate.blocked_for(NOW) == 0.0


def test_a_second_refusal_never_shortens_a_hold_off_already_running():
    # Two pollers hit the wall within a second of each other and the second
    # answer may carry no header, or a shorter one. Taking the later value
    # would let the burst walk the deadline backwards.
    gate = gh.Gate()
    gate.record_refusal(NOW, 403, {"Retry-After": "300"}, now_epoch=NOW)
    gate.record_refusal(NOW + 1, 403, {}, now_epoch=NOW + 1)
    assert gate.blocked_for(NOW + 1) == pytest.approx(299.0)


def test_the_gate_names_a_reason_while_it_is_closed():
    gate = gh.Gate()
    gate.record_refusal(NOW, 429, {}, now_epoch=NOW)
    assert "429" in gate.reason


def test_a_success_reopens_the_gate():
    gate = gh.Gate()
    gate.record_refusal(NOW, 403, {"Retry-After": "600"}, now_epoch=NOW)
    gate.record_success(NOW + 1)
    assert gate.blocked_for(NOW + 1) == 0.0
    assert gate.reason == ""


def test_the_deadline_rides_the_monotonic_clock_not_the_wall_clock():
    # `X-RateLimit-Reset` is a Unix time, so the delay has to be worked out
    # against a wall-clock reading and then applied to a monotonic one. A
    # gate that stored the epoch value directly would wait decades, and a
    # clock correction mid-wait would move a deadline that must not move.
    gate = gh.Gate()
    monotonic = 1234.5
    headers = {"x-ratelimit-remaining": "0", "x-ratelimit-reset": str(NOW + 60)}
    gate.record_refusal(monotonic, 403, headers, now_epoch=NOW)
    assert gate.blocked_for(monotonic) == pytest.approx(60.0)
    assert gate.blocked_for(monotonic + 60) == 0.0


# ── Spacing the attempts of a caching poller ──────────────────────────────

def test_a_success_waits_the_callers_whole_interval():
    assert gh.retry_at(NOW, True, interval=3600) == NOW + 3600


def test_a_failure_waits_the_backoff_rather_than_coming_straight_back():
    # The fault this exists for: the emOS poll gated on its last SUCCESS, so
    # a failing fetch had no gate at all and /api/devices spent a request on
    # every dashboard refresh — three polls exactly sixty seconds apart.
    assert gh.retry_at(NOW, False, interval=3600) == NOW + gh.FAIL_RETRY_S


def test_a_failure_never_waits_longer_than_the_interval_itself():
    # A caller that polls every 30s must not be slowed to five minutes by
    # one failure; the backoff is a floor under the retry rate, not a new
    # interval imposed on everybody.
    assert gh.retry_at(NOW, False, interval=30) == NOW + 30


# ── That em_api actually uses it ──────────────────────────────────────────
#
# The suite cannot import em_api, and both halves of #409 fail SILENTLY when
# they come undone: the controller simply asks GitHub more often, which looks
# like nothing at all until a burst is refused. So these read the source.
#
# The emOS one is an AST check rather than a text match on purpose. What was
# wrong was not the presence of the assignment but its PLACE — inside the
# `if fresh:` branch, so only a success moved the clock. A grep cannot see
# that, and it is the whole bug.

import ast

# Seit dem Upstream-Sync vom 2026-12-29 wohnt das Release-Polling in
# em_releases, nicht mehr in em_api: upstream hat die Datei von 9250 auf
# 300 Zeilen zerlegt. Der Waechter zeigt auf das Modul, das die Anfrage
# heute stellt — sonst prueft er eine Datei, die nichts mehr tut.
EM_API = Path(__file__).resolve().parents[1] / "em_releases.py"


def _api_tree() -> ast.Module:
    return ast.parse(EM_API.read_text())


def _function(tree: ast.Module, name: str) -> ast.AST:
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return node
    raise AssertionError(f"em_api has no {name} — update this guard deliberately.")


def _code_only(node: ast.AST) -> str:
    """The function's source with comments and docstrings gone.

    This tree's recurring trap: the comments here quote the rule they
    explain, so a guard reading the raw text matches its own justification
    rather than the code obeying it.
    """
    clone = ast.parse(ast.unparse(node))
    for sub in ast.walk(clone):
        if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef,
                            ast.ClassDef, ast.Module)):
            body = getattr(sub, "body", [])
            if (body and isinstance(body[0], ast.Expr)
                    and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                sub.body = body[1:] or [ast.Pass()]
    return ast.unparse(clone)


def test_the_shared_fetcher_asks_the_gate_before_it_asks_github():
    code = _code_only(_function(_api_tree(), "_github_releases"))
    assert "_gh_gate.blocked_for" in code, (
        "_github_releases makes a request without consulting the hold-off. "
        "The limit is per address, so a poll let through while GitHub is "
        "refusing spends a request that cannot be answered and, on a "
        "secondary limit, extends it."
    )
    assert "_gh_gate.record_refusal" in code, (
        "_github_releases does not tell the gate about a refusal, so the "
        "hold-off never closes and every poller walks into the same wall."
    )


def test_the_dashboard_poll_does_not_reach_github() -> None:
    """The second half of #409, which upstream solved better.

    On this fork `/api/devices` called `_get_cached_emos_release`, whose
    interval gate was keyed on the last SUCCESS — so while the fetch kept
    failing there was no gate at all and an open dashboard spent a request a
    minute, for ever, feeding the very limit it was waiting out. Measured on
    2026-12-29 as three emOS polls exactly sixty seconds apart.

    Upstream removed the call instead of pacing it: the device view reads
    `em_releases.emos_latest_version()`, which is a stored value. A read
    cannot be rate-limited, so the fault is gone by construction rather than
    by a timer — and this guards the property that makes that true.
    """
    view = (Path(__file__).resolve().parents[1] / "em_device_view.py").read_text()
    assert "emos_latest_version" in view, (
        "the device view no longer reads the stored emOS version — if it "
        "fetches instead, every dashboard refresh is a GitHub request"
    )
    for forbidden in ("fetch_emos(", "await em_releases.fetch_emos"):
        assert forbidden not in view, (
            f"em_device_view calls {forbidden} — /api/devices runs on every "
            "dashboard poll, so a fetch there is the #409 fault returning"
        )


def test_the_check_button_can_say_it_was_the_rate_limit():
    # The gate moved into _github_releases with the 2026-12-29 sync, which is
    # where it belongs: every releases poll goes through that one fetcher, so
    # a new selector cannot be added without it. fetch_emos reaches the gate
    # through it rather than asking twice.
    code = _code_only(_function(_api_tree(), "_github_releases"))
    assert "_gh_gate.blocked_for" in code, (
        "POST /api/releases/check cannot tell a throttle from a missing "
        "release. The dashboard shows its message verbatim in an alert, so "
        "this string is the whole of what the reader gets."
    )


# ── what the person who pressed the button is told (#455) ───────────────────
#
# The gate above has held every poll off since the first 403, and for a long
# time nothing above it could ask: `_post_check_release` answered "Could not
# fetch release from GitHub", which names the wrong thing. GitHub answered.
# It answered 403, and it said when to come back. Reported from a live
# install as a bare "Release check failed" dialog with no cause anywhere a
# user can see — the log had `GitHub API returned 403 for firmware releases`
# and the log is in the add-on, not in front of the person.

import asyncio  # noqa: E402
import json  # noqa: E402

pytest.importorskip("aiohttp")
from aiohttp.test_utils import make_mocked_request  # noqa: E402

import em_releases  # noqa: E402
import em_routes_updates as uroutes  # noqa: E402


def _check(monkeypatch, *, release, hold):
    async def _fw(force=False):
        return release

    async def _emos():
        return None

    monkeypatch.setattr(uroutes.em_releases, "fetch_firmware", _fw)
    monkeypatch.setattr(uroutes.em_releases, "fetch_emos", _emos)
    monkeypatch.setattr(uroutes.em_releases, "throttle_hold",
                        lambda: hold)
    req = make_mocked_request("POST", "/api/releases/check")
    resp = asyncio.run(uroutes._post_check_release.__wrapped__(req))
    return resp.status, json.loads(resp.text)


def test_a_throttled_check_says_so_and_says_when(monkeypatch):
    status, body = _check(monkeypatch, release=None,
                          hold=(900.0, "GitHub refused with 403"))
    assert status == 429 and body["code"] == "rate_limited", body
    assert "rate-limiting" in body["error"]
    assert "15 minutes" in body["error"], body["error"]
    assert em_releases.GITHUB_TOKEN_ENV in body["error"], (
        "the way out of the limit is a token; saying so is the useful half")


def test_a_real_failure_is_still_a_real_failure(monkeypatch):
    """
    The gate open and no release is GitHub unreachable or answering
    nonsense, which wants the other sentence. Collapsing the two would make
    every outage read as rate limiting and send nobody anywhere useful.
    """
    status, body = _check(monkeypatch, release=None, hold=(0.0, ""))
    assert status == 502 and body["code"] == "no_release", body


def test_a_successful_check_is_untouched(monkeypatch):
    status, body = _check(monkeypatch, release={"version": "v9.9.9"},
                          hold=(0.0, ""))
    assert status == 200 and body["version"] == "v9.9.9", body


@pytest.mark.parametrize("held, want", [
    (0.4, "about a minute"),     # rounds UP: "in 0 minutes" is not an answer
    (59.0, "about a minute"),
    (61.0, "about 2 minutes"),
    (3600.0, "about 60 minutes"),
])
def test_the_wait_is_rounded_up_and_never_reads_as_zero(held, want):
    assert want in uroutes._rate_limited_text(held, "GitHub refused with 403")


def test_the_gate_is_readable_from_outside():
    """
    `throttle_hold` is the accessor the route needs; without it the reason
    lives in a private attribute and the answer above cannot be written.
    """
    held, why = em_releases.throttle_hold()
    assert isinstance(held, float) and isinstance(why, str)


# ── the loop that kept the limit alive (#455) ──────────────────────────────
#
# `last_update_check` is written only on a SUCCESS, and cached_firmware read
# it to decide whether to refresh. So once GitHub started refusing, the
# stamp stopped advancing, the cache was permanently "overdue", and every
# /api/system/status — which an open dashboard polls — spent a GitHub
# request the moment the throttle gate opened. Being rate-limited is what
# produced the requests that kept it rate-limited.
#
# Measured from the add-on log: 23:36:34, 23:38:34, 23:40:34, 23:41:34,
# 23:43:34, 23:45:34, 23:47:33, 23:48:34 — the hold-off, end to end.

HOUR = 3600.0


def test_a_failing_poll_still_costs_a_full_interval_before_the_next():
    """THE regression. A run of failures must not become a request per poll."""
    # Attempted a minute ago, never succeeded: not due, however stale.
    assert not em_releases._due(None, HOUR, attempt=1_000_000.0,
                                now_epoch=2_000_000.0, now_mono=1_000_060.0)
    # An hour after that attempt it may try again — once.
    assert em_releases._due(None, HOUR, attempt=1_000_000.0,
                            now_epoch=2_000_000.0, now_mono=1_003_601.0)


def test_a_fresh_process_may_try_once():
    """No attempt recorded is not 'attempted at time zero'."""
    assert em_releases._due(None, HOUR, attempt=None,
                            now_epoch=2_000_000.0, now_mono=50.0)


def test_a_recent_success_is_still_what_stops_a_poll():
    # 1000s ago: inside the hour, so no.
    assert not em_releases._due("1999000", HOUR, attempt=None,
                                now_epoch=2_000_000.0, now_mono=50.0)
    # 10000s ago: past it, so yes.
    assert em_releases._due("1990000", HOUR, attempt=None,
                            now_epoch=2_000_000.0, now_mono=50.0)


def test_an_unreadable_stamp_is_not_a_licence_to_poll_every_time():
    """
    It reads as due — right, once — and the attempt stamp is then what
    stops the second. Without that pairing a corrupt row is the same
    unbounded loop in a different costume.
    """
    assert em_releases._due("not-a-number", HOUR, attempt=None,
                            now_epoch=2_000_000.0, now_mono=50.0)
    assert not em_releases._due("not-a-number", HOUR, attempt=50.0,
                                now_epoch=2_000_000.0, now_mono=60.0)


def test_the_attempt_is_stamped_before_the_request_not_after():
    """
    An attempt that raises is still an attempt. Stamping after the call
    would leave a request that times out costing nothing, which is the
    expensive failure rather than the cheap one.
    """
    import _sources
    src = _sources.def_source("fetch_firmware")
    stamp = src.index("_last_attempt_mono = time.monotonic()")
    poll = src.index("Polling GitHub releases")
    assert stamp < poll, "the attempt is recorded after the request goes out"
