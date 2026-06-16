"""Smoke test: attach to a running Java Swing window by title and dump its tree.

Usage:
    python examples/smoke_test.py "Window Title Substring"

Make sure the Java app is running and the Access Bridge is enabled
(`jabswitch -enable`, then restart the app). Keep the title glob-safe
(no '[' ']' '*' '?').
"""
import sys

from swing_tester import read_jab_tree


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    title = sys.argv[1]
    res = read_jab_tree(title, max_nodes=400)
    if not res.ok:
        print(f"FAILED: {res.error}")
        return 1
    print(f"OK: {res.title!r} — {res.n_interactive} interactive / {res.n_nodes} nodes")
    for node in res.nodes[:40]:
        print(node.compact())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
