# Installation — end to end

This gets you from a clean Windows machine to reading/driving a Java Swing app.

## 1. Prerequisites

| Item | Notes |
|------|-------|
| **Windows 10/11** | The Java Access Bridge is Windows-only. |
| **JDK 17+ (21 recommended)** | Microsoft Build of OpenJDK or any OpenJDK. Set `JAVA_HOME` and put `%JAVA_HOME%\bin` on `PATH`. The JDK ships both `jabswitch.exe` and `WindowsAccessBridge-64.dll`. |
| **Python 3.10+** | For `swing_tester` + `pyjab`. |

Verify Java:

```powershell
java -version
echo $env:JAVA_HOME      # must be set, e.g. C:\Program Files\Microsoft\jdk-21.0.8.9-hotspot
```

If `JAVA_HOME` is unset:

```powershell
setx JAVA_HOME "C:\Program Files\Microsoft\jdk-21.0.8.9-hotspot"
# open a new terminal afterwards
```

## 2. Install the tester + pyjab

```powershell
git clone <this repo>            # or copy it locally for now
cd swing-jab-tester
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .                 # installs swing_tester, pyjab, and the `swing-tester` CLI
```

`pyjab` is **GPLv2** and Windows-only; it pulls in `pywin32` + `comtypes`.

## 3. Enable the Java Access Bridge (once per machine)

```powershell
jabswitch -enable
```

This writes `assistive_technologies=com.sun.java.accessibility.AccessBridge` into
`%USERPROFILE%\.accessibility.properties`. **You must restart the Java app afterwards** — the JRE
reads this flag only at startup.

> `jabswitch -enable` alone is **not** enough for *UI Automation* tools to see Swing — but it **is**
> enough for `pyjab` (a JAB-native client), which is what this library uses.

## 4. The bridge DLL — usually nothing to do

`pyjab` needs `WindowsAccessBridge-64.dll`. Its built-in default looks under `%JAVA_HOME%\jre\bin`,
a layout **modern JDKs (9+) don't have**, so this library locates the DLL itself
(`find_bridge_dll()` checks `System32` / `SysWOW64` and `%JAVA_HOME%\bin`) and hands `pyjab` an
explicit path. Because `pyjab` loads it via `ctypes`, **you do not need to copy the DLL into
`C:\Windows\System32` and you do not need admin rights.**

If `swing-tester doctor` reports the DLL as not found, confirm `JAVA_HOME` is set and that
`%JAVA_HOME%\bin\WindowsAccessBridge-64.dll` exists.

## 5. Verify

```powershell
swing-tester doctor
```

Expected:

```
pyjab present: True
bridge DLL:    C:\...\jdk-21...\bin\WindowsAccessBridge-64.dll   (or C:\WINDOWS\System32\...)
JAVA_HOME:     C:\Program Files\Microsoft\jdk-21.0.8.9-hotspot
OK. Enable the Access Bridge once per machine with: jabswitch -enable
```

Then, with a Java Swing app running:

```powershell
swing-tester tree --title "Your App Window Title"
```

If you see a tree of `role "name"` lines, you're done. If it says *"no java window found by title …"*,
re-read [PATCHING.md](PATCHING.md) — the usual cause is a non‑glob‑safe title.

## Troubleshooting quick table

| Symptom | Cause | Fix |
|---------|-------|-----|
| `pyjab is not installed` | dep missing | `pip install pyjab` |
| `WindowsAccessBridge DLL not found` | `JAVA_HOME` unset | set `JAVA_HOME`; ensure JDK has `bin\WindowsAccessBridge-64.dll` |
| `no java window found by title 'X'` after 15s | title has `[ ] * ?`, or JAB not enabled, or app not restarted | make the title glob-safe; `jabswitch -enable` + restart the app |
| tree shows only `TitleBar`/`Minimize`/… | you're reading via UIA, not JAB | use `swing_tester` (JAB), not pywinauto |
