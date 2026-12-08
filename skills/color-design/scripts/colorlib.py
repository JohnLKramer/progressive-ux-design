"""Colour maths for the color-design skill: parsing, OKLCH, WCAG 2 contrast, APCA.

Standard library only. All public functions take and return plain floats/tuples.
sRGB channels are 0..1 floats. OKLCH is (L 0..1, C >= 0, H degrees 0..360).
"""

from __future__ import annotations

import math
import re

# --- parsing -----------------------------------------------------------------

_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_FUNC = re.compile(r"^(rgb|hsl|oklch)\(\s*([^)]*)\)$", re.IGNORECASE)


class ColorError(ValueError):
    """A colour string that cannot be parsed or is out of range."""


def _num(token: str, scale_pct: float) -> float:
    token = token.strip()
    if token.endswith("%"):
        return float(token[:-1]) / 100.0 * scale_pct
    if token.endswith("deg"):
        return float(token[:-3])
    return float(token)


def parse(color: str) -> tuple[float, float, float]:
    """Parse hex, rgb(), hsl() or oklch() into sRGB 0..1 (gamut-mapped for oklch)."""
    s = color.strip()
    m = _HEX.match(s)
    if m:
        h = m.group(1)
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))  # type: ignore[return-value]
    m = _FUNC.match(s)
    if not m:
        raise ColorError(f"unsupported colour {color!r}: use #hex, rgb(), hsl() or oklch()")
    kind = m.group(1).lower()
    body = m.group(2).split("/")[0]
    parts = [p for p in re.split(r"[\s,]+", body.strip()) if p]
    if len(parts) != 3:
        raise ColorError(f"{color!r}: expected three components")
    if kind == "rgb":
        return tuple(_clamp01(_num(p, 255.0) / 255.0) for p in parts)  # type: ignore[return-value]
    if kind == "hsl":
        h = _num(parts[0], 360.0)
        sat = _num(parts[1], 1.0)
        light = _num(parts[2], 1.0)
        if not parts[1].endswith("%"):
            sat /= 100.0
        if not parts[2].endswith("%"):
            light /= 100.0
        return hsl_to_srgb(h, sat, light)
    lightness = _num(parts[0], 1.0)
    chroma = _num(parts[1], 0.4)
    hue = 0.0 if parts[2] == "none" else _num(parts[2], 360.0)
    return gamut_map(lightness, chroma, hue)[0]


def _clamp01(x: float) -> float:
    return min(1.0, max(0.0, x))


def hsl_to_srgb(h: float, s: float, l: float) -> tuple[float, float, float]:
    h = (h % 360.0) / 360.0
    if s == 0:
        return (l, l, l)
    q = l * (1 + s) if l < 0.5 else l + s - l * s
    p = 2 * l - q

    def hue(t: float) -> float:
        t %= 1.0
        if t < 1 / 6:
            return p + (q - p) * 6 * t
        if t < 1 / 2:
            return q
        if t < 2 / 3:
            return p + (q - p) * (2 / 3 - t) * 6
        return p

    return (hue(h + 1 / 3), hue(h), hue(h - 1 / 3))


def to_hex(rgb: tuple[float, float, float]) -> str:
    return "#" + "".join(f"{round(_clamp01(c) * 255):02x}" for c in rgb)


# --- OKLab / OKLCH -----------------------------------------------------------


def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _delin(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055


def srgb_to_oklch(rgb: tuple[float, float, float]) -> tuple[float, float, float]:
    r, g, b = (_lin(c) for c in rgb)
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    bb = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_
    C = math.hypot(a, bb)
    H = math.degrees(math.atan2(bb, a)) % 360.0
    return (L, C, H if C > 1e-4 else 0.0)


def _oklch_to_linear(L: float, C: float, H: float) -> tuple[float, float, float]:
    a = C * math.cos(math.radians(H))
    b = C * math.sin(math.radians(H))
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_**3, m_**3, s_**3
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def in_srgb_gamut(L: float, C: float, H: float, eps: float = 1e-5) -> bool:
    return all(-eps <= c <= 1 + eps for c in _oklch_to_linear(L, C, H))


def gamut_map(L: float, C: float, H: float) -> tuple[tuple[float, float, float], bool]:
    """OKLCH -> sRGB, reducing chroma (hue and lightness kept) until in gamut.

    Returns (rgb, was_clipped)."""
    L = _clamp01(L)
    clipped = False
    if not in_srgb_gamut(L, C, H):
        clipped = True
        lo, hi = 0.0, C
        for _ in range(40):
            mid = (lo + hi) / 2
            if in_srgb_gamut(L, mid, H):
                lo = mid
            else:
                hi = mid
        C = lo
    rgb = tuple(_clamp01(_delin(_clamp01(c))) for c in _oklch_to_linear(L, C, H))
    return rgb, clipped  # type: ignore[return-value]


def format_oklch(lch: tuple[float, float, float]) -> str:
    L, C, H = lch
    return f"oklch({L:.3f} {C:.3f} {H:.1f})"


# --- contrast ----------------------------------------------------------------


def relative_luminance(rgb: tuple[float, float, float]) -> float:
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def wcag_ratio(fg: tuple[float, float, float], bg: tuple[float, float, float]) -> float:
    """WCAG 2.x contrast ratio, unrounded (4.499 fails 4.5)."""
    a, b = relative_luminance(fg), relative_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def apca_lc(text: tuple[float, float, float], bg: tuple[float, float, float]) -> float:
    """APCA 0.0.98G-4g lightness contrast (Lc). Advisory only: not a W3C standard."""

    def y(rgb: tuple[float, float, float]) -> float:
        r, g, b = rgb
        v = 0.2126729 * r**2.4 + 0.7151522 * g**2.4 + 0.0721750 * b**2.4
        return v + (0.022 - v) ** 1.414 if v < 0.022 else v

    yt, yb = y(text), y(bg)
    if abs(yb - yt) < 0.0005:
        return 0.0
    if yb > yt:
        sapc = (yb**0.56 - yt**0.57) * 1.14
        out = 0.0 if sapc < 0.1 else sapc - 0.027
    else:
        sapc = (yb**0.65 - yt**0.62) * 1.14
        out = 0.0 if sapc > -0.1 else sapc + 0.027
    return out * 100.0


def hue_distance(h1: float, h2: float) -> float:
    d = abs(h1 - h2) % 360.0
    return min(d, 360.0 - d)
