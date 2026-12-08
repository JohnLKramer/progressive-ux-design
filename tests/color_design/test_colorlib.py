import math

import pytest

import colorlib as cl


@pytest.mark.parametrize("text,hexv", [
    ("#fff", "#ffffff"), ("#0047BB", "#0047bb"), ("rgb(255 0 0)", "#ff0000"),
    ("rgb(0, 128, 255)", "#0080ff"), ("hsl(120, 100%, 25%)", "#008000"), ("hsl(0 0% 50%)", "#808080"),
])
def test_parse_to_hex(text, hexv):
    assert cl.to_hex(cl.parse(text)) == hexv


def test_parse_rejects_unknown():
    with pytest.raises(cl.ColorError):
        cl.parse("papayawhip")


def test_oklch_of_srgb_red_matches_reference():
    L, C, H = cl.srgb_to_oklch(cl.parse("#ff0000"))
    assert L == pytest.approx(0.628, abs=1e-3)
    assert C == pytest.approx(0.2577, abs=1e-3)
    assert H == pytest.approx(29.23, abs=0.1)


def test_white_is_achromatic():
    L, C, _ = cl.srgb_to_oklch((1.0, 1.0, 1.0))
    assert L == pytest.approx(1.0, abs=1e-4) and C < 1e-4


def test_oklch_round_trip():
    for hexv in ("#0047bb", "#ff7a59", "#1e7a46", "#7c4dff"):
        rgb = cl.parse(hexv)
        L, C, H = cl.srgb_to_oklch(rgb)
        back, clipped = cl.gamut_map(L, C, H)
        assert not clipped
        assert cl.to_hex(back) == hexv


def test_gamut_map_reduces_chroma_keeps_lightness_and_hue():
    rgb, clipped = cl.gamut_map(0.7, 0.4, 250)
    assert clipped
    L, C, H = cl.srgb_to_oklch(rgb)
    assert L == pytest.approx(0.7, abs=0.01)
    assert H == pytest.approx(250, abs=1.5)
    assert C < 0.4


def test_wcag_extremes_and_no_rounding():
    assert cl.wcag_ratio((0, 0, 0), (1, 1, 1)) == pytest.approx(21.0)
    r = cl.wcag_ratio(cl.parse("#777777"), cl.parse("#ffffff"))
    assert 4.47 < r < 4.5  # a 4.48:1 pair must fail 4.5:1


def test_apca_reference_values():
    assert cl.apca_lc((0, 0, 0), (1, 1, 1)) == pytest.approx(106.04, abs=0.05)
    assert cl.apca_lc((1, 1, 1), (0, 0, 0)) == pytest.approx(-107.88, abs=0.05)
    assert cl.apca_lc(cl.parse("#888888"), cl.parse("#888888")) == 0.0


def test_hue_distance_wraps():
    assert cl.hue_distance(350, 10) == 20
    assert math.isclose(cl.hue_distance(90, 270), 180)
