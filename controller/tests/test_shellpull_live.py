"""
The pull path, driven as the controller ships it.

tests/test_shellpull.py beside this one exec's `pull_range` out of the source
so it can pin the COMMAND TEXT against a device's shell quirks; it therefore
never runs the module. What is left untested that way is everything around
the parse — the chunk loop in `pull_file`, the shell lock it holds for the
whole transfer, and which of the six refusals a malformed answer earns.

Those refusals are the point. This is the only path here that reads rather
than writes, its caller is the network reflash, and a chunk reported as
CORRUPT when the device merely failed to digest it is what sent two reflash
attempts looking at the transfer (#320). So each wrong answer has to be
named as the thing it is, and nothing may be called corrupt that was not
measured.
"""
import asyncio
import base64
import hashlib

import em_shell


class FakeWS:
    """Answers one pull command, in pieces, the way a shell plane does."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.sent = []

    async def send(self, text):
        self.sent.append(text)

    async def recv(self):
        if not self.replies:
            await asyncio.sleep(3600)   # a shell that went quiet
        return self.replies.pop(0)


def _framed(payload: bytes, *, md5=None, body=None):
    b64 = base64.b64encode(payload).decode() if body is None else body
    digest = hashlib.md5(payload).hexdigest() if md5 is None else md5
    return (f"__EMPULL_B64__\n{b64}\n__EMPULL_EOB__\n"
            f"MD5:{digest}\n__PULLEND__\n")


def _run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_a_good_range_comes_back_whole():
    data = bytes(range(256)) * 4
    ws = FakeWS([_framed(data)])
    raw, why = _run(em_shell.pull_range(ws, "/dev/block/mmcblk0p10", 0, len(data)))
    assert why == ""
    assert raw == data
    # The command names every tool it runs: which binary answers a bare name
    # is a property of the device (#320).
    assert "busybox base64" in ws.sent[0] and "busybox md5sum" in ws.sent[0]


def test_an_unframed_answer_is_incomplete_not_corrupt():
    ws = FakeWS(["some output\n__PULLEND__\n"])
    raw, why = _run(em_shell.pull_range(ws, "/p", 0, 16))
    assert raw is None
    assert "unframed" in why


def test_a_body_that_is_not_base64_says_so():
    ws = FakeWS([_framed(b"x" * 16, body="not base64 at all!!")])
    raw, why = _run(em_shell.pull_range(ws, "/p", 0, 16))
    assert raw is None
    assert "base64" in why


def test_a_short_range_reports_the_two_lengths():
    data = b"y" * 8
    ws = FakeWS([_framed(data)])
    raw, why = _run(em_shell.pull_range(ws, "/p", 0, 16))
    assert raw is None
    assert "expected 16 bytes, got 8" in why


def test_no_digest_is_unverifiable_rather_than_wrong():
    data = b"z" * 16
    ws = FakeWS([_framed(data, md5="")])
    raw, why = _run(em_shell.pull_range(ws, "/p", 0, 16))
    assert raw is None
    assert "unverifiable" in why
    assert "corrupt" not in why


def test_the_digest_of_no_bytes_is_named_as_a_step_that_did_not_run():
    # The md5 of the empty string against a chunk that did arrive: the
    # device's digest step read nothing, which says nothing about the bytes.
    # Calling this corruption is what cost two reflash attempts.
    data = b"w" * 16
    ws = FakeWS([_framed(data, md5=hashlib.md5(b"").hexdigest())])
    raw, why = _run(em_shell.pull_range(ws, "/p", 0, 16))
    assert raw is None
    assert "unverified rather than wrong" in why


def test_a_mismatched_digest_is_the_one_thing_called_corrupt():
    data = b"v" * 16
    ws = FakeWS([_framed(data, md5="f" * 32)])
    raw, why = _run(em_shell.pull_range(ws, "/p", 0, 16))
    assert raw is None
    assert "corrupt" in why


def test_pull_file_walks_the_chunks_and_releases_the_lock(monkeypatch):
    # Three chunks at a chunk size this test sets, so the loop is exercised
    # without moving a megabyte.
    monkeypatch.setattr(em_shell, "PULL_CHUNK", 8)
    data = bytes(range(24))
    ws = FakeWS([])
    released = []

    async def get_ws(live):
        return ws

    async def release_ws(device_id, live):
        released.append(device_id)

    seen = []

    async def pull_range(w, path, offset, length, *a, **k):
        seen.append((offset, length))
        return data[offset:offset + length], ""

    monkeypatch.setattr(em_shell, "get_ws", get_ws)
    monkeypatch.setattr(em_shell, "release_ws", release_ws)
    monkeypatch.setattr(em_shell, "pull_range", pull_range)

    class Live:
        device_id = "D"

    raw, why = _run(em_shell.pull_file(Live(), "/p", len(data)))
    assert why == ""
    assert raw == data
    assert seen == [(0, 8), (8, 8), (16, 8)]
    assert released == ["D"], "the shell lock was not handed back"


def test_pull_file_names_the_offset_a_chunk_failed_at(monkeypatch):
    # Minutes into a boot image, "it failed" is not actionable and the offset
    # is the whole of what separates a bad block from a bad command.
    monkeypatch.setattr(em_shell, "PULL_CHUNK", 8)
    released = []

    async def get_ws(live):
        return FakeWS([])

    async def release_ws(device_id, live):
        released.append(device_id)

    async def pull_range(w, path, offset, length, *a, **k):
        if offset == 0:
            return b"a" * 8, ""
        return None, "the chunk arrived corrupt — md5 did not match"

    monkeypatch.setattr(em_shell, "get_ws", get_ws)
    monkeypatch.setattr(em_shell, "release_ws", release_ws)
    monkeypatch.setattr(em_shell, "pull_range", pull_range)

    class Live:
        device_id = "D"

    raw, why = _run(em_shell.pull_file(Live(), "/p", 24))
    assert raw is None
    assert why.startswith("at offset 8:")
    assert released == ["D"]


def test_a_shell_that_will_not_open_is_not_a_bad_partition(monkeypatch):
    async def get_ws(live):
        raise RuntimeError("no shell plane")

    monkeypatch.setattr(em_shell, "get_ws", get_ws)

    class Live:
        device_id = "D"

    raw, why = _run(em_shell.pull_file(Live(), "/p", 16))
    assert raw is None
    assert "could not open a shell session" in why
