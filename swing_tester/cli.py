"""Minimal CLI for the Swing tester: inspect and drive a Java window by title.

    swing-tester doctor
    swing-tester tree   --title "My App"
    swing-tester names  --title "My App"
    swing-tester click  --title "My App" --name "OK"        # JAB action click
    swing-tester click  --title "My App" --name "OK" --mouse # real mouse click (modal-safe)

Window titles are matched with fnmatch (glob) by pyjab, so keep them glob-safe:
no '[' ']' '*' '?' in the title you pass (or in the app's frame titles).
"""
from __future__ import annotations

import argparse
import sys

from .jab import JabActor, find_bridge_dll, jab_available, read_jab_tree


def _doctor() -> int:
    print(f"python:        {sys.version.split()[0]} ({sys.executable})")
    print(f"pyjab present: {jab_available()}")
    dll = find_bridge_dll()
    print(f"bridge DLL:    {dll or 'NOT FOUND — install a JDK and set JAVA_HOME (DLL ships in <JAVA_HOME>\\bin)'}")
    import os

    print(f"JAVA_HOME:     {os.environ.get('JAVA_HOME', '(unset)')}")
    if not jab_available():
        print("\nInstall the runtime dep:  pip install pyjab")
        return 1
    if not dll:
        return 1
    print("\nOK. Enable the Access Bridge once per machine with:  jabswitch -enable")
    return 0


def _tree(args) -> int:
    res = read_jab_tree(args.title, max_nodes=args.max_nodes)
    if not res.ok:
        print(f"unavailable: {res.error}", file=sys.stderr)
        return 1
    print(f"# {res.title!r}  (pid={res.pid}, bridge={res.bridge_dll})")
    print(f"# {res.n_interactive} interactive / {res.n_nodes} nodes")
    for node in res.nodes:
        print(node.compact())
    return 0


def _names(args) -> int:
    try:
        actor = JabActor(args.title)
    except Exception as exc:  # noqa: BLE001
        print(f"could not attach to {args.title!r}: {exc}", file=sys.stderr)
        return 1
    for n in actor.names():
        print(n)
    return 0


def _click(args) -> int:
    try:
        actor = JabActor(args.title)
        if args.mouse:
            actor.click_mouse(args.name)
        else:
            actor.click(args.name)
    except Exception as exc:  # noqa: BLE001
        print(f"click failed: {exc}", file=sys.stderr)
        return 1
    print(f"clicked {args.name!r} ({'mouse' if args.mouse else 'JAB action'})")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="swing-tester", description="Read and drive Java Swing apps via the Java Access Bridge.")
    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("doctor", help="Check pyjab + the Access Bridge DLL").set_defaults(func=lambda a: _doctor())

    pt = sub.add_parser("tree", help="Print the accessibility tree of a window")
    pt.add_argument("--title", required=True)
    pt.add_argument("--max-nodes", type=int, default=600)
    pt.set_defaults(func=_tree)

    pn = sub.add_parser("names", help="List accessible names in a window")
    pn.add_argument("--title", required=True)
    pn.set_defaults(func=_names)

    pc = sub.add_parser("click", help="Click a control by accessible name")
    pc.add_argument("--title", required=True)
    pc.add_argument("--name", required=True)
    pc.add_argument("--mouse", action="store_true", help="Use a real OS mouse click (works on modal dialogs)")
    pc.set_defaults(func=_click)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
