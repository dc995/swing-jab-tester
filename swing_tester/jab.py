"""Java Access Bridge (JAB) native reader + driver — the structured path for Swing/AWT.

Windows UI Automation (and therefore pywinauto / Playwright-for-desktop) **cannot**
see Swing controls even when the Access Bridge is enabled: UIA has no JAB provider,
so an opaque Swing window shows only its native Win32 frame. The real accessibility
tree lives behind the *proprietary* Java Access Bridge API exposed by
``WindowsAccessBridge-<bits>.dll`` and consumed by JAB-native clients (NVDA, JAWS,
Access Bridge Explorer).

This module reads AND drives that tree via the ``pyjab`` package and returns plain
dataclasses. Notably, ``pyjab`` loads the bridge DLL directly with ``ctypes``, so the
JDK ``bin`` copy works **without** the System32 deployment UIA needs (no admin) — see
:func:`find_bridge_dll`.

``pyjab`` is a Windows-only, GPLv2 dependency (``pip install pyjab``). When it's
absent, :func:`jab_available` returns ``False``.
"""

from __future__ import annotations

import logging
import os
import sys
from dataclasses import dataclass, field
from typing import Iterator, Optional

# Swing/AWT roles (role_en_us) that represent actionable content controls, used
# only for a coverage count. Containers (panel, root pane, layered pane, viewport,
# scroll pane, label, …) are intentionally excluded.
INTERACTIVE_ROLES = {
    "push button", "toggle button", "radio button", "check box", "combo box",
    "text", "password text", "menu", "menu item", "list", "list item",
    "table", "tree", "slider", "spinbox", "page tab", "hyperlink",
}


def jab_available() -> bool:
    """True if the optional ``pyjab`` package can be imported."""
    try:
        import pyjab  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return True


def find_bridge_dll() -> str:
    """Locate ``WindowsAccessBridge-<bits>.dll`` for this process's bitness.

    pyjab's built-in default looks under ``%JAVA_HOME%\\jre\\bin`` — a layout
    modern JDKs (9+) don't have — so we search the system dir and ``JAVA_HOME\\bin``
    ourselves and hand pyjab an explicit path.
    """
    bits = 64 if sys.maxsize > 2 ** 32 else 32
    name = f"WindowsAccessBridge-{bits}.dll"
    windir = os.environ.get("WINDIR", r"C:\Windows")
    cands = [os.path.join(windir, "System32" if bits == 64 else "SysWOW64", name)]
    for env in ("JAVA_HOME", "JRE_HOME", "JAB_HOME"):
        base = os.environ.get(env, "")
        if base:
            cands += [
                os.path.join(base, "bin", name),
                os.path.join(base, "jre", "bin", name),
                os.path.join(base, name),
            ]
    return next((c for c in cands if os.path.isfile(c)), "")


@dataclass
class JabNode:
    """One node of the Swing accessibility tree (a simplified JABElement)."""

    role: str = ""
    name: str = ""
    depth: int = 0
    states: list[str] = field(default_factory=list)
    text: Optional[str] = None
    enabled: bool = True
    visible: bool = True

    @property
    def is_interactive(self) -> bool:
        return self.role in INTERACTIVE_ROLES

    def compact(self) -> str:
        """Indented one-line rendering, mirroring ``Element.compact()`` style."""
        flags: list[str] = []
        if not self.enabled:
            flags.append("disabled")
        if not self.visible:
            flags.append("hidden")
        for s in ("checked", "selected", "focused", "expanded", "collapsed"):
            if s in self.states:
                flags.append(s)
        if self.text:
            flags.append(f'text="{self.text[:40]}"')
        flagstr = (" [" + ", ".join(flags) + "]") if flags else ""
        indent = "  " * max(0, self.depth)
        return f'{indent}{self.role or "?"} "{self.name}"{flagstr}'


@dataclass
class JabResult:
    ok: bool = False
    title: str = ""
    pid: int = 0
    bridge_dll: str = ""
    n_nodes: int = 0
    n_interactive: int = 0
    nodes: list[JabNode] = field(default_factory=list)
    error: str = ""


def _safe(getter, default=None):
    try:
        return getter()
    except Exception:  # noqa: BLE001
        return default


def _to_node(el, depth: int) -> JabNode:
    states = _safe(lambda: list(el.states_en_us), []) or []
    return JabNode(
        role=(_safe(lambda: el.role_en_us, "") or "").strip(),
        name=_safe(lambda: el.name, "") or "",
        depth=depth,
        states=states,
        text=_safe(lambda: el.text, None) or None,
        enabled="enabled" in states,
        visible=("visible" in states) or ("showing" in states),
    )


def _iter_children(el) -> Iterator:
    """Yield direct child JABElements (pyjab's generator, with a bridge fallback)."""
    gen = getattr(el, "_generate_childs_from_element", None)
    if gen is not None:
        try:
            yield from gen()
            return
        except Exception:  # noqa: BLE001
            pass
    try:
        from pyjab.jabelement import JABElement
        for i in range(int(_safe(lambda: el.children_count, 0) or 0)):
            acc = el.bridge.getAccessibleChildFromContext(el.vmid, el.accessible_context, i)
            yield JABElement(el.bridge, el.hwnd, el.vmid, acc)
    except Exception:  # noqa: BLE001
        return


def _walk(el, depth: int, out: list[JabNode], max_nodes: int, max_depth: int) -> None:
    out.append(_to_node(el, depth))
    if depth >= max_depth or len(out) >= max_nodes:
        return
    for child in _iter_children(el):
        if len(out) >= max_nodes:
            break
        _walk(child, depth + 1, out, max_nodes, max_depth)
        _safe(lambda: child.release_jabelement())


def read_jab_tree(title: str, max_nodes: int = 400, max_depth: int = 40,
                  timeout: int = 15, quiet: bool = True) -> JabResult:
    """Read the Swing accessibility tree of the window titled ``title`` via JAB.

    Returns a :class:`JabResult`; on any failure ``ok`` is False and ``error``
    explains why (pyjab missing, DLL missing, window not found, JAB disabled).
    Never raises for the expected failure modes.
    """
    res = JabResult(title=title)
    if quiet:
        for name in ("pyjab", "pyjab.jabdriver", "pyjab.jabelement", "pyjab.common"):
            logging.getLogger(name).setLevel(logging.ERROR)

    try:
        from pyjab.jabdriver import JABDriver
    except Exception as exc:  # noqa: BLE001
        res.error = (f"pyjab is not installed ({exc}). It's an optional, Windows-only, "
                     "GPLv2 package — install it with: pip install pyjab")
        return res

    res.bridge_dll = find_bridge_dll()
    if not res.bridge_dll:
        res.error = ("WindowsAccessBridge DLL not found. Install a JDK/JRE and set "
                     "JAVA_HOME (the DLL ships in <JAVA_HOME>\\bin).")
        return res

    try:
        driver = JABDriver(title, bridge_dll=res.bridge_dll, timeout=timeout)
    except Exception as exc:  # noqa: BLE001
        res.error = (f"Could not attach the Access Bridge to a window titled {title!r}: "
                     f"{type(exc).__name__}: {exc}. Confirm the Java app is running and JAB "
                     "is enabled (scout swing --enable) in the JRE that launched it.")
        return res

    res.pid = int(_safe(lambda: int(driver.pid or 0), 0) or 0)
    try:
        root = driver.root_element
        nodes: list[JabNode] = []
        _walk(root, 0, nodes, max_nodes, max_depth)
        res.nodes = nodes
        res.n_nodes = len(nodes)
        res.n_interactive = sum(1 for n in nodes if n.is_interactive)
        res.ok = True
    except Exception as exc:  # noqa: BLE001
        res.error = f"JAB tree walk failed: {type(exc).__name__}: {exc}"
    return res


# --- actions: drive Swing via JAB (not just read) -----------------------------
# read_jab_tree above is read-only. For functional tests we also need to *act*
# on controls. pyjab's JABElement exposes click()/select()/send_text()/clear(),
# so JabActor gives scout write access to a single Swing window.

def open_driver(title: str, timeout: int = 15, quiet: bool = True):
    """Open a pyjab ``JABDriver`` for the window whose title matches ``title``.

    ``title`` is an fnmatch glob (pyjab matches window captions with
    ``fnmatch``), so it must be glob-safe — avoid ``[ ] * ?`` in window titles.
    """
    if quiet:
        for name in ("pyjab", "pyjab.jabdriver", "pyjab.jabelement", "pyjab.common"):
            logging.getLogger(name).setLevel(logging.ERROR)
    from pyjab.jabdriver import JABDriver

    dll = find_bridge_dll()
    if not dll:
        raise RuntimeError("WindowsAccessBridge DLL not found (install a JDK and set JAVA_HOME).")
    return JABDriver(title, bridge_dll=dll, timeout=timeout)


class JabActor:
    """Find and act on the Swing controls of one window through the Access Bridge.

    Locates controls by accessible name and drives them (click / select /
    set text). Pair with :func:`read_jab_tree` for assertions.
    """

    def __init__(self, title: str, timeout: int = 15):
        self.title = title
        self.driver = open_driver(title, timeout=timeout)

    def find(self, name: str, visible: bool = False):
        """Return the first JABElement whose accessible name == ``name``."""
        return self.driver.find_element_by_name(name, visible=visible)

    def click(self, name: str) -> None:
        self.find(name).click()

    def click_mouse(self, name: str) -> None:
        """Click via a synthesized OS mouse event (pyjab ``simulate=True``).

        Required for MODAL dialogs: a modal dialog's open action blocks the JAB
        action thread, so the programmatic :meth:`click` hangs forever; a real
        mouse click does not. pyjab brings the target window to the foreground
        and clicks the element's on-screen centre. Works on modeless controls too.
        """
        self.find(name).click(simulate=True)

    def select(self, name: str, option: str) -> None:
        """Select ``option`` in the combo box / list named ``name``."""
        self.find(name).select(option)

    def set_text(self, name: str, value) -> None:
        el = self.find(name)
        try:
            el.clear()
        except Exception:  # noqa: BLE001
            pass
        el.send_text(str(value))

    def nodes(self, max_nodes: int = 2000, max_depth: int = 60) -> list[JabNode]:
        """Snapshot the window's accessibility tree as JabNodes (fresh each call)."""
        out: list[JabNode] = []
        _walk(self.driver.root_element, 0, out, max_nodes, max_depth)
        return out

    def names(self) -> list[str]:
        return [n.name for n in self.nodes() if n.name]

    def first_name(self, prefix: str) -> str:
        """Accessible name of the first node whose name starts with ``prefix``."""
        for n in self.nodes():
            if n.name.startswith(prefix):
                return n.name
        return ""

    def has_visible(self, name: str) -> bool:
        """True if a node with accessible name == ``name`` is actually on screen.

        Checks the JAB ``showing`` state (component AND all ancestors visible) --
        not ``visible`` (a component's own flag, which stays true even when its
        parent is hidden). This is what reflects progressive-disclosure reveals.
        """
        return any(n.name == name and "showing" in n.states for n in self.nodes())

    def visible_names(self) -> list[str]:
        return [n.name for n in self.nodes() if n.name and "showing" in n.states]
