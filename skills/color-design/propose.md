# Propose

Make a new palette and show why it fits. The output is two or three directions the user can compare in a browser, each with light and dark themes.

## Inputs

- **Brand attributes**: three to five words. If the user has none, ask stakeholders to write the attributes they want the brand to have, cluster the similar ones and name each cluster with one word (FJ); use those words.
- **Audience and markets.**
- **Brand colours** as screen values (see the print-colour rule in `SKILL.md`), and any colour that must be kept exactly.
- Whether a dark theme is needed. Build one only if the user asks, or if the product is an app used for long sessions; a menu, store front or landing page gets the mode its brief implies (`build --modes light` or `--modes dark`).
- **The page**, if the user has one: an HTML file to render the directions on.

Ask once, in one message, for whichever of these is missing. Proceed without the optional ones.

## Recipe

1. **Decide the jobs before the hues.** List what colour must do on this product (primary action, links, selection, status, rewards, illustration). Each job maps to a role in `palette-format.md`. Build only what the brief asks for: no new sections, buttons, theme switches or controls.
2. **Choose the dominant hue first (CA11).** One hue family carries the primary and tints the neutrals and surfaces (`build` uses the primary's hue for neutrals; set `--surface-chroma` for how strongly: about 0.008 for product UI, 0.035–0.08 for a rich or moody brief). Then at most one accent, for small areas. A bold brief gets one hue at full strength and strong lightness contrast, not more hues.
3. **Choose directions.** Two or three, each differing in one stated way: dominant hue, accent hue, accent quantity, surface tint or overall chroma. Each direction is a primary source, one tertiary accent, a surface chroma, and the status sources the product needs. Generate accent candidates however you like (a colour wheel, the brand's secondary colours, imagery); select by CA rows, not by the scheme's name.
4. **Build.** For each direction: `palette.py build ... --keep primary` when the brand colour is fixed and passes; otherwise keep its hue and let `build` re-tone it, and say so. If the primary is defined by its darkness (claret, navy) and a dark theme is built, pass `--dark-primary <accent>` so the deep colour stays a container and the light accent takes the primary job (CA10). Edit the JSON for anything the CA rows call for.
5. **Check.** `palette.py check <file> > /tmp/<id>-check.json; echo "exit=$?"` for every file, then `jq '[.[] | {id, mode, failing: [.contrast[] | select(.pass | not)], facts}]' /tmp/<id>-check.json`. Every pairing passes in every theme before a direction is shown. Read `facts` from that output: resolve `status_hue_collisions` (an accent within 25° of error reads as error), `vibrating_pairs`, `same_lightness_hue_clash`, a `neutral_hue_offset_from_main` over 30°, and `secondary_outshines_primary` unless the direction makes that accent the hero.
6. **Write the rationale** into each theme's `rationale`: the job each colour does and the attribute its character serves.
7. **Render** all directions in one page. If the user has a page, render on it: `palette.py preview <files> --page <html>` (its colours must be role-named CSS variables; if they are hard-coded, make a copy that uses `var(--primary)`, `var(--surface)` and so on, and say so). Otherwise use the built-in sample UI.

## Reply shape

1. **Inputs**: one line each: attributes, audience and markets, brand colour source and value.
2. **Directions**

   | Direction | Idea | Leans on | Dominant hue | Accent | Surfaces |
   |---|---|---|---|---|---|

   Leans on: the attribute it serves most. Colours as hex with OKLCH.
3. **Why**, per direction: three to five bullets, each tying a colour to its job and to an attribute through its character (chroma, lightness, warmth, quantity). Note where the brand colour was kept and where it was re-toned (dark theme, contrast).
4. **Hypotheses to test**: meaning claims, one per line, in the `SKILL.md` form, naming the market they apply to.
5. **Accessibility (WCAG 2.2)**: one line saying every pairing passes in every theme, from `check`, plus the rule that status always pairs colour with an icon or word.
6. **Preview**: the absolute path, and how to use it (side by side or one at a time with arrow keys; "Show contrast" reveals ratios).
7. Ask which direction to take forward, or what to mix. Stop.
