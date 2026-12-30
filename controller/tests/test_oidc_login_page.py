"""
The login page wires single sign-on the way the routes expect.

Source-level guards on static/index.html (it has no build step and no DOM
under pytest); the behaviour that can be run is in oidc_login.test.mjs.
What these pin is the ORDER and the ROUTES, because getting either wrong
still renders a plausible page:

  * the one-shot code is cleared from the address bar BEFORE it is
    exchanged, so it is not in history and a reload does not replay it;
  * the exchange is a POST, so the session token is never in a URL;
  * the button's label comes from the server and is set as text, never HTML;
  * the sign-in button is a relative link, so it works under Home Assistant
    ingress where the dashboard is not at the site root.
"""

import re
from pathlib import Path

CONTROLLER = Path(__file__).resolve().parents[1]
PAGE = (CONTROLLER / "static" / "index.html").read_text()


def _fn(name: str) -> str:
    """Source of one function in the page, up to the next top-level one."""
    start = PAGE.index(f"function {name}(")
    nxt = PAGE.find("\n    async function ", start + 1)
    nxt2 = PAGE.find("\n    function ", start + 1)
    ends = [e for e in (nxt, nxt2) if e != -1]
    return PAGE[start:min(ends)] if ends else PAGE[start:]


def test_button_is_a_relative_link_to_the_login_route():
    assert 'href="api/auth/oidc/login"' in PAGE
    assert "'/api/auth/oidc" not in PAGE and '"/api/auth/oidc' not in PAGE, \
        "absolute paths bypass the ingress base"


def test_page_asks_the_server_whether_sso_is_on():
    assert "api/auth/oidc/config" in _fn("applySso")


def test_applied_after_the_login_form_is_shown_so_it_cannot_remove_the_way_in():
    init = _fn("init")
    assert init.index("show('form-login')") < init.index("await applySso()")


def test_code_is_cleared_from_the_url_before_it_is_exchanged():
    body = _fn("finishOidcSignIn")
    assert body.index("history.replaceState") < body.index("api/auth/oidc/exchange")


def test_exchange_is_a_post_and_enters_the_dashboard_as_oidc():
    body = _fn("finishOidcSignIn")
    assert "post('api/auth/oidc/exchange'" in body
    assert "'oidc'" in body, "the session must be recorded as obtained via oidc"


def test_label_is_set_as_text_not_markup():
    body = _fn("applySso")
    assert "sso-btn" in body
    assert "textContent" in body and "innerHTML" not in body


def test_password_form_hides_when_the_server_turns_it_off():
    assert "password_login" in _fn("applySso")
    assert "show('')" in _fn("applySso")


def test_an_unreachable_provider_does_not_take_the_password_form_away():
    # applySso swallows its own failure: a thrown error would skip the error
    # message and leave the page half-drawn.
    body = _fn("applySso")
    assert "try {" in body and "catch" in body


def test_every_class_the_login_page_uses_is_styled():
    """
    A class in the markup with no rule behind it is styling the browser
    drops without a word — the page still renders, in browser defaults.

    It shipped that way in 2.80.0-fx.1. The sync of 2026-12-29 replaced the
    wordmark (`.brand`, "Rev" + the ring as its "o" + "ice") with upstream's
    drawing of the hardware, and took the MARKUP without the STYLESHEET: a
    180px drawing with no rules, an unstyled `h1`, and the wordmark's second
    half left behind, so the login page read "ice" beside a giant Echo.
    Reported from a running install on 2026-12-30.

    Only this direction is pinned. A rule nothing uses is dead weight and
    not a fault a user sees, and the page's own comments name classes that
    have been removed on purpose.
    """
    page = PAGE
    style = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", page, re.S))
    markup = re.sub(r"<style[^>]*>.*?</style>", "", page, flags=re.S)

    defined = set(re.findall(r"\.([A-Za-z][\w-]*)", style))
    used: set[str] = set()
    for attr in re.findall(r'class="([^"]*)"', markup):
        used |= set(attr.split())
    for name in re.findall(r"classList\.(?:add|remove|toggle|contains)\("
                           r"['\"]([^'\"]+)['\"]", page):
        used.add(name)

    missing = sorted(used - defined)
    assert not missing, (
        f"the login page uses {missing} with no rule behind them"
    )


def test_a_sign_in_failure_is_named_in_the_readers_language():
    """
    The page has an EN/DE switch and showed the API's English either way:
    `setStatus(err.message)` rendered whatever the server sent, and
    `em_auth` raises "Invalid username or password". Seen on a German
    install on 2026-12-30, in the screenshot that reported #422.

    The API stays English — that is the rule for log lines and code strings.
    What is translated is the CODE, here, so the sentence follows the switch
    on the page the person is looking at.
    """
    assert "e.code = data.code" in PAGE, \
        "the fetch helper must carry the API's error code to the handler"
    assert "setStatus(err.message, BAD)" not in PAGE, \
        "a handler still renders the API's English straight to the reader"

    strings = (CONTROLLER / "static" / "strings.js").read_text()
    for code, key in (("invalid_credentials", "authInvalidCredentials"),
                      ("invalid_token", "authInvalidToken"),
                      ("setup_complete", "authSetupComplete"),
                      ("invalid_input", "authInvalidInput"),
                      ("no_access", "authNoAccess")):
        assert f"{code}:" in PAGE, f"{code} is not mapped on the page"
        assert strings.count(f"{key}:") == 2, (
            f"{key} must be in both language tables, found "
            f"{strings.count(f'{key}:')}")


def test_every_auth_code_the_api_raises_has_a_sentence():
    """
    The mapping is pinned to `em_auth`'s own codes rather than to a list
    written here: a sixth code added there must either get a sentence or be
    a deliberate fallback, and this is what makes that a decision instead of
    an oversight.
    """
    import re

    auth = (CONTROLLER / "em_auth.py").read_text()
    codes = set(re.findall(r'AuthError\(\s*"([a-z_]+)"', auth))
    assert codes, "no AuthError codes found — has em_auth moved?"
    missing = sorted(c for c in codes if f"{c}:" not in PAGE)
    assert not missing, (
        f"em_auth raises {missing} and the login page has no sentence for "
        "them, so they render as the fallback")
