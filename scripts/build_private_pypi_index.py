"""Private PyPI Repository Index Generator (PEP 503 compliant).

Generates the static `dist/simple/` HTML index for hosting proprietary praxis-cli
releases. The index is committed to the repo and served over HTTPS via GitHub raw
(https://raw.githubusercontent.com/GowipeNo1/praxis-cli/main/dist/simple/), so:

    pip install --extra-index-url \
      https://raw.githubusercontent.com/GowipeNo1/praxis-cli/main/dist/simple/ praxis-cli

Ported from eldrion-cli's generator (donor, read-only) and rebranded. Re-run after
`python -m build` whenever a new wheel is cut, then commit the updated dist/simple/.
"""
from __future__ import annotations

import hashlib
import os
import pathlib

DIST_DIR = pathlib.Path(__file__).parent.parent / "dist"
SIMPLE_DIR = DIST_DIR / "simple"
PACKAGE_NAME = "praxis-cli"  # PEP 503 normalized project name (matches the wheel's Name:)
PACKAGE_DIR = SIMPLE_DIR / PACKAGE_NAME


def compute_sha256(filepath: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def generate_private_index() -> None:
    """Build the PEP 503 static HTML index over every wheel/sdist in dist/."""
    if not DIST_DIR.exists():
        print(f"Error: {DIST_DIR} does not exist. Run `python -m build` first.")
        return

    PACKAGE_DIR.mkdir(parents=True, exist_ok=True)
    files = list(DIST_DIR.glob("*.whl")) + list(DIST_DIR.glob("*.tar.gz"))
    if not files:
        print("No build artifacts in dist/. Run `python -m build` first.")
        return

    package_links = []
    for f in files:
        sha256_hash = compute_sha256(f)
        target_file = PACKAGE_DIR / f.name
        if f.resolve() != target_file.resolve():
            import shutil
            shutil.copy(f, target_file)
        package_links.append(
            f'    <a href="{f.name}#sha256={sha256_hash}">{f.name}</a><br/>')

    # dist/simple/praxis-cli/index.html — the package detail page pip reads.
    (PACKAGE_DIR / "index.html").write_text(
        "<!DOCTYPE html>\n<html>\n  <head>\n"
        f"    <title>Links for {PACKAGE_NAME}</title>\n"
        '    <meta name="pypi:repository-version" content="1.0">\n'
        f"  </head>\n  <body>\n    <h1>Links for {PACKAGE_NAME}</h1>\n"
        f"{chr(10).join(package_links)}\n  </body>\n</html>\n",
        encoding="utf-8")

    # dist/simple/index.html — the repository root listing.
    (SIMPLE_DIR / "index.html").write_text(
        "<!DOCTYPE html>\n<html>\n  <head>\n"
        "    <title>Praxis Private PyPI Repository</title>\n"
        "  </head>\n  <body>\n    <h1>Praxis Private PyPI Repository</h1>\n"
        f'    <a href="{PACKAGE_NAME}/">{PACKAGE_NAME}</a><br/>\n  </body>\n</html>\n',
        encoding="utf-8")

    print(f"Generated PEP 503 index at: {SIMPLE_DIR}")
    for f in files:
        print(f"  - {f.name}")


if __name__ == "__main__":
    generate_private_index()
