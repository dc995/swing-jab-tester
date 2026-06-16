---
name: swing-test-authoring
description: Write or repair an automated JAB-driven UI test for a Java Swing app using swing_tester. USE WHEN asked to add a UI test, create an end-to-end Swing test, reproduce a user flow as a test, or fix a flaky/hanging Swing test. Produces a test that runs standalone and under pytest.
---

# Author a Swing JAB test

Build on the `swing-jab-testing` skill. A good test is deterministic, name-driven, and self-managing.

## Shape of a test

1. **Lifecycle**: compile (if needed), kill stale instances, `subprocess.Popen` the app to a known
   state, and **always** terminate it in a `finally`.
2. **Wait for the window**: poll `JabActor(title, timeout=2)` until it attaches (don't assume it's up).
3. **Drive by accessible name**, asserting after each step against an in-app oracle (label/count/`showing`).
4. **Dual entry point**: a `def test_x(): assert run()` for pytest, and
   `if __name__ == "__main__": sys.exit(0 if run() else 1)` for standalone.

## Skeleton

```python
import subprocess, sys, time
from swing_tester import JabActor

TITLE = "My Swing App"   # glob-safe!

def wait_window(title, timeout=25):
    end = time.time() + timeout; last = None
    while time.time() < end:
        try: return JabActor(title, timeout=2)
        except Exception as e: last = e; time.sleep(0.4)
    raise TimeoutError(f"{title!r} not found ({last})")

def run() -> bool:
    proc = subprocess.Popen(["java", "-cp", "out", "MyApp"])
    try:
        app = wait_window(TITLE)
        app.click("Sign in")
        time.sleep(0.4)
        assert app.has_visible("Dashboard")
        # ... drive the flow, assert each step ...
        print("PASS"); return True
    finally:
        proc.terminate()

def test_my_app(): assert run()
if __name__ == "__main__": raise SystemExit(0 if run() else 1)
```

## Choices that prevent flakiness

- **Modal step?** Use `click_mouse` (and `SetProcessDpiAwareness(2)` at the top of the file).
- **Reveal step?** Assert `has_visible(name)` before and after the trigger.
- **Quantity/qty fields?** Reading a spinbox value back is reliable (`node.text`); *setting* it can be
  timing-sensitive — trade the default amount when you can.
- **Combo selection?** Don't depend on `select()` (KeyError on label-combos). Rely on the default.
- **Need a value to assert?** Prefer a single in-app status label (e.g. `"Last: $x   Own: N"`) you can
  parse, over scraping a whole table.

After writing, run it standalone once and confirm it passes; if a control is unreachable by name,
add the accessible name in the **app**, don't hard-code coordinates.
