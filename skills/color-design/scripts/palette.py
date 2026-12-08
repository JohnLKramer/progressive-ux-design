"""color-design palette tool.

  python3 -I palette.py convert <colour>...
  python3 -I palette.py scale <colour> [--steps 0.98,0.95,...]
  python3 -I palette.py check <palette.json>...
  python3 -I palette.py preview <palette.json>... --out <preview.html>

Palette file shape (see palette-format.md): {"name": str, "themes": [{"id", "label",
"mode": "light"|"dark", "rationale"?: str, "roles": {role: colour}, "extra"?: {name: colour}}]}.
Exit codes: 0 ok, 2 bad input (message on stderr).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colorlib as cl  # noqa: E402

REQUIRED_ROLES = (
    "surface", "surface-container", "on-surface", "on-surface-variant", "outline",
    "primary", "on-primary", "primary-container", "on-primary-container",
    "secondary-container", "on-secondary-container", "tertiary", "on-tertiary",
    "error", "on-error",
)
OPTIONAL_ROLES = ("success", "on-success", "warning", "on-warning")

# (fg, bg, kind, use). kind "text" needs 4.5:1 (WCAG 1.4.3), "non-text" needs 3:1 (1.4.11).
PAIRINGS = (
    ("on-surface", "surface", "text", "body text"),
    ("on-surface", "surface-container", "text", "text on cards and bars"),
    ("on-surface-variant", "surface", "text", "secondary text"),
    ("on-surface-variant", "surface-container", "text", "secondary text on cards"),
    ("primary", "surface", "text", "links and text buttons"),
    ("on-primary", "primary", "text", "filled button label"),
    ("on-primary-container", "primary-container", "text", "callout text"),
    ("on-secondary-container", "secondary-container", "text", "tonal button label"),
    ("on-tertiary", "tertiary", "text", "badge label"),
    ("error", "surface", "text", "error message"),
    ("on-error", "error", "text", "error badge label"),
    ("on-success", "success", "text", "success badge label"),
    ("on-warning", "warning", "text", "warning badge label"),
    ("outline", "surface", "non-text", "input border"),
    ("primary", "surface", "non-text", "focus ring, filled button edge"),
    ("primary", "surface-container", "non-text", "focus ring on cards"),
)
THRESHOLD = {"text": 4.5, "non-text": 3.0}
CHROMATIC_C = 0.04  # below this OKLCH chroma a colour reads as a neutral


class PaletteError(ValueError):
    pass


def die(msg: str) -> "None":
    print(f"palette.py: {msg}", file=sys.stderr)
    sys.exit(2)


# --- loading -----------------------------------------------------------------


def load(paths: list[str]) -> list[dict]:
    themes: list[dict] = []
    seen: set[str] = set()
    for p in paths:
        try:
            data = json.loads(Path(p).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            raise PaletteError(f"{p}: {e}") from e
        if not isinstance(data, dict) or not isinstance(data.get("themes"), list) or not data["themes"]:
            raise PaletteError(f"{p}: needs a non-empty 'themes' list")
        for t in data["themes"]:
            themes.append(_theme(p, data.get("name", Path(p).stem), t, seen))
    return themes


def _theme(path: str, palette_name: str, t: dict, seen: set[str]) -> dict:
    for key in ("id", "label", "mode", "roles"):
        if key not in t:
            raise PaletteError(f"{path}: theme missing '{key}'")
    if t["id"] in seen:
        raise PaletteError(f"{path}: duplicate theme id {t['id']!r}")
    seen.add(t["id"])
    if t["mode"] not in ("light", "dark"):
        raise PaletteError(f"{path}: theme {t['id']}: mode must be 'light' or 'dark'")
    roles = t["roles"]
    missing = [r for r in REQUIRED_ROLES if r not in roles]
    if missing:
        raise PaletteError(f"{path}: theme {t['id']}: missing roles {', '.join(missing)}")
    unknown = [r for r in roles if r not in REQUIRED_ROLES + OPTIONAL_ROLES]
    if unknown:
        raise PaletteError(
            f"{path}: theme {t['id']}: unknown roles {', '.join(unknown)} (put other colours in 'extra')"
        )
    for a, b in (("success", "on-success"), ("warning", "on-warning")):
        if (a in roles) != (b in roles):
            raise PaletteError(f"{path}: theme {t['id']}: '{a}' and '{b}' come as a pair")
    resolved = {}
    for name, value in list(roles.items()) + [(f"extra:{k}", v) for k, v in t.get("extra", {}).items()]:
        try:
            rgb = cl.parse(value)
        except cl.ColorError as e:
            raise PaletteError(f"{path}: theme {t['id']}: {name}: {e}") from e
        lch = cl.srgb_to_oklch(rgb)
        resolved[name] = {"value": value, "hex": cl.to_hex(rgb), "oklch": cl.format_oklch(lch),
                          "rgb": rgb, "lch": lch}
    return {"palette": palette_name, "id": t["id"], "label": t["label"], "mode": t["mode"],
            "rationale": t.get("rationale", ""), "colors": resolved}


# --- checking ----------------------------------------------------------------


def check_theme(theme: dict) -> dict:
    c = theme["colors"]
    pairs = []
    for fg, bg, kind, use in PAIRINGS:
        if fg not in c or bg not in c:
            continue
        ratio = cl.wcag_ratio(c[fg]["rgb"], c[bg]["rgb"])
        pairs.append({
            "fg": fg, "bg": bg, "kind": kind, "use": use,
            "ratio": int(ratio * 100) / 100, "threshold": THRESHOLD[kind],
            "pass": ratio >= THRESHOLD[kind],
            "apca_lc": round(cl.apca_lc(c[fg]["rgb"], c[bg]["rgb"]), 1),
        })
    return {"id": theme["id"], "label": theme["label"], "mode": theme["mode"],
            "roles": {k: {kk: v[kk] for kk in ("value", "hex", "oklch")} for k, v in c.items()},
            "contrast": pairs, "facts": facts(theme)}


def facts(theme: dict) -> dict:
    """Measurable colour facts for the aesthetic judgement. Not verdicts."""
    c = {k: v for k, v in theme["colors"].items() if not k.startswith("extra:")}
    status = {"error", "on-error", "success", "on-success", "warning", "on-warning"}
    families = _families({k: v["lch"] for k, v in c.items()
                          if v["lch"][1] >= CHROMATIC_C and k not in status})
    collisions = [
        {"status": s, "status_hue": round(c[s]["lch"][2], 1), "accent_roles": fam["roles"]}
        for s in ("error", "success", "warning") if s in c
        for fam in families if cl.hue_distance(fam["hue"], c[s]["lch"][2]) <= 25
    ]
    pc = c["primary"]["lch"][1]
    outshine = [
        {"role": r, "chroma": round(c[r]["lch"][1], 3), "primary_chroma": round(pc, 3)}
        for r in ("tertiary", "secondary-container", "primary-container")
        if c[r]["lch"][1] > pc * 1.15 and c[r]["lch"][1] >= CHROMATIC_C
    ]
    vibration = []
    for fg, bg, _, use in PAIRINGS:
        if fg in c and bg in c:
            (l1, c1, h1), (l2, c2, h2) = c[fg]["lch"], c[bg]["lch"]
            if c1 >= 0.1 and c2 >= 0.1 and cl.hue_distance(h1, h2) >= 90 and abs(l1 - l2) < 0.2:
                vibration.append({"fg": fg, "bg": bg, "use": use})
    neutrals = {k: round(v["lch"][1], 3) for k, v in c.items()
                if k in ("surface", "surface-container", "on-surface", "on-surface-variant", "outline")}
    # Cohesion: do the neutrals lean toward the palette's main hue, and do two hue
    # families compete at one lightness in the foreground?
    main_hues = [c[r]["lch"][2] for r in ("primary", "primary-container") if c[r]["lch"][1] >= CHROMATIC_C]
    s_l, s_c, s_h = c["surface"]["lch"]
    off_main = None
    if s_c >= 0.004 and main_hues:
        off_main = round(min(cl.hue_distance(s_h, h) for h in main_hues), 1)
    # Only saturated foregrounds compete; tinted text (C about 0.03-0.06) does not.
    fg = [r for r in ("primary", "tertiary", "on-surface", "on-surface-variant") if c[r]["lch"][1] >= 0.08]
    clash = []
    for i, a in enumerate(fg):
        for b in fg[i + 1:]:
            (la, _, ha), (lb, _, hb) = c[a]["lch"], c[b]["lch"]
            if cl.hue_distance(ha, hb) > 25 and abs(la - lb) < 0.08:
                clash.append({"roles": [a, b], "lightness": [round(la, 3), round(lb, 3)],
                              "hues": [round(ha, 1), round(hb, 1)]})
    return {
        "accent_hue_families": families,
        "accent_hue_count": len(families),
        "status_hue_collisions": collisions,
        "secondary_outshines_primary": outshine,
        "vibrating_pairs": vibration,
        "neutral_chroma": neutrals,
        "neutral_hue_offset_from_main": off_main,
        "same_lightness_hue_clash": clash,
        "surface_lightness_step": round(abs(c["surface"]["lch"][0] - c["surface-container"]["lch"][0]), 3),
        "pure_black_on_white": c["on-surface"]["hex"] in ("#000000",) and c["surface"]["hex"] == "#ffffff",
    }


def _families(lchs: dict) -> list[dict]:
    families: list[dict] = []
    for name, (_, _, h) in sorted(lchs.items(), key=lambda kv: kv[1][2]):
        for fam in families:
            if cl.hue_distance(fam["hue"], h) <= 25:
                fam["roles"].append(name)
                break
        else:
            families.append({"hue": round(h, 1), "roles": [name]})
    return families


# --- scale -------------------------------------------------------------------

DEFAULT_STEPS = (0.99, 0.97, 0.93, 0.87, 0.78, 0.68, 0.58, 0.48, 0.39, 0.30, 0.22, 0.15)


def scale(color: str, steps: tuple[float, ...]) -> list[dict]:
    _, C, H = cl.srgb_to_oklch(cl.parse(color))
    out = []
    for L in steps:
        rgb, clipped = cl.gamut_map(L, C, H)
        lch = cl.srgb_to_oklch(rgb)
        out.append({"L": L, "hex": cl.to_hex(rgb), "oklch": cl.format_oklch(lch),
                    "chroma_reduced": clipped,
                    "contrast_vs_white": int(cl.wcag_ratio(rgb, (1, 1, 1)) * 100) / 100,
                    "contrast_vs_black": int(cl.wcag_ratio(rgb, (0, 0, 0)) * 100) / 100})
    return out


# --- build -------------------------------------------------------------------

# Starting OKLCH lightness per role, adapted from Material 3's tone assignments.
# (fill role, L light, L dark, chroma source). On-colours are solved separately.
FILL_TARGETS = {
    "light": {"surface": 0.985, "surface-container": 0.955, "primary": 0.50, "primary-container": 0.92,
              "secondary-container": 0.91, "tertiary": 0.64, "error": 0.52, "success": 0.52, "warning": 0.80,
              "outline": 0.58, "on-surface": 0.22, "on-surface-variant": 0.44},
    "dark": {"surface": 0.19, "surface-container": 0.235, "primary": 0.80, "primary-container": 0.36,
             "secondary-container": 0.34, "tertiary": 0.68, "error": 0.76, "success": 0.78, "warning": 0.80,
             "outline": 0.62, "on-surface": 0.93, "on-surface-variant": 0.79},
}
TINTED_LIGHT_L = {"surface": 0.965, "surface-container": 0.935}
ON_PAIRS = (("on-primary", "primary"), ("on-primary-container", "primary-container"),
            ("on-secondary-container", "secondary-container"), ("on-tertiary", "tertiary"),
            ("on-error", "error"), ("on-success", "success"), ("on-warning", "warning"))


def _tone(L: float, C: float, H: float) -> str:
    return cl.to_hex(cl.gamut_map(L, C, H)[0])


def _solve_on(fill_hex: str, hue: float, chroma: float, mode_hint: float) -> str:
    """Pick the on-colour in the fill's hue that reaches 4.5:1, nearest to mode_hint lightness."""
    fill = cl.parse(fill_hex)
    fill_l = cl.srgb_to_oklch(fill)[0]
    direction = 1 if fill_l < 0.62 else -1
    L = mode_hint
    for _ in range(60):
        cand = _tone(L, chroma, hue)
        if cl.wcag_ratio(cl.parse(cand), fill) >= 4.5:
            return cand
        L = min(1.0, max(0.0, L + 0.01 * direction))
    raise PaletteError(f"no on-colour reaches 4.5:1 on {fill_hex}; move the fill's lightness")


KEEPABLE = ("primary", "tertiary", "error", "success", "warning")


def build(sources: dict, theme_id: str, label: str, keep: tuple[str, ...] = (),
          surface_chroma: float = 0.008, modes: tuple[str, ...] = ("light", "dark")) -> dict:
    """Derive role sets from source colours. Returns a palette dict.

    surface_chroma tints surfaces toward the neutral hue (default near-neutral; 0.03-0.06
    gives rich, coloured surfaces). sources["dark_primary"], when given, supplies the dark
    theme's primary exactly as given, and the source primary moves to the dark
    primary-container at full chroma: a colour defined by its darkness (claret, navy)
    stays deep instead of being lightened into a pastel."""
    for m in modes:
        if m not in ("light", "dark"):
            raise PaletteError(f"--modes: {m!r} is not light or dark")
    def lch(name: str) -> tuple[float, float, float]:
        return cl.srgb_to_oklch(cl.parse(sources[name]))

    _, pc, ph = lch("primary")
    _, tc, th = lch("tertiary")
    if "secondary" in sources:
        _, sc, sh = lch("secondary")
    else:
        sc, sh = pc * 0.35, ph
    nh = sources.get("neutral_hue", ph)
    _, ec, eh = lch("error") if "error" in sources else (0, 0.19, 27.0)
    sc0 = surface_chroma
    chroma = {"primary": (pc, ph), "primary-container": (pc * 0.45, ph), "secondary-container": (sc * 0.6, sh),
              "tertiary": (tc, th), "error": (ec, eh), "surface": (sc0, nh), "surface-container": (sc0 * 1.5, nh),
              "on-surface": (min(0.03, max(0.015, sc0)), nh), "on-surface-variant": (min(0.05, max(0.025, sc0 * 1.2)), nh),
              "outline": (min(0.06, max(0.03, sc0 * 1.5)), nh)}
    for opt in ("success", "warning"):
        if opt in sources:
            _, c_, h_ = lch(opt)
            chroma[opt] = (c_, h_)
    themes = []
    for mode in modes:
        roles: dict[str, str] = {}
        derivation: dict[str, str] = {}
        mode_chroma = dict(chroma)
        dark_override = mode == "dark" and "dark_primary" in sources
        if dark_override:
            mode_chroma["primary-container"] = (pc, ph)
        for role, (c_, h_) in mode_chroma.items():
            L = FILL_TARGETS[mode][role]
            if mode == "light" and role in TINTED_LIGHT_L and surface_chroma > 0.012:
                L = TINTED_LIGHT_L[role]  # near-white holds almost no chroma; step down so the tint shows
            roles[role] = _tone(L, c_, h_)
            derivation[role] = f"L {L} C {c_:.3f} H {h_:.1f}"
        if dark_override:
            exact = cl.to_hex(cl.parse(sources["dark_primary"]))
            roles["primary"] = exact
            derivation["primary"] = f"dark primary {exact} given as source"
            dc, dh = lch("dark_primary")[1:]
            mode_chroma["primary"] = (dc, dh)
        if mode == "light":
            for role in keep:
                if role not in KEEPABLE or role not in sources:
                    raise PaletteError(f"--keep {role}: only a given source of {', '.join(KEEPABLE)} can be kept")
                exact = cl.to_hex(cl.parse(sources[role]))
                roles[role] = exact
                derivation[role] = f"source value {exact} kept as given"
        for on, fill in ON_PAIRS:
            if fill not in roles:
                continue
            c_, h_ = mode_chroma[fill]
            fill_l = cl.srgb_to_oklch(cl.parse(roles[fill]))[0]
            hint = 0.99 if fill_l < 0.62 else 0.25
            roles[on] = _solve_on(roles[fill], h_, min(c_, 0.03) if hint > 0.9 else min(c_, 0.08), hint)
            derivation[on] = f"solved for 4.5:1 on {fill}"
        themes.append({"id": f"{theme_id}-{mode}", "label": f"{label} — {mode}", "mode": mode,
                       "rationale": "", "roles": roles, "derivation": derivation,
                       "extra": {"brand": sources["primary"]}})
    return {"name": label, "sources": sources, "themes": themes}


# --- preview -----------------------------------------------------------------

def _e(s: str) -> str:
    return html.escape(str(s), quote=True)


def _vars(theme: dict) -> str:
    return ";".join(f"--{k}:{v['hex']}" for k, v in theme["colors"].items() if not k.startswith("extra:"))


def _sample_ui(theme: dict) -> str:
    has = theme["colors"]
    success = (
        '<p class="msg ok"><span class="ico" aria-hidden="true">&#10003;</span> Saved. '
        '<span class="badge success">Synced</span></p>' if "success" in has else ""
    )
    warning = ('<span class="badge warning">Due soon</span>' if "warning" in has else "")
    return f"""
<div class="ui">
  <div class="bar"><strong>Ledger</strong><nav><a class="on" href="#">Home</a><a href="#">Reports</a><a href="#">Settings</a></nav></div>
  <div class="body">
    <h3>This week</h3>
    <p>You spent less than last week. <a href="#">See the breakdown</a>.</p>
    <p class="muted">Updated 5 minutes ago</p>
    <div class="card">
      <div class="row"><span class="title">Groceries</span><span class="badge tertiary">New</span>{warning}</div>
      <div class="amount">$214.90</div>
      <div class="row btns"><button class="filled">Pay now</button><button class="tonal">Details</button><button class="text">Skip</button></div>
    </div>
    <label>Note<input value="Weekly shop"></label>
    <label>Focused<input class="focus" value="Tab to here"></label>
    <div class="callout"><strong>Tip:</strong> set a budget to get alerts.</div>
    <p class="msg err"><span class="ico" aria-hidden="true">!</span> Payment failed. <span class="badge error">Retry</span></p>
    {success}
  </div>
</div>"""


def _swatches(theme: dict, report: dict) -> str:
    cells = []
    for name, v in theme["colors"].items():
        label = name.replace("extra:", "extra · ")
        cells.append(
            f'<div class="sw"><span class="chip" style="background:{v["hex"]}"></span>'
            f'<span class="nm">{_e(label)}</span><code>{_e(v["hex"])}</code><code>{_e(v["oklch"])}</code></div>'
        )
    pairs = []
    for p in report["contrast"]:
        fg, bg = theme["colors"][p["fg"]]["hex"], theme["colors"][p["bg"]]["hex"]
        mark = "pass" if p["pass"] else "fail"
        pairs.append(
            f'<div class="pair" style="background:{bg};color:{fg}"><span class="aa">Aa</span>'
            f'<span class="pn">{_e(p["fg"])} on {_e(p["bg"])}</span>'
            f'<span class="ratio {mark}">{p["ratio"]:.2f}:1 {mark} ({_e(p["kind"])} &ge;{p["threshold"]}) · APCA Lc {p["apca_lc"]}</span></div>'
        )
    return f'<div class="swatches">{"".join(cells)}</div><div class="pairs">{"".join(pairs)}</div>'


CSS = """
:root{color-scheme:light dark;font:14px/1.45 system-ui,sans-serif}
body{margin:0;background:#f3f3f3;color:#1d1d1f}
header.tool{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:10px 16px;background:#fff;border-bottom:1px solid #ddd}
header.tool h1{font-size:16px;margin:0 12px 0 0}
header.tool fieldset{border:0;display:flex;gap:6px;padding:0;margin:0}
header.tool button{font:inherit;padding:4px 10px;border:1px solid #bbb;border-radius:6px;background:#fff;cursor:pointer}
header.tool button[aria-pressed=true]{background:#1d1d1f;color:#fff;border-color:#1d1d1f}
#themes{display:grid;gap:16px;padding:16px;grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}
#themes.single{grid-template-columns:1fr;max-width:900px;margin:auto}
#themes.single .theme:not(.active){display:none}
.theme{border-radius:12px;overflow:hidden;background:#fff;border:1px solid #ddd}
.theme>h2{font-size:14px;margin:0;padding:8px 12px;background:#fff;color:#1d1d1f;border-bottom:1px solid #eee}
.theme>details{padding:6px 12px;background:#fff;color:#444;border-bottom:1px solid #eee}
.view-swatches .ui,.view-ui .sw-block{display:none}
.ui{background:var(--surface);color:var(--on-surface)}
.ui .bar{display:flex;justify-content:space-between;align-items:center;padding:10px 14px;background:var(--surface-container)}
.ui nav a{margin-left:12px;color:var(--on-surface-variant);text-decoration:none}
.ui nav a.on{color:var(--primary);font-weight:600}
.ui .body{padding:14px}
.ui h3{margin:0 0 4px;font-size:20px}
.ui p{margin:6px 0}
.ui a{color:var(--primary)}
.ui .muted{color:var(--on-surface-variant);font-size:13px}
.ui .card{background:var(--surface-container);border-radius:10px;padding:12px;margin:10px 0}
.ui .row{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
.ui .title{font-weight:600}
.ui .amount{font-size:24px;font-weight:700;margin:4px 0 8px}
.ui button{font:600 14px system-ui,sans-serif;border-radius:999px;padding:8px 14px;border:0;cursor:pointer}
.ui button.filled{background:var(--primary);color:var(--on-primary)}
.ui button.tonal{background:var(--secondary-container);color:var(--on-secondary-container)}
.ui button.text{background:transparent;color:var(--primary)}
.ui .badge{font-size:12px;padding:1px 8px;border-radius:999px}
.ui .badge.tertiary{background:var(--tertiary);color:var(--on-tertiary)}
.ui .badge.error{background:var(--error);color:var(--on-error)}
.ui .badge.success{background:var(--success);color:var(--on-success)}
.ui .badge.warning{background:var(--warning);color:var(--on-warning)}
.ui label{display:block;margin:8px 0;font-size:13px;color:var(--on-surface-variant)}
.ui input{display:block;width:100%;box-sizing:border-box;margin-top:3px;font:14px system-ui;padding:8px;border-radius:6px;border:1px solid var(--outline);background:var(--surface);color:var(--on-surface)}
.ui input.focus{outline:2px solid var(--primary);outline-offset:2px}
.ui .callout{background:var(--primary-container);color:var(--on-primary-container);padding:10px;border-radius:8px;margin:10px 0}
.ui .msg.err{color:var(--error)}
.ui .msg.ok{color:var(--on-surface)}
.ui .ico{display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;border:2px solid currentColor;font-weight:700;font-size:11px}
.sw-block{padding:10px 12px;background:#fff;color:#1d1d1f}
.swatches{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px}
.sw{display:grid;grid-template-columns:28px 1fr;column-gap:6px;font-size:11px;align-items:center}
.sw .chip{grid-row:span 3;width:28px;height:42px;border-radius:6px;border:1px solid #0002}
.sw .nm{font-weight:600}
.pairs{display:grid;gap:4px;margin-top:10px}
.pair{display:flex;gap:10px;align-items:center;padding:6px 8px;border-radius:6px;font-size:12px}
.pair .aa{font-size:18px;font-weight:600}
.ratio{display:none;margin-left:auto;background:#fff;color:#111;padding:1px 6px;border-radius:4px;font-size:11px}
.ratio.fail{background:#b00020;color:#fff}
.show-contrast .ratio{display:inline}
"""

JS = """
const T=document.getElementById('themes');const B=document.body;
function press(group,btn){document.querySelectorAll('[data-group='+group+']').forEach(b=>b.setAttribute('aria-pressed',b===btn))}
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{B.classList.remove('view-ui','view-swatches');if(b.dataset.view!=='both')B.classList.add('view-'+b.dataset.view);press('view',b)});
document.querySelectorAll('[data-layout]').forEach(b=>b.onclick=()=>{T.classList.toggle('single',b.dataset.layout==='single');press('layout',b)});
const themes=[...document.querySelectorAll('.theme')];let i=0;
function show(n){i=(n+themes.length)%themes.length;themes.forEach((t,k)=>t.classList.toggle('active',k===i));document.getElementById('which').textContent=themes[i].querySelector('h2').textContent}
document.getElementById('prev').onclick=()=>show(i-1);document.getElementById('next').onclick=()=>show(i+1);
document.addEventListener('keydown',e=>{if(e.key==='ArrowLeft')show(i-1);if(e.key==='ArrowRight')show(i+1)});
const c=document.getElementById('contrast');c.onclick=()=>{B.classList.toggle('show-contrast');c.setAttribute('aria-pressed',B.classList.contains('show-contrast'))};
show(0);
"""


def preview(themes: list[dict], title: str) -> str:
    sections = []
    for t in themes:
        rep = check_theme(t)
        mode_tag = "" if t["mode"] in t["label"].lower() else f' <small>({_e(t["mode"])})</small>'
        why = f"<details><summary>Why these colours</summary><p>{_e(t['rationale'])}</p></details>" if t["rationale"] else ""
        sections.append(
            f'<section class="theme" data-theme="{_e(t["id"])}" style="{_vars(t)}">'
            f'<h2>{_e(t["label"])}{mode_tag}</h2>{why}'
            f'{_sample_ui(t)}<div class="sw-block">{_swatches(t, rep)}</div></section>'
        )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{_e(title)}</title><style>{CSS}</style></head><body>
<header class="tool"><h1>{_e(title)}</h1>
<fieldset><button data-group="view" data-view="both" aria-pressed="true">UI + swatches</button><button data-group="view" data-view="ui" aria-pressed="false">UI</button><button data-group="view" data-view="swatches" aria-pressed="false">Swatches</button></fieldset>
<fieldset><button data-group="layout" data-layout="grid" aria-pressed="true">Side by side</button><button data-group="layout" data-layout="single" aria-pressed="false">One at a time</button>
<button id="prev" aria-label="Previous theme">&larr;</button><span id="which"></span><button id="next" aria-label="Next theme">&rarr;</button></fieldset>
<fieldset><button id="contrast" aria-pressed="false">Show contrast</button></fieldset>
</header>
<main id="themes">{"".join(sections)}</main>
<script>{JS}</script></body></html>"""


ROLE_VAR = re.compile(r"var\(\s*--(" + "|".join(sorted(REQUIRED_ROLES + OPTIONAL_ROLES, key=len, reverse=True)) + r")\s*[,)]")


def preview_page(themes: list[dict], page: str, page_dir: str, title: str) -> str:
    """Render the user's own page once per theme. The page must read colours from
    role-named CSS variables (var(--primary), var(--surface), ...); each frame overrides
    them. Frames are sandboxed with scripts off."""
    used = sorted(set(ROLE_VAR.findall(page)))
    if not used:
        raise PaletteError("--page: the page uses no role-named CSS variables such as var(--primary) or "
                           "var(--surface); rewrite its colours as role variables first (see palette-format.md)")
    base = Path(page_dir).resolve().as_uri() + "/"
    frames = []
    for t in themes:
        rep_ = check_theme(t)
        override = ":root{" + "".join(f"--{k}:{v['hex']} !important;" for k, v in t["colors"].items()
                                      if not k.startswith("extra:")) + "}"
        head = f'<base href="{_e(base)}">'
        doc = page.replace("<head>", "<head>" + head, 1) if "<head>" in page else head + page
        doc = doc.replace("</head>", f"<style>{override}</style></head>", 1) if "</head>" in doc \
            else doc + f"<style>{override}</style>"
        frames.append(
            f'<section class="theme" data-theme="{_e(t["id"])}" style="{_vars(t)}"><h2>{_e(t["label"])}</h2>'
            f'<iframe class="page" sandbox="" title="{_e(t["label"])}" srcdoc="{_e(doc)}"></iframe>'
            f'<div class="sw-block">{_swatches(t, rep_)}</div></section>')
    unused = sorted(set(REQUIRED_ROLES) - set(used))
    note = f'<p class="note">Roles this page does not use: {_e(", ".join(unused))}</p>' if unused else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>{_e(title)}</title><style>{CSS}
iframe.page{{width:100%;height:70vh;border:1px solid #8884;border-radius:8px;background:#fff}}
.note{{font:13px system-ui;opacity:.75;margin:0 16px}}</style></head><body class="view-ui">
<header class="tool"><h1>{_e(title)}</h1>
<fieldset><button data-group="view" data-view="ui" aria-pressed="true">Page</button><button data-group="view" data-view="both" aria-pressed="false">Page + swatches</button><button data-group="view" data-view="swatches" aria-pressed="false">Swatches</button></fieldset>
<fieldset><button data-group="layout" data-layout="grid" aria-pressed="true">Side by side</button><button data-group="layout" data-layout="single" aria-pressed="false">One at a time</button>
<button id="prev" aria-label="Previous theme">&larr;</button><span id="which"></span><button id="next" aria-label="Next theme">&rarr;</button></fieldset>
<fieldset><button id="contrast" aria-pressed="false">Show contrast</button></fieldset>
</header>{note}
<main id="themes">{"".join(frames)}</main>
<script>{JS}</script></body></html>"""


# --- CLI ---------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="palette.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("convert"); p.add_argument("colors", nargs="+")
    p = sub.add_parser("scale"); p.add_argument("color"); p.add_argument("--steps")
    p = sub.add_parser("check"); p.add_argument("files", nargs="+")
    p = sub.add_parser("build")
    p.add_argument("--primary", required=True); p.add_argument("--tertiary", required=True)
    for opt in ("secondary", "error", "success", "warning"):
        p.add_argument(f"--{opt}")
    p.add_argument("--neutral-hue", type=float)
    p.add_argument("--keep", default="",
                   help="comma list of source roles used exactly in the light theme (e.g. primary for a brand colour)")
    p.add_argument("--dark-primary", help="exact primary for the dark theme; the source primary becomes its deep container")
    p.add_argument("--surface-chroma", type=float, default=0.008,
                   help="OKLCH chroma of surfaces, tinted to the neutral hue (0.008 near-neutral; 0.03-0.06 rich)")
    p.add_argument("--modes", default="light,dark", help="light, dark or light,dark")
    p.add_argument("--id", required=True); p.add_argument("--label", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("preview"); p.add_argument("files", nargs="+"); p.add_argument("--out", required=True)
    p.add_argument("--title", default="Colour preview")
    p.add_argument("--page", help="render this HTML page (colours as role CSS variables) once per theme")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "convert":
            out = []
            for col in a.colors:
                rgb = cl.parse(col)
                out.append({"input": col, "hex": cl.to_hex(rgb), "oklch": cl.format_oklch(cl.srgb_to_oklch(rgb)),
                            "contrast_vs_white": int(cl.wcag_ratio(rgb, (1, 1, 1)) * 100) / 100,
                            "contrast_vs_black": int(cl.wcag_ratio(rgb, (0, 0, 0)) * 100) / 100})
            print(json.dumps(out, indent=2))
        elif a.cmd == "scale":
            steps = tuple(float(x) for x in a.steps.split(",")) if a.steps else DEFAULT_STEPS
            print(json.dumps(scale(a.color, steps), indent=2))
        elif a.cmd == "check":
            print(json.dumps([check_theme(t) for t in load(a.files)], indent=2))
        elif a.cmd == "build":
            sources = {"primary": a.primary, "tertiary": a.tertiary}
            for opt in ("secondary", "error", "success", "warning"):
                if getattr(a, opt):
                    sources[opt] = getattr(a, opt)
            if a.neutral_hue is not None:
                sources["neutral_hue"] = a.neutral_hue
            if a.dark_primary:
                sources["dark_primary"] = a.dark_primary
            if not 0 <= a.surface_chroma <= 0.12:
                raise PaletteError(f"--surface-chroma {a.surface_chroma}: expected 0 to 0.12")
            modes = tuple(m.strip() for m in a.modes.split(",") if m.strip())
            built = build(sources, a.id, a.label, tuple(r for r in a.keep.split(",") if r),
                          surface_chroma=a.surface_chroma, modes=modes)
            Path(a.out).write_text(json.dumps(built, indent=2), encoding="utf-8")
            print(a.out)
        elif a.page:
            page = Path(a.page)
            html_out = preview_page(load(a.files), page.read_text(encoding="utf-8"), str(page.parent), a.title)
            Path(a.out).write_text(html_out, encoding="utf-8")
            print(a.out)
        else:
            Path(a.out).write_text(preview(load(a.files), a.title), encoding="utf-8")
            print(a.out)
    except (PaletteError, cl.ColorError, ValueError) as e:
        die(str(e))
    return 0


if __name__ == "__main__":
    sys.exit(main())
