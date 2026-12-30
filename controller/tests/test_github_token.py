"""
Every GitHub request this process makes carries the same headers, and a
configured token reaches all of them.

Anonymous GitHub allows 60 requests an hour PER ADDRESS. This controller
spends them on four separate questions — firmware releases, emOS releases,
the endpoint binaries and its own `controller-v*` tags — and a single visit
to the Updates tab asks several at once. A household behind one address runs
out, and then every answer is "could not fetch": the dashboard shows a failed
release check, and the emOS panel shows a version it cannot read beside an
installed one, which reads as nothing to install. Measured on a running fleet
on 2026-12-30, with every poll held off for 900s at a time.

The guard is about the SHAPE rather than about today's four call sites: a
headers dict typed out beside a request is how a credential gets added to
three places and missed in the fourth, and the fourth is the one that fails
at the end of the hour.
"""

import re

import _sources
import em_releases


def test_a_token_is_sent_and_an_empty_one_is_not(monkeypatch):
    monkeypatch.delenv(em_releases.GITHUB_TOKEN_ENV, raising=False)
    assert "Authorization" not in em_releases.github_headers()

    # Empty and whitespace are "no token", not a header reading `Bearer `.
    for blank in ("", "   "):
        monkeypatch.setenv(em_releases.GITHUB_TOKEN_ENV, blank)
        assert "Authorization" not in em_releases.github_headers()

    monkeypatch.setenv(em_releases.GITHUB_TOKEN_ENV, "  ghp_example  ")
    headers = em_releases.github_headers()
    assert headers["Authorization"] == "Bearer ghp_example", \
        "the token is sent as a bearer credential, trimmed"


def test_the_accept_header_is_still_each_callers_own(monkeypatch):
    """The releases list asks for v3 and the tag list for the current media
    type. The token is added to whatever the caller asked for, never instead
    of it."""
    monkeypatch.delenv(em_releases.GITHUB_TOKEN_ENV, raising=False)
    assert em_releases.github_headers()["Accept"] == "application/vnd.github+json"
    assert em_releases.github_headers("application/vnd.github.v3+json")["Accept"] \
        == "application/vnd.github.v3+json"


def test_no_github_request_builds_its_own_headers():
    """
    A literal `Accept: application/vnd.github…` beside a request is a call
    site the token will never reach. Outside `github_headers` itself, the
    media type may appear only as an argument TO it.
    """
    body = _sources.def_source("github_headers")
    offenders = []
    for module in _sources.MODULES:
        src = _sources.code_only(_sources.source(module))
        if module.name == "em_releases.py":
            src = src.replace(_sources.code_only(body), "")
        for n, line in enumerate(src.split("\n"), 1):
            if "application/vnd.github" in line and "github_headers(" not in line:
                offenders.append(f"{module.name}:{n}")
    assert not offenders, (
        f"{offenders} name a GitHub media type outside "
        "em_releases.github_headers — a call site the token cannot reach")


def test_the_addon_offers_the_token_and_hides_it():
    """
    It is a credential: the add-on form must mask it, and the support bundle
    must not carry it. `_CONFIG_DENY` redacts by key substring, which is why
    the option is called github_token rather than, say, `gh_pat`.
    """
    config = (_sources.CONTROLLER / "config.yaml").read_text()
    assert re.search(r"^\s+github_token:\s*\"password\?\"", config, re.M), \
        "the token must be a password field, or the form shows it in clear"

    import em_support
    assert any(d in "github_token" for d in em_support._CONFIG_DENY), \
        "the option's name must match a _CONFIG_DENY entry"
