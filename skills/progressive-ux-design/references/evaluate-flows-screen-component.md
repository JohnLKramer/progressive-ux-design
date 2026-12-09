# Evaluating screen and component docs

Screen docs (`kind: screen`):

| Lens | Screen doc |
|---|---|
| **Ambiguity** | An element or state that reads two ways |
| **Consistency** | Callouts vs Elements, `In states` vs States rows, Actions vs Exits; every parameter used is in the parameters table; a `wireframe:` path that does not resolve; for an `.html` wireframe (search it for `data-el=`, never read it whole): a `data-el` with no Elements row, an Elements row with no `data-el` (unless `not drawn`), a duplicate `data-el`, an `id="El#"` used as the binding, a `data-action` or `data-exit` value not in the Actions or Exits tables |
| **Completeness** | Required states (default, loading, empty, error) present or `n/a, because ...`; every element appears in at least one state; every action has a trigger and a local result; every Exit declared |

Component docs (`kind: component`):

| Lens | Component doc |
|---|---|
| **Ambiguity** | An element or action that reads two ways |
| **Consistency** | Callouts vs Elements (for `.html`, `data-el` vs Elements, `data-action` and `data-exit` vs Actions and Exits), every parameter used is in the parameters table; a `used_by` or action citing another component (nesting is out of scope) |
| **Completeness** | Every action has a trigger and a local result; every Exit declared; no state rows (screens own states) |

Cross-doc checks when a screen and a component are both given. Each failure is a cross-doc conflict in the summary:
- Every component id in a screen's `components` or Elements `component:` rows resolves to a supplied component doc; an id whose doc is not supplied is not checked.
- Every `<component-id>.A<n>` a screen cites exists on that component.
- Every component Exit appears in the screen's Exits table with `Reached from` naming the cited action, and no screen Exit names a component action that doesn't exist.
- The screen does not redefine a component's element or action (its own copy of the header's elements, or a screen row that contradicts the component's `Local result` without being marked as an override).
- A component's `used_by` is compared only against the supplied screens, with the same safe rule as screens: add citing screens, never remove entries for unsupplied ones; a mismatch is a small correction (screens win).
