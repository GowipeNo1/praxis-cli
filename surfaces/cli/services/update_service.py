import json
import time
import urllib.request
from importlib.metadata import version as pkg_version, PackageNotFoundError
from typing import Generator, Optional, Tuple

GITHUB_RELEASES_URL = "https://api.github.com/repos/GowipeNo1/praxis-cli/releases/latest"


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
    def fetch_latest_release(self) -> Optional[dict]:
        """Fetch latest release info from GitHub with short timeout."""
        try:
            req = urllib.request.Request(
                GITHUB_RELEASES_URL,
                headers={"User-Agent": "Praxis-CLI-UpdateChecker/1.0"}
            )
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    data = resp.read().decode("utf-8")
                    return json.loads(data)
        except Exception:
            pass  # Fall back gracefully if offline or no releases yet
        return None

    def check_for_updates(self) -> Generator[int, None, str]:
        """Check for updates and yield progress percentages, returning final status."""
        for percent in range(0, 70, 10):
            yield percent
            time.sleep(0.005)

        release_info = self.fetch_latest_release()
        yield 90
        time.sleep(0.005)

        cur = current_version()
        if release_info and "tag_name" in release_info:
            latest_tag = release_info["tag_name"]
            if parse_version(latest_tag) > parse_version(cur):
                yield 100
                return (
                    f"Update available! Current: v{cur} → Latest: {latest_tag}\n"
                    f"Re-run your praxis-cli install command with 'pip install --upgrade' to update."
                )

        yield 100
        return f"Praxis is up to date (Version {cur})"

    def get_update_notification(self) -> Optional[str]:
        """Quick silent check for update notification banner."""
        release_info = self.fetch_latest_release()
        if release_info and "tag_name" in release_info:
            latest_tag = release_info["tag_name"]
            if parse_version(latest_tag) > parse_version(current_version()):
                return f"💡 A new version of Praxis CLI is available ({latest_tag})! Run 'praxis update' to upgrade."
        return None

