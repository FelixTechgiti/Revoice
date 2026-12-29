"""
When to stop asking GitHub, and for how long.

The release polls go out unauthenticated — three selectors (firmware, emOS,
endpoint binaries) over one shared fetcher, plus a "Check now" button that
fires two of them per click. GitHub answers a burst of those with 403, and on
2026-12-29 ten requests in fifteen seconds were refused while the same request
seventy seconds later succeeded. That is the SECONDARY rate limit, which is
about burst rate rather than the hourly budget, and the controller had no idea
it existed: it retried immediately and the dashboard reported the refusal as
"Could not fetch release from GitHub", which reads as "there is no release".

Two separate mechanisms live here, because they answer different questions.

`Gate` is global and short: once GitHub has said wait, every poll stops making
requests until the time it named. It is what stops a burst becoming a stream.

`retry_at` is per-caller and long: a poller that caches its answer must space
its ATTEMPTS, not only its successes. `_get_cached_emos_release` gated on the
last success, so while the fetch kept failing there was no gate at all and
`/api/devices` spent a request on every dashboard refresh — measured as three
emOS polls exactly sixty seconds apart, a tab left open feeding the very limit
it was waiting out. A throttle that engages only when things work is the wrong
way round.

The header handling follows the specs rather than one observed response.
`Retry-After` is RFC 9110 section 10.2.3: delay-seconds OR an HTTP-date, and
both forms occur. GitHub's own documented markers are `x-ratelimit-remaining:
0` with `x-ratelimit-reset` as a Unix time for the primary limit, and
`retry-after` for the secondary one; a 403 or 429 carrying NEITHER is still a
secondary limit, where GitHub's guidance is to wait at least a minute. So the
absence of a header is a value, not a reason to retry at once.
"""

from __future__ import annotations

import email.utils
from datetime import timezone
from typing import Mapping, Optional

# What to wait when GitHub refuses without saying how long. GitHub's own
# guidance for an unheadered secondary limit is "at least one minute".
DEFAULT_RETRY_S = 60.0

# A ceiling on what a header may ask for. An hourly limit's reset can be most
# of an hour away, and honouring that literally would leave the Updates panel
# dark for the whole of it with no way for a person to try again. Waiting the
# cap and being refused once more costs one request and keeps the button
# meaningful.
MAX_RETRY_S = 900.0

# How long a poller waits after a FAILED attempt before trying again, when its
# own interval is longer. Short enough that a blip does not hide a release for
# an hour, long enough that an open dashboard is not a load generator.
FAIL_RETRY_S = 300.0

# The statuses GitHub uses for both of its rate limits.
THROTTLE_STATUSES = (403, 429)


def _get(headers: Optional[Mapping[str, str]], name: str) -> Optional[str]:
    """Case-insensitive lookup that also works on a plain dict."""
    if not headers:
        return None
    try:
        value = headers.get(name)
    except AttributeError:
        return None
    if value is not None:
        return value
    lowered = name.lower()
    for key in headers:
        if isinstance(key, str) and key.lower() == lowered:
            return headers[key]
    return None


def _as_float(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    try:
        return float(str(raw).strip())
    except (TypeError, ValueError):
        return None


def retry_after_seconds(
    headers: Optional[Mapping[str, str]], now_epoch: float
) -> Optional[float]:
    """
    How long the response asks us to wait, or None when it does not say.

    `Retry-After` wins over the rate-limit headers: it is the direct
    instruction, and on a secondary limit it is the only one present. Never
    negative — a reset time already in the past means the window has turned
    over and the answer is zero, not a wait that would be subtracted from the
    next one.
    """
    raw = _get(headers, "Retry-After")
    if raw is not None:
        seconds = _as_float(raw)
        if seconds is None:
            # RFC 9110 also permits an HTTP-date. parsedate_to_datetime
            # RAISES on anything it cannot read rather than returning None,
            # so a header of junk would otherwise take the poll loop with it.
            try:
                parsed = email.utils.parsedate_to_datetime(str(raw).strip())
            except (TypeError, ValueError):
                parsed = None
            if parsed is not None:
                if parsed.tzinfo is None:
                    # An HTTP-date is GMT by definition; a parse that lost
                    # the zone must not be read as this machine's local time.
                    parsed = parsed.replace(tzinfo=timezone.utc)
                seconds = parsed.timestamp() - now_epoch
        if seconds is not None:
            return max(0.0, seconds)

    remaining = _as_float(_get(headers, "X-RateLimit-Remaining"))
    reset = _as_float(_get(headers, "X-RateLimit-Reset"))
    if remaining is not None and remaining <= 0 and reset is not None:
        return max(0.0, reset - now_epoch)

    return None


def is_throttle(status: int, headers: Optional[Mapping[str, str]] = None) -> bool:
    """
    Whether this answer is GitHub saying slow down rather than saying no.

    A 403 or 429 is one or the other of its rate limits whatever it carries:
    the primary one names the reset, the secondary one may name nothing at
    all, and treating the headerless case as an ordinary failure is what let
    the retry go straight back out.
    """
    return status in THROTTLE_STATUSES


def throttle_delay(
    status: int, headers: Optional[Mapping[str, str]], now_epoch: float
) -> float:
    """Seconds to hold off after a refusal, from the headers or the default."""
    asked = retry_after_seconds(headers, now_epoch)
    if asked is None:
        asked = DEFAULT_RETRY_S
    return max(0.0, min(asked, MAX_RETRY_S))


def retry_at(now: float, succeeded: bool, interval: float,
             fail_retry: float = FAIL_RETRY_S) -> float:
    """
    When a caching poller may attempt again, as a deadline on `now`'s clock.

    A success waits the full interval. A failure waits `fail_retry`, or the
    interval when that is shorter — a caller polling every 30 seconds must not
    be slowed to five minutes by having failed once.
    """
    if succeeded:
        return now + interval
    return now + min(fail_retry, interval)


class Gate:
    """
    One hold-off shared by every GitHub poll in the process.

    Shared rather than per-caller because the limit is per ADDRESS: once
    GitHub has refused the firmware poll, the emOS poll a second later is the
    same client asking the same server, and letting it through spends a
    request that was never going to be answered — and, on a secondary limit,
    extends it.
    """

    def __init__(self) -> None:
        self._until = 0.0
        self._reason = ""

    def blocked_for(self, now: float) -> float:
        """Seconds still to wait; 0.0 when a request may go out."""
        return max(0.0, self._until - now)

    @property
    def reason(self) -> str:
        """Why the gate closed, for a message to a person. Empty when open."""
        return self._reason

    def record_refusal(self, now: float, status: int,
                       headers: Optional[Mapping[str, str]] = None,
                       now_epoch: Optional[float] = None) -> float:
        """
        Note a refusal and return the hold-off, 0.0 when it was not a throttle.

        `now` is a monotonic reading and `now_epoch` a wall-clock one, because
        `X-RateLimit-Reset` is a Unix time and the deadline has to live on a
        clock that cannot be stepped. Keeping them apart is the point; passing
        one for both is how a clock correction turns into a wait of hours.
        """
        if not is_throttle(status, headers):
            return 0.0
        delay = throttle_delay(status, headers, now_epoch if now_epoch is not None else now)
        # Never shorten a hold-off that is already running: two pollers hit
        # the wall within a second of each other, and the second one's answer
        # may carry no header at all.
        self._until = max(self._until, now + delay)
        self._reason = f"GitHub refused with {status}"
        return self.blocked_for(now)

    def record_success(self, now: float) -> None:
        self._until = 0.0
        self._reason = ""
