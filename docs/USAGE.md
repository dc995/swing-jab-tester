# Usage

## Read a window's tree

```python
from swing_tester import read_jab_tree

res = read_jab_tree("My Swing App", max_nodes=600)
if not res.ok:
    raise SystemExit(res.error)
print(res.n_interactive, "interactive /", res.n_nodes, "nodes")
for node in res.nodes:
    print(node.compact())     # indented "role \"name\" [flags] text=…"
```

`JabNode` fields: `role`, `name`, `text`, `states` (e.g. `showing`, `enabled`, `selected`,
`checked`), `enabled`, `visible`, `depth`. **Table cell values are exposed as `label` child nodes**,
so you can read a table by walking `names()`.

## Drive a window

```python
from swing_tester import JabActor

app = JabActor("My Swing App")     # attaches by (glob-safe) title

app.click("Sign in as James Smith")   # JAB action click (fast)
app.set_text("Quantity", "100")
app.click("Buy side")
app.click("Place Order")

# read back
names = app.names()                # all accessible names currently in the tree
assert "BUY" in names
```

### Asserting progressive disclosure (show/hide)

```python
assert not app.has_visible("Limit price")     # hidden initially
app.click("Order type Limit")
assert app.has_visible("Limit price")          # revealed (JAB 'showing' state)
```

### Modal dialogs — use `click_mouse`

```python
import ctypes
ctypes.windll.shcore.SetProcessDpiAwareness(2)   # so synth clicks land on scaled displays

desk = JabActor("My Swing App")
desk.click_mouse("Open Settings")                # MODAL — click() would hang, click_mouse won't

dlg = JabActor("Settings")                       # the modal is its own window; reading is fine
dlg.click_mouse("Save")
```

## Wait for a window (it may not be up yet)

```python
import time
from swing_tester import JabActor

def wait_window(title, timeout=25):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            return JabActor(title, timeout=2)
        except Exception as exc:
            last = exc
            time.sleep(0.4)
    raise TimeoutError(f"{title!r} did not appear ({last})")
```

## A minimal end-to-end test (standalone + pytest)

```python
import subprocess, sys, time
from swing_tester import JabActor

def run():
    proc = subprocess.Popen(["java", "-cp", "out", "MyApp"])
    try:
        app = wait_window("My Swing App")
        app.click("Do the thing")
        time.sleep(0.4)
        assert "Done" in app.names()
        print("PASS"); return True
    finally:
        proc.terminate()

def test_my_app():        # pytest entry point
    assert run()

if __name__ == "__main__":
    raise SystemExit(0 if run() else 1)
```

## CLI

```powershell
swing-tester doctor                                   # toolchain check
swing-tester tree   --title "My App"                  # dump the tree
swing-tester names  --title "My App"                  # list accessible names
swing-tester click  --title "My App" --name "OK"           # JAB action click
swing-tester click  --title "My App" --name "OK" --mouse   # real mouse click (modal-safe)
```

See **[PATCHING.md](PATCHING.md)** for the rules that keep this reliable, and the companion
**`swing-jab-tester-sample`** repo for a complete worked example.
