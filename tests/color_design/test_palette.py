import json

import pytest

import colorlib as cl
import palette as pl


def _roles(**over):
    roles = {
        "surface": "#fbfbfd", "surface-container": "#eef0f4", "on-surface": "#1a1c20",
        "on-surface-variant": "#4a4f58", "outline": "#747a86", "primary": "#0047bb", "on-primary": "#ffffff",
        "primary-container": "#d8e3ff", "on-primary-container": "#0a2254", "secondary-container": "#dde3f0",
        "on-secondary-container": "#1a2433", "tertiary": "#8a3a1d", "on-tertiary": "#ffffff",
        "error": "#b3261e", "on-error": "#ffffff",
    }
    roles.update(over)
    return roles


def _write(tmp_path, themes, name="p.json"):
    path = tmp_path / name
    path.write_text(json.dumps({"name": "t", "themes": themes}))
    return str(path)


def _theme(tid="a", **over):
    return {"id": tid, "label": "A <b>", "mode": "light", "roles": _roles(**over)}


def test_missing_role_fails_loudly(tmp_path):
    t = _theme()
    del t["roles"]["outline"]
    with pytest.raises(pl.PaletteError, match="missing roles outline"):
        pl.load([_write(tmp_path, [t])])


def test_unknown_role_fails_loudly(tmp_path):
    with pytest.raises(pl.PaletteError, match="unknown roles brand"):
        pl.load([_write(tmp_path, [_theme(brand="#123456")])])


def test_status_roles_come_in_pairs(tmp_path):
    with pytest.raises(pl.PaletteError, match="come as a pair"):
        pl.load([_write(tmp_path, [_theme(success="#1e7a46")])])


def test_duplicate_theme_ids_across_files_fail(tmp_path):
    a = _write(tmp_path, [_theme("x")], "a.json")
    b = _write(tmp_path, [_theme("x")], "b.json")
    with pytest.raises(pl.PaletteError, match="duplicate"):
        pl.load([a, b])


def test_check_flags_failing_pair_without_rounding(tmp_path):
    rep = pl.check_theme(pl.load([_write(tmp_path, [_theme(**{"on-surface-variant": "#777777", "surface": "#ffffff"})])])[0])
    pair = next(p for p in rep["contrast"] if p["fg"] == "on-surface-variant" and p["bg"] == "surface")
    assert pair["ratio"] == 4.47 and pair["pass"] is False and pair["threshold"] == 4.5


def test_non_text_pairs_use_three_to_one(tmp_path):
    rep = pl.check_theme(pl.load([_write(tmp_path, [_theme()])])[0])
    outline = next(p for p in rep["contrast"] if p["fg"] == "outline")
    assert outline["kind"] == "non-text" and outline["threshold"] == 3.0


def test_facts_report_vibration_black_on_white_and_collisions(tmp_path):
    t = _theme(**{"tertiary": "#ff2a2a", "on-tertiary": "#00c800", "on-surface": "#000000", "surface": "#ffffff",
                  "error": "#d93025"})
    facts = pl.check_theme(pl.load([_write(tmp_path, [t])])[0])["facts"]
    assert {"fg": "on-tertiary", "bg": "tertiary", "use": "badge label"} in facts["vibrating_pairs"]
    assert facts["pure_black_on_white"] is True
    assert any(c["status"] == "error" and "tertiary" in c["accent_roles"] for c in facts["status_hue_collisions"])


@pytest.mark.parametrize("primary,tertiary", [
    ("#0047BB", "#FF7A59"), ("#ffd54f", "#ff7043"), ("#7c4dff", "#00e5ff"), ("#2e7d32", "#ffb300"),
])
def test_build_gives_complete_passing_light_and_dark(tmp_path, primary, tertiary):
    built = pl.build({"primary": primary, "tertiary": tertiary, "success": "#1e7a46"}, "b", "B")
    path = tmp_path / "b.json"
    path.write_text(json.dumps(built))
    themes = pl.load([str(path)])
    assert [t["mode"] for t in themes] == ["light", "dark"]
    for t in themes:
        rep = pl.check_theme(t)
        on_pairs = [p for p in rep["contrast"] if p["fg"].startswith("on-") and p["bg"] == p["fg"][3:]]
        assert on_pairs and all(p["pass"] for p in on_pairs), [p for p in on_pairs if not p["pass"]]
        assert all(p["pass"] for p in rep["contrast"] if p["bg"] in ("surface", "surface-container")
                   and p["fg"] in ("on-surface", "on-surface-variant"))


def test_build_keeps_brand_primary_exactly():
    built = pl.build({"primary": "#0047BB", "tertiary": "#FF7A59"}, "b", "B", keep=("primary",))
    light = built["themes"][0]
    assert light["roles"]["primary"] == "#0047bb"
    assert "kept as given" in light["derivation"]["primary"]
    # dark theme re-tones the same hue instead
    dark_h = cl.srgb_to_oklch(cl.parse(built["themes"][1]["roles"]["primary"]))[2]
    assert dark_h == pytest.approx(cl.srgb_to_oklch(cl.parse("#0047bb"))[2], abs=3)


def test_build_rejects_keeping_unknown_source():
    with pytest.raises(pl.PaletteError, match="--keep secondary"):
        pl.build({"primary": "#0047BB", "tertiary": "#FF7A59"}, "b", "B", keep=("secondary",))


def test_scale_holds_hue_and_reports_gamut():
    steps = pl.scale("#0047BB", (0.97, 0.5, 0.2))
    assert [s["L"] for s in steps] == [0.97, 0.5, 0.2]
    assert steps[0]["chroma_reduced"] is True


def test_preview_is_self_contained_and_escapes(tmp_path):
    out = pl.preview(pl.load([_write(tmp_path, [_theme("a"), _theme("b")])]), "T")
    assert 'data-theme="a"' in out and 'data-theme="b"' in out
    assert "http://" not in out and "https://" not in out
    assert "A &lt;b&gt;" in out and "A <b>" not in out
    assert '<button id="contrast" aria-pressed="false">' in out


def test_cli_bad_input_exits_2(tmp_path, capsys):
    with pytest.raises(SystemExit) as e:
        pl.main(["check", str(tmp_path / "missing.json")])
    assert e.value.code == 2


def test_preview_names_mode_once(tmp_path):
    a = _theme("a"); a["label"] = "Calm — light"
    b = _theme("b"); b["label"] = "Calm"
    out = pl.preview(pl.load([_write(tmp_path, [a, b])]), "T")
    assert "Calm — light</h2>" in out and "Calm <small>(light)</small></h2>" in out


def _facts(tmp_path, **over):
    return pl.check_theme(pl.load([_write(tmp_path, [_theme(**over)])])[0])["facts"]


def test_facts_flag_foreground_hues_clashing_at_one_lightness(tmp_path):
    # Blue primary and orange tertiary at the same OKLCH lightness compete for the eye.
    f = _facts(tmp_path, primary="oklch(0.55 0.15 255)", tertiary="oklch(0.56 0.15 50)")
    assert f["same_lightness_hue_clash"][0]["roles"] == ["primary", "tertiary"]
    assert _facts(tmp_path, primary="oklch(0.45 0.15 255)", tertiary="oklch(0.62 0.15 50)")[
        "same_lightness_hue_clash"] == []


def test_facts_measure_neutral_hue_offset_from_main(tmp_path):
    assert _facts(tmp_path, surface="#ffffff")["neutral_hue_offset_from_main"] is None
    warm = _facts(tmp_path, surface="oklch(0.97 0.02 60)", primary="oklch(0.5 0.15 255)")
    assert warm["neutral_hue_offset_from_main"] > 150


def test_build_surface_chroma_tints_surfaces_toward_primary():
    p = pl.build({"primary": "#7a1f3d", "tertiary": "#c9a24a"}, "m", "Menu", surface_chroma=0.04)
    chroma = {}
    for t in p["themes"]:
        l, c, h = cl.srgb_to_oklch(cl.parse(t["roles"]["surface"]))
        chroma[t["mode"]] = c
        assert cl.hue_distance(h, cl.srgb_to_oklch(cl.parse("#7a1f3d"))[2]) < 8
    assert chroma["dark"] == pytest.approx(0.04, abs=0.006)
    assert chroma["light"] > 0.015  # gamut near white is small; the light surface steps down to hold a tint


def test_build_dark_primary_keeps_dark_colour_deep(tmp_path):
    p = pl.build({"primary": "#7a1f3d", "tertiary": "#c9a24a", "dark_primary": "#c9a24a"}, "m", "Menu")
    dark = next(t for t in p["themes"] if t["mode"] == "dark")
    assert dark["roles"]["primary"] == "#c9a24a"
    l, c, h = cl.srgb_to_oklch(cl.parse(dark["roles"]["primary-container"]))
    assert l < 0.45 and cl.hue_distance(h, cl.srgb_to_oklch(cl.parse("#7a1f3d"))[2]) < 10
    path = tmp_path / "b.json"
    path.write_text(json.dumps(p))
    for rep in map(pl.check_theme, pl.load([str(path)])):
        assert all(x["pass"] for x in rep["contrast"] if x["fg"].startswith("on-")), rep["id"]


def test_build_modes_light_only():
    p = pl.build({"primary": "#0047bb", "tertiary": "#8a3a1d"}, "x", "X", modes=("light",))
    assert [t["mode"] for t in p["themes"]] == ["light"]
    with pytest.raises(pl.PaletteError, match="not light or dark"):
        pl.build({"primary": "#0047bb", "tertiary": "#8a3a1d"}, "x", "X", modes=("dim",))


def test_preview_page_overrides_role_variables_per_theme(tmp_path):
    page = tmp_path / "site" / "index.html"
    page.parent.mkdir()
    page.write_text("<html><head><style>:root{--primary:#000}body{background:var(--surface);color:var(--on-surface)}"
                    "a{color:var( --primary )}</style></head><body><a>x</a></body></html>")
    files = [_write(tmp_path, [_theme("a"), _theme("b", primary="#7a1f3d")])]
    out = tmp_path / "out.html"
    assert pl.main(["preview", *files, "--page", str(page), "--out", str(out)]) == 0
    doc = out.read_text()
    assert doc.count('<iframe class="page" sandbox=""') == 2
    assert "--primary:#7a1f3d !important;" in doc and "--primary:#0047bb !important;" in doc
    assert page.parent.resolve().as_uri() in doc
    assert "Roles this page does not use:" in doc and "<script src" not in doc


def test_preview_page_without_role_variables_fails(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text("<html><head><style>body{color:#123}</style></head></html>")
    with pytest.raises(SystemExit) as e:
        pl.main(["preview", _write(tmp_path, [_theme()]), "--page", str(page), "--out", str(tmp_path / "o.html")])
    assert e.value.code == 2
    assert "role-named CSS variables" in capsys.readouterr().err


def test_cli_build_options(tmp_path):
    out = tmp_path / "b.json"
    assert pl.main(["build", "--primary", "#1f2a5c", "--tertiary", "#e07a1f", "--dark-primary", "#e07a1f",
                    "--surface-chroma", "0.03", "--modes", "dark", "--id", "n", "--label", "Navy",
                    "--out", str(out)]) == 0
    themes = json.loads(out.read_text())["themes"]
    assert [t["mode"] for t in themes] == ["dark"] and themes[0]["roles"]["primary"] == "#e07a1f"


def test_build_never_places_accent_in_the_primary_lightness_band(tmp_path):
    p = pl.build({"primary": "#2d3afd", "tertiary": "#c6f000"}, "s", "Store")
    path = tmp_path / "s.json"
    path.write_text(json.dumps(p))
    for rep in map(pl.check_theme, pl.load([str(path)])):
        assert rep["facts"]["same_lightness_hue_clash"] == [], rep["id"]
        assert all(x["pass"] for x in rep["contrast"]), rep["id"]
