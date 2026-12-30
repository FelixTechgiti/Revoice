"""
WCAG 2.2 AA contrast for the dashboard's colour tokens.

Where a standard exists we conform to it and prove it (CLAUDE.md), and for
colour that standard is WCAG 2.2 level AA:

  1.4.3  text:      4.5:1 (3:1 only for large text, which nothing here is)
  1.4.11 non-text:  3:1 for control edges, states and focus indicators

Ratios are computed with WCAG's own relative-luminance formula, from the
token values in dashboard.html, in BOTH themes. Every panel and button is a
gradient, so text is checked against both ends of the one it sits on, and
the translucent tints (the step list, a selected card) are composited over
the surface beneath before measuring. Those two are what a pairwise check of
flat tokens misses: axe-core found both on the wizard mockup, 2026-09-25.

What is not checked: literal colours in the exempt components (the Echo
drawing, the terminal, LED swatches). Those are the device's colours, see
test_design_tokens.EXEMPT.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

HTML = Path(__file__).resolve().parent.parent / "static" / "dashboard.html"

TEXT, NON_TEXT = 4.5, 3.0


def _theme(selector: str) -> dict[str, str]:
    """
    One theme's tokens, with `var(--other)` aliases resolved.

    The aliases are not decoration: this fork renamed its palette and kept the
    old names pointing at the new values, so a token this file measures — the
    `--card` every surface check reads — is a reference rather than a literal
    on half the tree. Reading only literals skipped them, and the test failed
    with a KeyError rather than a contrast figure, which reads as the guard
    being broken rather than as the colour being wrong.
    """
    html = HTML.read_text()
    start = html.index(selector)
    body = html[start:html.index("}", start)]
    raw = dict(re.findall(r"(--[\w-]+):\s*([^;]+);", body))
    out = {}
    for name, value in raw.items():
        seen = set()
        while (m := re.fullmatch(r"var\((--[\w-]+)\)", value.strip())):
            if m.group(1) in seen:
                break           # a cycle: leave it, the lookup below reports it
            seen.add(m.group(1))
            value = raw.get(m.group(1), value)
        value = value.strip()
        if re.fullmatch(r"#[0-9a-fA-F]{6}|rgba\([^)]*\)", value):
            out[name] = value
    return out


LIGHT = _theme(':root, :root[data-theme="light"] {')
DARK = {**LIGHT, **_theme(':root[data-theme="dark"] {')}
THEMES = {"light": LIGHT, "dark": DARK}


def _rgb(value: str, under: tuple[float, ...] | None = None) -> tuple[float, ...]:
    """0-255 RGB; an rgba() is composited over `under`, as the browser paints it."""
    if value.startswith("#"):
        return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b, a = (float(x) for x in re.findall(r"[\d.]+", value))
    assert under is not None, f"{value} is translucent; say what it sits on"
    return tuple(c * a + u * (1 - a) for c, u in zip((r, g, b), under))


def _luminance(rgb) -> float:
    def lin(c):
        c /= 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a, b) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _surfaces(t: dict[str, str]) -> dict[str, tuple]:
    """Every background text can sit on, including the tints over panels."""
    flat = {k: _rgb(t[f"--{k}"]) for k in ("raised", "card", "surface", "bg")}
    tinted = {f"hairline over {k}": _rgb(t["--hairline"], flat[k]) for k in ("raised", "card")}
    return {**flat, **tinted}


# Tokens used as text, on any surface.
TEXT_TOKENS = ["text", "text2", "muted", "accent", "ok", "warn", "error"]

# Text on a filled control: (label, [every stop of the fill it can sit on]).
LABELS = [
    ("accent-tint", ["accent-hi", "accent"]),               # .em-pill--accent, .em-iconbtn--accent (hover too)
    ("on-error", ["error", "error-deep"]),                  # .em-pill--danger
    ("pill-text", ["surface", "border-soft"]),              # .em-pill
]

# Non-text: control edges (--field-line on inputs, --line on .em-pill), the
# selected state (--accent) and the focus outline (--accent-hi), on panels.
#
# --faint is NOT here, and that is the one place this file diverges from
# upstream's. Upstream draws a pill's border in it; this fork draws pills in
# --line and says of --faint, in dashboard.html's own header, that it is "NOT
# a text colour — it is for strokes, dots and the em-dash placeholder". A dot
# that stands for "nothing recorded" is not a control edge, a state or a
# focus indicator, so 1.4.11 does not reach it. Measuring it here would be
# measuring upstream's meaning of the name against this tree's colour.
NON_TEXT_TOKENS = [
    "field-line",
    # --line is .em-pill's resting border and measures 1.13:1 (dark) against
    # the panel it sits on. A real 1.4.11 failure, left as one on purpose:
    # fixing it changes every button edge on the dashboard, which is a design
    # call rather than part of a sync. #354. strict, so the day --line clears
    # 3:1 this fails and the marker has to come out with it.
    pytest.param("line", marks=pytest.mark.xfail(
        strict=True, reason="#354: the pill border is the hairline divider")),
    "accent",
    "accent-hi",
]


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("token", TEXT_TOKENS)
def test_text_tokens_meet_4_5_on_every_surface(theme, token):
    t = THEMES[theme]
    fg = _rgb(t[f"--{token}"])
    bad = {name: round(ratio(fg, bg), 2) for name, bg in _surfaces(t).items() if ratio(fg, bg) < TEXT}
    assert not bad, f"--{token} ({theme}) under {TEXT}:1 on {bad}"


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("label,fills", LABELS)
def test_button_labels_meet_4_5_at_both_ends_of_their_gradient(theme, label, fills):
    t = THEMES[theme]
    fg = _rgb(t[f"--{label}"])
    bad = {f: round(ratio(fg, _rgb(t[f"--{f}"])), 2) for f in fills if ratio(fg, _rgb(t[f"--{f}"])) < TEXT}
    assert not bad, f"--{label} ({theme}) under {TEXT}:1 on {bad}"


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("token", NON_TEXT_TOKENS)
def test_control_edges_and_focus_meet_3_on_panels(theme, token):
    t = THEMES[theme]
    fg = _rgb(t[f"--{token}"])
    panels = {k: v for k, v in _surfaces(t).items() if k != "bg"}
    bad = {name: round(ratio(fg, bg), 2) for name, bg in panels.items() if ratio(fg, bg) < NON_TEXT}
    assert not bad, f"--{token} ({theme}) under {NON_TEXT}:1 on {bad}"


def test_the_ratio_matches_wcags_own_examples():
    # Black on white is the 21:1 ceiling; #767676 on white is the classic
    # smallest grey that passes 4.5:1 (4.54).
    assert round(ratio((0, 0, 0), (255, 255, 255)), 2) == 21.0
    assert round(ratio(_rgb("#767676"), (255, 255, 255)), 2) == 4.54
    assert ratio(_rgb("#777777"), (255, 255, 255)) < 4.5


# ── Surfaces that are dark in both themes ─────────────────────────────────────
# The LCD readouts, insets, console and update banner. Text inside them reads
# the dark theme's token values whatever the page theme is (the `.em-lcd, ...`
# rule in dashboard.html); in the light theme the page's own --warn and
# --muted measured 1.9-2.2:1 there.

JSX = HTML.parent / "dashboard.jsx"
_DARK_RULE = ".em-lcd, .em-inset, .em-console, .em-ctrl-update, .em-on-dark {"


def _dark_rule() -> dict[str, str]:
    html = HTML.read_text()
    start = html.index(_DARK_RULE)
    return dict(re.findall(r"(--[\w-]+):\s*(#[0-9a-fA-F]{6})", html[start:html.index("}", start)]))


def _dark_surfaces(t: dict[str, str]) -> dict[str, tuple]:
    # --field-bg is .em-inset's own face and was NOT in this list, which is
    # the whole hole: the rule below hands every inset the dark theme's text
    # tokens, and nothing checked them against the surface the inset
    # actually paints. It used --surface, which follows the theme, so in the
    # light theme those tokens sat on near-white — every text input on the
    # dashboard at 1.13:1 (#452), with this file green throughout.
    out = {k: _rgb(t[f"--{k}"])
           for k in ("lcd-face", "lcd-bg", "lcd-deep", "field-bg")}
    for i, stop in enumerate(re.findall(r"#[0-9a-fA-F]{6}", t["--notice-bg"] if "--notice-bg" in t else "")):
        out[f"notice-bg stop {i}"] = _rgb(stop)
    return out


def test_the_inset_face_is_the_same_in_both_themes():
    """
    An inset is a dark FIELD in both themes — the rule below says so, and
    `.em-input` sets `color-scheme: dark` with no theme condition. A face
    that followed the theme would make exactly one of the two right, and
    the dark-surface tokens above are tuned for the dark one.
    """
    light, dark = THEMES["light"]["--field-bg"], THEMES["dark"]["--field-bg"]
    assert light.lower() == dark.lower(), (
        f"--field-bg differs by theme ({light} / {dark}); an inset that is "
        "light in one of them is the 1.13:1 fault again")
    assert "var(--field-bg)" in HTML.read_text(), (
        ".em-inset must paint --field-bg, not a token that follows the theme")


def test_a_plain_pill_keeps_the_page_themes_ink_inside_a_dark_surface():
    """
    The row above this rule redefines --text for a panel that is dark in
    both themes. A plain .em-pill nested in one keeps its OWN light gradient
    (--surface is not redefined there), so inheriting that --text put
    near-white on cream: the alarm sound row's Play button was invisible in
    the light theme, shipped in 2.84.0-fx.1 and found by looking at the page.

    The LABELS table above had tested --text against the pill's gradient and
    passed throughout, because it modelled the theme block and not the
    override. So the guard is in two halves: the pill reads a token of its
    own, and the override must not reach it.
    """
    html = HTML.read_text()
    assert "color: var(--pill-text)" in html, (
        "the plain pill must not take --text, which a dark surface redefines")
    assert "--pill-text" not in _dark_rule(), (
        "--pill-text is redefined for dark surfaces, which is the bug: a "
        "pill paints its own background from --surface and that is not "
        "redefined there")
    for theme, t in THEMES.items():
        assert t["--pill-text"].lower() == t["--text"].lower(), (
            f"--pill-text ({theme}) has drifted from --text; it exists to "
            "survive the dark-surface override, not to be a different ink")


def test_the_dark_surface_rule_is_the_dark_theme():
    rule = _dark_rule()
    assert rule, "dashboard.html must keep the dark-surface token rule"
    drift = {k: (v, DARK[k]) for k, v in rule.items() if DARK[k].lower() != v.lower()}
    assert not drift, f"dark-surface values differ from the dark theme: {drift}"


def _notice(theme):
    html = HTML.read_text()
    sel = ':root, :root[data-theme="light"] {' if theme == "light" else ':root[data-theme="dark"] {'
    start = html.index(sel)
    block = html[start:html.index("}", start)]
    return dict(re.findall(r"(--notice-bg):\s*([^;]+);", block))


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("token", TEXT_TOKENS)
def test_text_tokens_meet_4_5_on_dark_surfaces(theme, token):
    t = {**THEMES[theme], **_notice(theme)}
    fg = _rgb(_dark_rule()[f"--{token}"])
    bad = {n: round(ratio(fg, bg), 2) for n, bg in _dark_surfaces(t).items() if ratio(fg, bg) < TEXT}
    assert not bad, f"--{token} inside a dark surface ({theme}) under {TEXT}:1 on {bad}"


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("token", ["lcd-green", "lcd-amber", "lcd-dim", "accent-lit"])
def test_lcd_text_colours_meet_4_5(theme, token):
    t = THEMES[theme]
    fg = _rgb(t[f"--{token}"])
    panels = {n: bg for n, bg in _dark_surfaces(t).items() if not n.startswith("notice")}
    panels.update({f"glow over {n}": _glow(bg, fg) for n, bg in list(panels.items())})
    bad = {n: round(ratio(fg, bg), 2) for n, bg in panels.items() if ratio(fg, bg) < TEXT}
    assert not bad, f"--{token} ({theme}) under {TEXT}:1 on {bad}"


def _glow(surface, fg, share=0.12):
    """An LCD readout's text glows (a text-shadow in its own colour), which
    lightens the panel directly behind the glyphs. axe-core measured it at
    about 12% of the way to the text colour, 2026-09-25."""
    return tuple(s + (f - s) * share for s, f in zip(surface, fg))


def test_device_state_names_are_legible_on_the_lcd():
    # deviceState's `dot` is the LED's simulated colour and stays exact; `lcd`
    # is what the state's NAME is written in on an LCD readout.
    states = re.findall(r"key: '(\w+)',[^}]*?lcd: 'var\((--[\w-]+)\)'", JSX.read_text())
    assert len(states) >= 7, "every deviceState entry needs an lcd colour token"
    for theme, t in THEMES.items():
        for key, token in states:
            lcd = t[token]
            fg = _rgb(lcd)
            panels = [bg for n, bg in _dark_surfaces(t).items() if not n.startswith("notice")]
            worst = min(ratio(fg, bg) for bg in panels + [_glow(bg, fg) for bg in panels])
            assert worst >= TEXT, f"{key} lcd {lcd} ({theme}) {worst:.2f}:1"


def test_uncoloured_text_uses_the_theme_text_colour():
    # Without it, text that sets no colour of its own falls back to black,
    # which is 1.2:1 on the dark theme.
    assert re.search(r"html, body \{[^}]*color: var\(--text\)", HTML.read_text())
