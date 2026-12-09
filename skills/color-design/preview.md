# Preview

Show colours the user already has, so they can judge them by eye: as swatches and as the same small UI in each theme.

## Recipe

1. **One theme per option.** Map each given colour to its role (`palette-format.md`) and enter it exactly. Derive every role the user did not give with `palette.py build` from their primary and accent, then overwrite the built roles with the user's values. Record each role's origin in `derivation` (`given` or the build note).
2. **Check** every file: `palette.py check <file> > /tmp/<id>-check.json; echo "exit=$?"`, then `jq '[.[] | {id, mode, failing: [.contrast[] | select(.pass | not)], facts}]' /tmp/<id>-check.json`. Do not change the user's values: failing pairings stay visible in the preview and are reported.
3. **Render** with `palette.py preview`, all options in one page. If the user has a page, add `--page <html>` to show the options on it (its colours must be role variables; see `palette-format.md`).
4. When any given value fails a pairing or breaks a CA row, also build a corrected variant per affected option (same hues, re-toned or with the failing on-colour solved), marked `proposed`, and render the originals and variants together so the user can compare.

## Reply shape

1. **Preview**: the absolute path, and how to use it (side by side or one at a time with arrow keys; "Show contrast" reveals ratios).
2. `## Look and feel`: one line per option naming its character and the CA rows it breaks, if any.
3. `## Accessibility (WCAG 2.2)`

   | Option | Pair | Measured | Needs | Result |
   |---|---|---|---|---|

   Failing and exempt pairings only; close with `Every other pairing passes.`
4. **Variants**: one line per proposed variant and what it changes.
5. Ask which option, or variant, to take forward. Stop.
