# Palette format

A palette file holds one or more themes. `palette.py` rejects a file with a missing, unknown or half-paired role.

```json
{
  "name": "Kotoba — direction A",
  "themes": [
    {
      "id": "kotoba-a-light",
      "label": "A: brand blue + coral — light",
      "mode": "light",
      "rationale": "Blue does every interactive job; coral is kept to rewards and streaks.",
      "roles": { "surface": "#f7faff", "...": "..." },
      "derivation": { "primary": "source value #0047bb kept as given", "...": "..." },
      "extra": { "brand": "#0047bb" }
    }
  ]
}
```

- `id` is unique across every file passed to one command. `mode` is `light` or `dark`.
- Colours are `#hex`, `rgb()`, `hsl()` or `oklch()`.
- `rationale` shows under the theme in the preview. `derivation` records where each role came from; `build` fills it.
- `extra` holds named colours that are not roles (a brand swatch, an illustration colour); they show as swatches only.

## Roles

Adapted from Material 3's colour roles. "On X" is text and icons on X; a container is a fill and never text.

| Role | Job | Required |
|---|---|---|
| `surface` | Page background | yes |
| `surface-container` | Bars, cards, panels: one lightness step from `surface` | yes |
| `on-surface` | Body text and icons on both surfaces | yes |
| `on-surface-variant` | Secondary text (dates, hints, labels) | yes |
| `outline` | Field borders and other control boundaries | yes |
| `primary` / `on-primary` | Most important action fill and its label; links and focus ring | yes |
| `primary-container` / `on-primary-container` | Standout fill such as a callout or selected item | yes |
| `secondary-container` / `on-secondary-container` | Recessive fill: tonal buttons, chips, selected nav | yes |
| `tertiary` / `on-tertiary` | Occasional accent: badges, highlights | yes |
| `error` / `on-error` | Error text on surface; error fill and its label | yes |
| `success` / `on-success`, `warning` / `on-warning` | Status fills and labels | optional, in pairs |

## Pairings that `check` measures

Text pairings need 4.5:1: `on-surface` on both surfaces, `on-surface-variant` on both surfaces, `primary` on `surface`, every `on-X` on its `X`, `error` on `surface`. Non-text pairings need 3:1: `outline` on `surface`, `primary` on both surfaces (focus ring).

## How `build` places roles

Starting OKLCH lightness, adapted from Material 3's tone assignments (light / dark): surface 0.985 / 0.19, surface-container 0.955 / 0.235, on-surface 0.22 / 0.93, on-surface-variant 0.44 / 0.79, outline 0.58 / 0.62, primary 0.50 / 0.80, primary-container 0.92 / 0.36, secondary-container 0.91 / 0.34, tertiary 0.64 / 0.68 (one band away from primary, so the accent never competes with it at one lightness, CA11), error 0.52 / 0.76, success 0.52 / 0.78, warning 0.80 / 0.80. Neutrals take the primary's hue (or `--neutral-hue`): surfaces at `--surface-chroma` (default 0.008; containers 1.5×), text and outline at 0.015–0.06 scaled with it. Near-white holds little chroma, so when `--surface-chroma` is above 0.012 the light surfaces step down to 0.965 / 0.935 so the tint shows. `--dark-primary` sets the dark theme's primary exactly and moves the source primary to the dark `primary-container` at full chroma. `--modes` picks which themes to build; `secondary-container` takes `--secondary`, or the primary hue at a third of its chroma. Every on-colour is solved in its fill's hue to reach 4.5:1. Edit the JSON afterwards for anything the rules call for, then run `check` again.

## Pages for `preview --page`

The page sets every colour through a role variable: `background: var(--surface)`, `color: var(--on-surface)`, `border-color: var(--outline)`, a button `background: var(--primary); color: var(--on-primary)`. It may give defaults in `:root`; the preview overrides them per theme. Pages are shown in a sandbox with scripts off, so the page must render without JavaScript.
