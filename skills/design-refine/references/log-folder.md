# Log folder contents

| Path | What |
|---|---|
| `<log>/ledger.json` | The findings ledger. |
| `<iter>/before.png`, `<iter>/after.png` | The page before and after this iteration's fix. |
| `<iter>/ledger-view.json` | The ledger as the review critic sees it, without the fixers' approaches. |
| `<iter>/critique.json` | The critic's review, as ingested. |
| `<iter>/snapshot/` | The gates snapshot, used to check and revert the fix. |
| `<iter>/cross-before.png`, `<iter>/cross-after.png` | The cross style before and after a structural fix. |
| `<log>/final-before.png`, `<log>/final-after.png` | The first before and the last kept after. |
| `<log>/report.md` | The final report. |
