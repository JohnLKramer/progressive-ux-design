# Evaluate

Judge the colour of a built page or an existing palette against `color-rules.md`. Findings come first; fixes wait for the user.

## Input

A built page (HTML) or a palette file, plus the brand attributes and audience when the user has them. Without attributes, judge every row except CA9 and say so.

## Procedure

1. **Measure.** For a page: `python3 <skill-dir>/scripts/page_colors.py --html <page> --screenshot <dir>/page.png --grey-screenshot <dir>/grey.png > <dir>/colors.json`, then view both PNGs. For a palette file: `python3 -I <skill-dir>/scripts/palette.py check <file> > <dir>/check.json; echo "exit=$?"; jq '[.[] | {id, mode, failing: [.contrast[] | select(.pass | not)], facts}]' <dir>/check.json` (the full per-role dump stays in `check.json`; read a role from it with `jq` only when a finding needs it). Write working files beside the user's output, not in the skill.
2. **Look and feel.** Walk CA1–CA11. Use the measures: the greyscale shot for CA1; hue families among the page's non-neutral colours (C ≥ 0.04 in `colors[].oklch`) for CA3; the OKLCH L of sibling surfaces, badges and tags for CA5 (run `palette.py convert` on any colour you need in OKLCH).
3. **Accessibility.** Walk CX1–CX4 over the entries that miss, read with `jq '{text: [.text[] | select(.ratio < .needs)], fills: [.fills[] | select((.fill_vs_around // 3) < 3 or (.border_vs_around // 3) < 3)], focus: [.focus[] | select(.indicator == false)]}' <dir>/colors.json`; do not read `colors.json` whole. For each miss, check the row's exemptions first: a disabled control, a logotype or pure decoration is reported `Exempt (<reason>)`.
4. **Fix directions.** When any fix needs new colours, build two directions from the page's own main hue with `palette.py build` (keep the brand colour when it passes; otherwise keep its hue and say why), apply the fixes your findings call for by editing the JSON, run `check` until every pairing passes, and render both with `palette.py preview --page` on a copy of the user's page whose colours are rewritten as role variables (fall back to the sample UI only if the page can't be rewritten, and say why). They are proposals; nothing on the page changes.
5. Rank findings High, then Medium, then Low, in row order within a level. Merge repeats of one row into one finding and name where it repeats.

## Reply shape

1. **Look**: one sentence: the page's colour impression against the brand attributes, and the biggest reason it falls short.
2. **Keep**: up to three things the colour does well, one line each.
3. `## Look and feel`

   | # | Sev | Rule | Where | Observed | Fix |
   |---|---|---|---|---|---|

   Observed is a measured fact (`3 card fills, OKLCH L 0.96 / 0.85 / 0.95`). Fix is the end state; a new colour is named with its source and ends `proposed`.
4. `## Accessibility (WCAG 2.2)`

   | # | SC | Where | Pair | Measured | Needs | Result |
   |---|---|---|---|---|---|---|

   Result is `Fail` or `Exempt (<reason>)`. Close with one line: `APCA Lc values are in colors.json for reference; WCAG 2.2 is the standard.`
5. **Fix directions**: one line per direction (name, idea, source colour), then the preview's absolute path.
6. The offer: which findings to fix (all, a numbered subset, or none), and which direction's colours to use. Stop.

A page that breaks no row gets the Look line and `No findings.`

## After the user chooses

Edit only the chosen findings, using only colours the user approved by value. Re-run `page_colors.py` and report the changed ratios, and show before and after screenshots.
