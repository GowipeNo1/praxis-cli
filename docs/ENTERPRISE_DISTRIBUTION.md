# Distribution & Release Guide

How praxis-cli is published, installed, and updated. Praxis is proprietary; releases
are served from a **private PEP 503 index** on our own domain, not public PyPI.

---

## 1. How distribution works

The wheel is hosted on the praxis site (a Vercel deployment) under `/dist`, which is
served as static files ahead of the SPA fallback. There are two install channels off
the same files:

```
                       eldrion.in/dist/           (Vercel static, public path)
                       ├── latest.txt                 → current wheel filename
                       ├── praxis_cli-<ver>-py3-none-any.whl   (direct download)
                       └── simple/                    → PEP 503 index
                           ├── index.html                 (lists packages)
                           └── praxis-cli/index.html       (lists every version)
```

- **PEP 503 index** (`/dist/simple/`) — what `pip --extra-index-url` resolves against.
- **`latest.txt` + direct wheel** — what `install.sh` and `praxis update` read.

Both are plain static files. The site's access gate is client-side only, so the
`/dist` path stays reachable by `pip` and `curl` (the same posture as the installers).

> Note: the index is committed to the site repo, **not** served from a raw Git host —
> `raw.githubusercontent.com` returns 404 for private repos, so that URL never works.

---

## 2. Installing (partner)

```bash
# Via the private index (pip resolves the latest version):
pip install --extra-index-url https://eldrion.in/dist/simple/ praxis-cli

# Or the one-liner installer (reads latest.txt, pip-installs the wheel):
curl -fsSL https://eldrion.in/install.sh | bash
```

The installed command is `praxis` (the distribution is named `praxis-cli`). A partner
needs an approved invite — the index is private-beta and unlisted.

To pin a version: `pip install --extra-index-url https://eldrion.in/dist/simple/ praxis-cli==0.1.2`

---

## 3. Updating

`praxis update` checks the **same channel it was installed from** — it reads
`https://eldrion.in/dist/latest.txt`, parses the version from the wheel filename, and
compares it against the installed version (`importlib.metadata`, single source of
truth). If a newer wheel is published it prints the upgrade command; offline, it
degrades to "up to date".

To upgrade: re-run the install command with `pip install --upgrade`.

---

## 4. Cutting a release (maintainer runbook)

Two repos are involved: **praxis-cli** (builds the wheel + index) and the **site repo**
(serves it). A release is a version bump in the first, mirrored into the second.

### In praxis-cli

```bash
# 1. Bump the single source of version truth.
#    pyproject.toml  ->  version = "0.1.3"

# 2. Build the wheel.
python -m build --wheel

# 3. Regenerate the PEP 503 index. Keep prior wheels in dist/ so the index lists
#    every version (copy them back from dist/simple/praxis-cli/ if dist/ was cleaned).
python scripts/build_private_pypi_index.py

# 4. Gate: suite + honesty grep must be green.
python -m pytest -q

# 5. Commit (dist/simple is tracked; dist/* is otherwise gitignored).
git add -A && git commit -m "release: praxis-cli 0.1.3" && git push
```

### In the site repo (serves eldrion.in)

```bash
# 6. Copy the new wheel + regenerated index into the served tree.
cp <praxis-cli>/dist/praxis_cli-0.1.3-py3-none-any.whl public/dist/
cp -r <praxis-cli>/dist/simple/praxis-cli/. public/dist/simple/praxis-cli/
printf '%s\n' "praxis_cli-0.1.3-py3-none-any.whl" > public/dist/latest.txt

# 7. Commit + push — Vercel auto-deploys.
git add -A && git commit -m "dist: publish praxis-cli 0.1.3" && git push
```

### Verify (after the deploy lands, ~1–2 min)

```bash
curl -s https://eldrion.in/dist/latest.txt          # -> praxis_cli-0.1.3-...whl
python -m venv /tmp/v && /tmp/v/bin/pip install \
  --extra-index-url https://eldrion.in/dist/simple/ praxis-cli
/tmp/v/bin/praxis version                            # -> 0.1.3
```

**Version discipline:** never republish a version with different bytes — bump. `latest.txt`
must always point at the newest wheel, and the index must list it. Because the updater
ships *inside* the CLI, a fix to the update logic only takes effect from the release that
contains it onward.

---

## 5. Notes

- **Version is single-sourced** from package metadata (`importlib.metadata.version`).
  Nothing hardcodes a version string; `praxis version`, the update check, and the wheel
  all read the same value.
- **`dist/simple/` is committed** (the rest of `dist/` is gitignored) so the index is
  reproducible and reviewable.
- **Multi-instance / scale** is out of scope here — this is a single static index. A
  managed registry (or object storage behind the domain) is the later swap, behind the
  same install/update URLs.
