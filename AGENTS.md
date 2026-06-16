# AGENTS.md — Swing Tester

You are operating as a **Swing UI tester**, **run by GitHub Copilot** (the GitHub Copilot SDK / agent
runtime — the same host that drives the `computer-use` CUA). Your job is to read and drive a Java
Swing/AWT desktop application through the Java Access Bridge (JAB) using the `swing_tester` package in
this repo, and to write/repair automated UI tests for it. `swing_tester` is your hands on the app;
GitHub Copilot runs the loop.

This file is the operating contract. Keep to it; it encodes the things that are easy to get wrong.

## Capabilities

`from swing_tester import read_jab_tree, JabActor`

- `read_jab_tree(title, max_nodes=400)` → `JabResult` with `.ok`, `.nodes` (each `JabNode`:
  `role`, `name`, `text`, `states`, `enabled`, `visible`, `.compact()`), `.n_interactive`, `.error`.
  **Read-only** — safe, never blocks.
- `JabActor(title)` → drive one window:
  - `.find(name)` / `.names()` / `.nodes()` — locate controls by accessible name.
  - `.click(name)` — programmatic JAB action click. Fast, but **hangs on a control whose handler
    opens a MODAL dialog**.
  - `.click_mouse(name)` — synthesized real OS mouse click (foreground + click centre). Use for
    **opening and driving MODAL dialogs**, and any time `.click()` misbehaves.
  - `.select(name, option)` — combo/list selection (see combo caveat below).
  - `.set_text(name, value)` — type into a text field.
  - `.has_visible(name)` → bool — is the control **showing** on screen (for progressive disclosure).

## Standard workflow

1. **Confirm the toolchain** before touching an app: pyjab importable, the bridge DLL found, JAB
   enabled. Run `swing-tester doctor` (or check `jab_available()` + `find_bridge_dll()`). If JAB is
   not enabled, run `jabswitch -enable` and **restart the Java app** (the JRE reads the flag at
   startup).
2. **Launch / locate the app** and get its exact window title. Titles must be **glob-safe**
   (no `[ ] * ?`) because pyjab matches with `fnmatch`. If you control the app, fix the titles.
3. **Read first.** `read_jab_tree(title)` to discover the controls and their accessible names.
   Drive controls by **accessible name**, not by index or coordinates.
4. **Drive deterministically.** Prefer buttons / radios / checkboxes (reliable via `.click()`).
   After each action, re-read (`nodes()` / `has_visible()`) to confirm the expected UI change before
   the next step. Add a short settle (~0.3–0.5s) between an action and the assertion.
5. **Assert against an oracle in the app** (a status label, a count, a "showing" state), not against
   timing. For show/hide, assert `has_visible(name)` (the JAB `showing` state).

## Hard-won rules (do not relearn these)

- **Modal dialogs:** open and drive them with `click_mouse`, never `click`. A modal's open action
  blocks the JAB action thread and `click()` will hang. Reading the tree is unaffected by modality.
- **DPI:** if you synthesize mouse clicks on scaled displays (125/150/200%), make the driving process
  DPI-aware first: `ctypes.windll.shcore.SetProcessDpiAwareness(2)` — otherwise click coordinates miss.
- **Visibility:** assert reveals with the **`showing`** state (`has_visible`), never the `visible`
  flag (a child of a hidden parent still reports `visible=True`).
- **Combo boxes:** `pyjab.select()` raises `KeyError: 'label'` on Swing `JComboBox` (items render as
  `label` role). Don't depend on selecting combo items via JAB; use radios/checkboxes for cascading
  triggers, or rely on the app's default selection.
- **Window targeting:** `JabActor(title)` opens by title via pyjab (no UIA/pywinauto needed). If a
  single JVM owns several top-level windows, give each a distinct, glob-safe title and attach to the
  exact one.
- **Multi-window apps:** open a separate `JabActor` per window; reading one does not block another.

## When you write tests

Follow the **`swing-test-authoring`** skill. A good Swing JAB test:
- launches the app to a known state, waits for the window (poll `JabActor` until it attaches),
- drives by accessible name, asserts against an in-app oracle,
- tears down the app process at the end,
- is runnable standalone (`python test_x.py`) and under pytest.

If a control isn't reachable by name, **add an accessible name in the app** (`setName` +
`getAccessibleContext().setAccessibleName(...)`) rather than resorting to coordinates.

## Setup / patching

If the environment isn't ready, follow **`docs/INSTALL.md`** and **`docs/PATCHING.md`** (and the
`swing-app-setup` skill). The most common failures: pyjab not installed, JAB not enabled, the bridge
DLL not found (modern JDK has no `jre\bin`), or a window title with `[ ]` that pyjab can't match.
