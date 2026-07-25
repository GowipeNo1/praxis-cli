import re
import subprocess
import sys
import time
import urllib.request
from importlib.metadata import version as pkg_version, PackageNotFoundError
from typing import Generator, Optional, Tuple

# praxis-cli's distribution host: latest.txt names the current wheel, so the updater
# checks the SAME channel users install from. (Was the GitHub Releases API — a private
# repo with no releases, so it could never actually report an update.)
LATEST_MANIFEST_URL = "https://eldrion.in/dist/latest.txt"
# The PEP 503 index `pip --extra-index-url` resolves against — same host, same channel.
INDEX_URL = "https://eldrion.in/dist/simple/"
_WHEEL_VERSION_RE = re.compile(r"-(\d[^-]*)-py3-", re.IGNORECASE)


def current_version() -> str:
    """The installed praxis-cli version — single source of truth (pyproject/wheel
    metadata), not a hardcoded constant. Returns 'dev' from a source checkout."""
    try:
        return pkg_version("praxis-cli")
    except PackageNotFoundError:
        return "dev"


def parse_version(ver_str: str) -> Tuple[int, ...]:
    """Parse version string into tuple of ints (e.g. 'v1.9.1' -> (1, 9, 1))."""
    cleaned = ver_str.strip().lstrip("vV")
    parts = []
    for p in cleaned.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    return tuple(parts)


class UpdateService:
    def fetch_latest_version(self) -> Optional[str]:
        """Read the published wheel filename from the index manifest and extract its
        version. None on any network/parse failure (offline → treated as up-to-date)."""
        try:
            req = urllib.request.Request(
                LATEST_MANIFEST_URL,
                headers={"User-Agent": "Praxis-CLI-UpdateChecker/1.0"}
            )
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status != 200:
                    return None
                filename = resp.read().decode("utf-8").strip()
        except Exception:
            return None
        m = _WHEEL_VERSION_RE.search(filename)  # praxis_cli-0.1.2-py3-... -> 0.1.2
        return m.group(1) if m else None

    def check_for_updates(self) -> Generator[int, None, str]:
        """Check for updates and yield progress percentages, returning final status."""
        for percent in range(0, 70, 10):
            yield percent
            time.sleep(0.005)

        latest = self.fetch_latest_version()
        yield 90
        time.sleep(0.005)

        cur = current_version()
        if latest and parse_version(latest) > parse_version(cur):
            yield 100
            return (
                f"Update available! Current: v{cur} → Latest: v{latest}\n"
                f"Run 'praxis update' to install it."
            )

        yield 100
        return f"Praxis is up to date (Version {cur})"

    def perform_upgrade(self) -> Tuple[bool, str]:
        """Upgrade praxis-cli in place via pip against the private index, using the SAME
        interpreter that's running us (so it lands where this install lives). Returns
        (ok, last_output_line). The new code takes effect on the next `praxis` invocation."""
        cmd = [
            sys.executable, "-m", "pip", "install", "--upgrade",
            "--extra-index-url", INDEX_URL, "praxis-cli",
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except Exception as e:  # network, pip missing, timeout — report, don't crash
            return False, str(e)
        out = (proc.stdout + proc.stderr).strip()
        last = out.splitlines()[-1] if out else ""
        return proc.returncode == 0, last

    def get_update_notification(self) -> Optional[str]:
        """Quick silent check for update notification banner."""
        latest = self.fetch_latest_version()
        if latest and parse_version(latest) > parse_version(current_version()):
            return f"💡 A new version of Praxis CLI is available (v{latest})! Run 'praxis update' to upgrade."
        return None

