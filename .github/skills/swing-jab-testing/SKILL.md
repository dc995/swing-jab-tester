---
name: swing-jab-testing
description: Read and drive a running Java Swing/AWT app through the Java Access Bridge using the swing_tester package. USE WHEN you need to click buttons, select options, fill fields, read tables, or verify show/hide on a Swing desktop app, or drive a modal dialog. Assumes the toolchain is set up (see swing-app-setup).
---

# Drive a Swing app via JAB

`from swing_tester import read_jab_tree, JabActor`. Full workflow: `docs/USAGE.md`. Operating contract:
`AGENTS.md`.

## Procedure

1. **Confirm setup** (`swing-tester doctor`). If not ready, use the `swing-app-setup` skill.
2. **Get the exact window title.** It must be **glob-safe** (no `[ ] * ?`) — pyjab matches with `fnmatch`.
3. **Read before acting**: `read_jab_tree(title)` to learn the accessible names. Drive by **name**,
   never by coordinates or index.
4. **Act, then verify**:
   - `JabActor(title).click(name)` — programmatic JAB click (fast). **Do NOT use on a control that
     opens a MODAL dialog — it hangs.**
   - `.click_mouse(name)` — real OS mouse click; use to open and drive **modal** dialogs.
   - `.set_text(name, value)`, `.select(name, option)` (combo caveat below).
   - After each action, re-read and assert (`names()`, `has_visible(name)`), with a ~0.3–0.5s settle.
5. **Assert on an in-app oracle** (a label value, a count, a `showing` state) — not on timing.

## Non-negotiable rules

- **Modal dialogs** → `click_mouse`, not `click`. Reading the tree is fine while modal.
- **Synthesized clicks on scaled displays** → make the process DPI-aware first:
  `ctypes.windll.shcore.SetProcessDpiAwareness(2)`.
- **Show/hide** → assert with `has_visible(name)` (JAB `showing` state), not the `visible` flag.
- **Combo boxes** → `select()` raises `KeyError: 'label'` on Swing `JComboBox`. Use radios/checkboxes/
  buttons for triggers, or rely on the default selection.
- **Tables** → cell values appear as `label` nodes; read them via `names()` / `nodes()`.

If a needed control has no accessible name, fix the **app** (add `setName` + `setAccessibleName`)
rather than clicking blind coordinates. See `docs/PATCHING.md` for the reasons behind each rule.
