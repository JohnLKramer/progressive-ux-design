"""Measure the colours a rendered page actually uses.

  python3 page_colors.py --html <page.html> [--width 1280] [--screenshot out.png] [--grey-screenshot grey.png]

Run with plain python3 (not -I): it imports Playwright. The page loads with
scripts off and the network blocked. Prints JSON:
  colors  every distinct colour with OKLCH and how often it is used as text/fill/border
  text    each visible text run: selector, sample, fg, effective bg, size, weight,
          large (WCAG large-scale), disabled, WCAG ratio, APCA Lc
  fills   buttons, inputs, badges and other filled or bordered boxes against their
          surroundings (non-text contrast inputs)
  focus   each focusable element: whether focusing it draws any visible indicator
Exit codes: 0 ok, 2 bad input, 3 Playwright missing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import colorlib as cl  # noqa: E402

JS = r"""
() => {
  const cv = document.createElement('canvas').getContext('2d');
  function rgba(css) {
    const m = css.match(/rgba?\(([^)]+)\)/);
    if (m) { const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number);
      return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; }
    cv.fillStyle = '#000'; cv.fillStyle = css; const f = cv.fillStyle;
    if (f.startsWith('#')) return [parseInt(f.slice(1,3),16), parseInt(f.slice(3,5),16), parseInt(f.slice(5,7),16), 1];
    const n = f.match(/rgba?\(([^)]+)\)/); const p = n[1].split(/[ ,]+/).map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  }
  function over(top, bot) { const a = top[3]; return [0,1,2].map(i => top[i]*a + bot[i]*(1-a)).concat([1]); }
  function effBg(el) {
    const stack = []; let image = false;
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') image = true;
      const c = rgba(cs.backgroundColor); if (c[3] > 0) { stack.push(c); if (c[3] >= 1) break; }
    }
    let col = [255,255,255,1];
    for (let i = stack.length - 1; i >= 0; i--) col = over(stack[i], col);
    return {rgb: col.slice(0,3), image};
  }
  function sel(e) {
    let s = e.tagName.toLowerCase();
    if (e.id) s += '#' + e.id;
    if (e.classList.length) s += '.' + [...e.classList].join('.');
    const p = e.parentElement; if (p && p !== document.body) s = sel(p).split(' ').slice(-1)[0] + ' > ' + s;
    return s;
  }
  function visible(e) { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0; }
  const text = [], fills = [], focus = [];
  for (const e of document.body.querySelectorAll('*')) {
    if (!visible(e)) continue;
    const cs = getComputedStyle(e);
    const own = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    if (own) {
      const fg = rgba(cs.color); const bg = effBg(e);
      text.push({selector: sel(e), sample: own.slice(0, 60), fg: over(fg, bg.rgb.concat([1])).slice(0,3),
        bg: bg.rgb, bg_image: bg.image, size_px: parseFloat(cs.fontSize), weight: +cs.fontWeight || 400,
        disabled: e.matches(':disabled') || !!e.closest('[disabled],[aria-disabled=true]')});
    }
    const ownBg = rgba(cs.backgroundColor);
    const bw = parseFloat(cs.borderTopWidth) || 0;
    const interactive = e.matches('button, input, select, textarea, a, [role=button]');
    const small = e.getBoundingClientRect().width < 400;
    if ((ownBg[3] > 0 && small) || (bw > 0 && interactive)) {
      const around = e.parentElement ? effBg(e.parentElement) : {rgb: [255,255,255]};
      fills.push({selector: sel(e), sample: (e.textContent || e.value || '').trim().slice(0, 40),
        fill: ownBg[3] > 0 ? over(ownBg, around.rgb.concat([1])).slice(0,3) : null,
        border: bw > 0 ? rgba(cs.borderTopColor).slice(0,3) : null, border_px: bw,
        around: around.rgb, interactive,
        disabled: e.matches(':disabled') || !!e.closest('[disabled],[aria-disabled=true]'),
        size: [Math.round(e.getBoundingClientRect().width), Math.round(e.getBoundingClientRect().height)]});
    }
  }
  for (const e of document.body.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')) {
    if (!visible(e) || e.disabled) continue;
    const before = getComputedStyle(e); const b = [before.outlineStyle, before.outlineWidth, before.boxShadow, before.borderColor, before.backgroundColor].join('|');
    e.focus({focusVisible: true});
    const a = getComputedStyle(e);
    const shows = (a.outlineStyle !== 'none' && parseFloat(a.outlineWidth) > 0) ||
      [a.outlineStyle, a.outlineWidth, a.boxShadow, a.borderColor, a.backgroundColor].join('|') !== b;
    focus.push({selector: sel(e), sample: (e.textContent || e.value || '').trim().slice(0, 40), indicator: shows,
      outline: a.outlineStyle + ' ' + a.outlineWidth + ' ' + a.outlineColor});
    e.blur();
  }
  return {text, fills, focus};
}
"""


def _hex(rgb255: list[float]) -> str:
    return cl.to_hex(tuple(c / 255.0 for c in rgb255))


def analyse(raw: dict) -> dict:
    usage: dict[str, dict] = {}

    def count(hexv: str, kind: str) -> None:
        u = usage.setdefault(hexv, {"text": 0, "fill": 0, "border": 0})
        u[kind] += 1

    text = []
    for t in raw["text"]:
        fg, bg = _hex(t["fg"]), _hex(t["bg"])
        count(fg, "text")
        large = t["size_px"] >= 24 or (t["size_px"] >= 18.66 and t["weight"] >= 700)
        ratio = cl.wcag_ratio(cl.parse(fg), cl.parse(bg))
        text.append({**{k: t[k] for k in ("selector", "sample", "size_px", "weight", "disabled", "bg_image")},
                     "fg": fg, "bg": bg, "large": large, "ratio": int(ratio * 100) / 100,
                     "needs": 3.0 if large else 4.5, "apca_lc": round(cl.apca_lc(cl.parse(fg), cl.parse(bg)), 1)})
    fills = []
    for f in raw["fills"]:
        around = _hex(f["around"])
        item = {k: f[k] for k in ("selector", "sample", "interactive", "disabled", "size", "border_px")}
        item["around"] = around
        if f["fill"] is not None:
            item["fill"] = _hex(f["fill"])
            count(item["fill"], "fill")
            item["fill_vs_around"] = int(cl.wcag_ratio(cl.parse(item["fill"]), cl.parse(around)) * 100) / 100
        if f["border"] is not None:
            item["border"] = _hex(f["border"])
            count(item["border"], "border")
            item["border_vs_around"] = int(cl.wcag_ratio(cl.parse(item["border"]), cl.parse(around)) * 100) / 100
        fills.append(item)
    colors = []
    for hexv, u in sorted(usage.items(), key=lambda kv: -sum(kv[1].values())):
        colors.append({"hex": hexv, "oklch": cl.format_oklch(cl.srgb_to_oklch(cl.parse(hexv))), "used_as": u})
    return {"colors": colors, "text": text, "fills": fills, "focus": raw["focus"]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="page_colors.py")
    ap.add_argument("--html", required=True)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--screenshot", help="save a full-page PNG of the page")
    ap.add_argument("--grey-screenshot", help="save a full-page greyscale PNG (does the layout work in grey?)")
    a = ap.parse_args(argv)
    page_path = Path(a.html).resolve()
    if not page_path.is_file():
        print(f"page_colors.py: no such file {page_path}", file=sys.stderr)
        return 2
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("page_colors.py: Playwright for Python is not installed", file=sys.stderr)
        return 3
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        ctx = browser.new_context(java_script_enabled=False, viewport={"width": a.width, "height": 900})
        ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file:") else r.abort())
        page = ctx.new_page()
        page.goto(page_path.as_uri())
        # Scripts are off for the page; evaluate still runs in an isolated world.
        if a.screenshot:
            page.screenshot(path=a.screenshot, full_page=True)
        raw = page.evaluate(JS)
        if a.grey_screenshot:
            page.evaluate("document.documentElement.style.filter = 'grayscale(1)'")
            page.screenshot(path=a.grey_screenshot, full_page=True)
        browser.close()
    print(json.dumps(analyse(raw), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
