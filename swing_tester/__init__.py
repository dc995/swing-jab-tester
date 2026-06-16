"""swing-jab-tester — read and drive Java Swing/AWT apps via the Java Access Bridge.

Public API:
    read_jab_tree(title)      -> JabResult  (read-only accessibility tree)
    JabActor(title)           -> find/click/click_mouse/select/set_text/nodes/has_visible
    find_bridge_dll()         -> locate WindowsAccessBridge-<bits>.dll
    jab_available()           -> True if pyjab is importable

See docs/USAGE.md for the workflow and docs/PATCHING.md for the gotchas this
library already works around (glob-safe titles, the showing vs visible state,
the modal-dialog mouse fallback, and the bridge-DLL path).
"""
from .jab import (
    JabActor,
    JabNode,
    JabResult,
    find_bridge_dll,
    jab_available,
    open_driver,
    read_jab_tree,
)

__version__ = "0.1.0"

__all__ = [
    "JabActor",
    "JabNode",
    "JabResult",
    "find_bridge_dll",
    "jab_available",
    "open_driver",
    "read_jab_tree",
]
