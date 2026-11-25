"""Every colour of the page comes from the CSS tokens, so a theme only changes the tokens."""

from __future__ import annotations

import colorsys
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parents[1] / "src" / "mllc_ui" / "static"
TOKENS = STATIC / "css" / "tokens.css"
STYLESHEETS = sorted(p for p in (STATIC / "css").glob("*.css") if p != TOKENS)

# A colour written out: hex, a colour function, or one of the common names.
COLOUR = re.compile(
    r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(|"
    r":\s*(?:white|black|red|green|blue|gray|grey|orange|yellow|purple)\b",
)


def _without_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def test_the_tokens_define_the_status_colours_and_the_accent() -> None:
    tokens = TOKENS.read_text(encoding="utf-8")
    for name in ("--color-current", "--color-review", "--color-exploring", "--color-neutral", "--color-accent"):
        assert re.search(rf"{name}\s*:", tokens), name


def test_no_stylesheet_but_the_tokens_writes_a_colour() -> None:
    assert STYLESHEETS, "there are no stylesheets besides the tokens"
    for sheet in STYLESHEETS:
        found = COLOUR.findall(_without_comments(sheet.read_text(encoding="utf-8")))
        assert found == [], (sheet.name, found)


def test_the_page_loads_the_tokens_before_the_other_stylesheets() -> None:
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    sheets = re.findall(r'href="(static/css/[^"]+\.css)"', html)
    assert sheets[0] == "static/css/tokens.css"
    assert {f"static/css/{p.name}" for p in STYLESHEETS} <= set(sheets)


# -- light and dark: the same tokens with other values --------------------------------

LIGHT_BLOCK = re.compile(r"(?m)^:root\s*\{(?P<body>[^}]*)\}")
DARK_BLOCK = re.compile(r'(?m)^:root\[data-theme="dark"\]\s*\{(?P<body>[^}]*)\}')
DECLARATION = re.compile(r"(?P<name>--[\w-]+|color-scheme)\s*:\s*(?P<value>[^;]+);")
# Text of these sizes needs a contrast of at least 4.5:1 to be read well (WCAG AA).
READABLE = 4.5


def _theme(block: re.Pattern[str]) -> dict[str, str]:
    match = block.search(_without_comments(TOKENS.read_text(encoding="utf-8")))
    assert match, block.pattern
    return {m["name"]: m["value"].strip() for m in DECLARATION.finditer(match["body"])}


def _themes() -> dict[str, dict[str, str]]:
    light = _theme(LIGHT_BLOCK)
    return {"light": light, "dark": {**light, **_theme(DARK_BLOCK)}}


def _rgba(value: str) -> tuple[float, float, float, float]:
    if value.startswith("#"):
        digits = value[1:]
        if len(digits) == 3:
            digits = "".join(c * 2 for c in digits)
        return (*(int(digits[i : i + 2], 16) for i in (0, 2, 4)), 1.0)  # type: ignore[return-value]
    match = re.fullmatch(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)", value)
    assert match, value
    r, g, b, a = match.groups()
    return float(r), float(g), float(b), float(a) if a is not None else 1.0


def _over(colour: str, background: tuple[float, float, float]) -> tuple[float, float, float]:
    """`colour` painted over the opaque `background`."""
    r, g, b, a = _rgba(colour)
    br, bg, bb = background
    return r * a + br * (1 - a), g * a + bg * (1 - a), b * a + bb * (1 - a)


def _luminance(rgb: tuple[float, float, float]) -> float:
    def channel(c: float) -> float:
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (channel(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(fg: tuple[float, float, float], bg: tuple[float, float, float]) -> float:
    lighter, darker = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def _hue(colour: str) -> float:
    r, g, b, _ = _rgba(colour)
    return colorsys.rgb_to_hls(r / 255, g / 255, b / 255)[0] * 360


def test_the_dark_theme_gives_other_values_to_the_same_tokens() -> None:
    light, dark = _theme(LIGHT_BLOCK), _theme(DARK_BLOCK)
    assert light["color-scheme"] == "light"
    assert dark["color-scheme"] == "dark"
    # Images and html reports keep their own canvas in both themes.
    assert set(dark) == set(light) - {"--color-canvas"}


def test_only_the_tokens_know_about_the_themes() -> None:
    for sheet in STYLESHEETS:
        css = _without_comments(sheet.read_text(encoding="utf-8"))
        assert "data-theme" not in css, sheet.name
        assert "prefers-color-scheme" not in css, sheet.name


def test_the_status_colours_keep_their_meaning_in_both_themes() -> None:
    # green current, amber needs review, blue exploring, gray pending and off the path
    hues = {"--color-current": (100, 170), "--color-review": (20, 50), "--color-exploring": (200, 240)}
    for name, theme in _themes().items():
        for token, (low, high) in hues.items():
            assert low <= _hue(theme[token]) <= high, (name, token, theme[token])
        r, g, b, _ = _rgba(theme["--color-neutral"])
        assert max(r, g, b) - min(r, g, b) < 24, (name, "--color-neutral is not a gray")


def test_text_and_status_pills_are_readable_in_both_themes() -> None:
    pairs = [
        ("--color-text", "--color-panel"),
        ("--color-text", "--color-sunken"),
        ("--color-text", "--color-page"),
        ("--color-muted", "--color-panel"),
        ("--color-muted", "--color-sunken"),
        ("--color-muted", "--color-chip"),
        ("--color-accent-text", "--color-panel"),
        ("--color-accent-text", "--color-accent-soft"),
        ("--color-current", "--color-current-bg"),
        ("--color-review", "--color-review-bg"),
        ("--color-exploring", "--color-exploring-bg"),
        ("--color-neutral", "--color-neutral-bg"),
    ]
    for name, theme in _themes().items():
        panel = _rgba(theme["--color-panel"])[:3]
        for fg, bg in pairs:
            background = _over(theme[bg], panel)
            ratio = _contrast(_over(theme[fg], background), background)
            assert ratio >= READABLE, (name, fg, bg, round(ratio, 2))
