from pathlib import Path

import pytest

pytest.importorskip("playwright.sync_api")

import page_colors as pc  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "pairs.html"


@pytest.fixture(scope="module")
def report(capsys_module=None):
    import io
    import json
    from contextlib import redirect_stdout

    buf = io.StringIO()
    with redirect_stdout(buf):
        assert pc.main(["--html", str(FIXTURE)]) == 0
    return json.loads(buf.getvalue())


def _text(report, sample):
    return next(t for t in report["text"] if t["sample"] == sample)


def test_text_pairs_use_effective_background(report):
    on_dark = _text(report, "On dark")
    assert on_dark["fg"] == "#ffffff" and on_dark["bg"] == "#123456"
    assert _text(report, "Body text")["bg"] == "#ffffff"


def test_large_text_threshold(report):
    big = _text(report, "Large grey")
    assert big["large"] is True and big["needs"] == 3.0 and big["ratio"] == 3.54


def test_disabled_is_marked(report):
    assert _text(report, "Off")["disabled"] is True


def test_focus_indicator_detection(report):
    focus = {f["sample"]: f["indicator"] for f in report["focus"]}
    assert focus["No ring"] is False
    assert focus["Ringed"] is True


def test_border_contrast_of_field(report):
    field = next(f for f in report["fills"] if f["selector"].endswith("input.ghost"))
    assert field["border"] == "#cccccc" and field["border_vs_around"] < 3
