import json
import time
import urllib.request
from typing import Generator, Optional, Tuple

CURRENT_VERSION = "1.9.0"
GITHUB_RELEASES_URL = "https://api.github.com/repos/GowipeNo1/praxis-cli/releases/latest"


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

        if release_info and "tag_name" in release_info:
            latest_tag = release_info["tag_name"]
            if parse_version(latest_tag) > parse_version(CURRENT_VERSION):
                yield 100
                return (
                    f"Update available! Current: v{CURRENT_VERSION} → Latest: {latest_tag}\n"
                    f"Run 'pip install --upgrade praxis' or 'git pull' to upgrade."
                )

        yield 100
        return f"Praxis is up to date (Version {CURRENT_VERSION})"

    def get_update_notification(self) -> Optional[str]:
        """Quick silent check for update notification banner."""
        release_info = self.fetch_latest_release()
        if release_info and "tag_name" in release_info:
            latest_tag = release_info["tag_name"]
            if parse_version(latest_tag) > parse_version(CURRENT_VERSION):
                return f"💡 A new version of Praxis CLI is available ({latest_tag})! Run 'praxis update' to upgrade."
        return None

