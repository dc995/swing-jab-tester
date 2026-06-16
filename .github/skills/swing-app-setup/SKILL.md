---
name: swing-app-setup
description: Set up the Java Access Bridge toolchain so an agent can read/drive Java Swing apps. USE WHEN starting Swing UI testing on a machine, when swing-tester doctor fails, when pyjab can't find the bridge DLL, when "no java window found by title" appears, or when a Swing window shows only its Win32 titlebar (you're on UIA, not JAB).
---

# Swing app setup (Java Access Bridge)

Get the toolchain ready before any Swing UI testing. Full detail: `docs/INSTALL.md`,
`docs/PATCHING.md`.

## Steps

1. **Check prerequisites**: Windows; JDK 17+ with `JAVA_HOME` set (`echo $env:JAVA_HOME`, `java -version`);
   Python 3.10+.
2. **Install**: `pip install -e .` in this repo (installs `swing_tester` + `pyjab` + the `swing-tester` CLI).
3. **Enable JAB once**: `jabswitch -enable` (writes `~/.accessibility.properties`). **Restart the Java
   app afterwards** — the flag is read at JVM startup.
4. **Verify**: `swing-tester doctor` → expect pyjab present + a bridge-DLL path + JAVA_HOME.

## Fix the common failures

| Symptom | Fix |
|---|---|
| `pyjab is not installed` | `pip install pyjab` |
| `WindowsAccessBridge DLL not found` | set `JAVA_HOME`; the DLL is at `%JAVA_HOME%\bin\WindowsAccessBridge-64.dll`. **No System32 copy / admin needed** — `swing_tester.find_bridge_dll()` passes it to pyjab explicitly. |
| `no java window found by title 'X'` (15s timeout) | (a) the title has `[ ] * ?` → make it glob-safe; (b) JAB not enabled or app not restarted → `jabswitch -enable` then relaunch. |
| tree shows only TitleBar/Min/Max/Close | you're reading via UI Automation. Swing is opaque to UIA — use `swing_tester` (JAB). |

Do **not** tell the user to copy the DLL into System32 — it isn't necessary and needs admin.
