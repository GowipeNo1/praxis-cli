"""Import every non-test module under surfaces.cli and fail loudly on error.

Exists because `python -m compileall` does NOT catch this class of bug:
compileall only parses/compiles source, it never executes a module, so an
annotation-time NameError (e.g. a missing `from typing import Any`) is
invisible to it on every Python version. Only an actual import — which
evaluates function/class annotations at def-time on pre-3.14 Python (PEP 649
lazy annotations landed in 3.14) — reproduces the real crash. Walking every
module (not just the ones pytest happens to import via test coverage)
guarantees no module is silently skipped.
"""
import importlib
import pkgutil
import sys

import surfaces.cli as pkg


def main() -> int:
    errors = []
    for mod in pkgutil.walk_packages(pkg.__path__, prefix="surfaces.cli."):
        if ".tests" in mod.name.split("."):
            continue
        try:
            importlib.import_module(mod.name)
        except Exception as exc:  # noqa: BLE001 - report every failure, not just the first
            errors.append((mod.name, repr(exc)))

    if errors:
        for name, err in errors:
            print(f"IMPORT FAIL: {name}: {err}", file=sys.stderr)
        print(f"\n{len(errors)} module(s) failed to import.", file=sys.stderr)
        return 1

    print("OK: imported all non-test modules cleanly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
