"""
FileDiscovery — deterministic recursive directory walker.
All results are sorted so identical repository contents always produce
identical ordered output.
"""
from pathlib import Path
from typing import List, Set

from surfaces.cli.runtime.scanner.ignore import IgnoreResolver


class FileDiscovery:
    def walk(self, repo_path: Path, ignore_resolver: IgnoreResolver) -> List[Path]:
        """
        Return a deterministically sorted list of file paths inside *repo_path*
        that pass the ignore filters. Symlinks pointing outside the repository
        root are silently skipped.
        """
        root = repo_path.resolve()
        results: List[Path] = []
        seen: Set[str] = set()
        self._recurse(root, root, ignore_resolver, results, seen)
        return sorted(results)

    def _recurse(
        self,
        root: Path,
        current: Path,
        ignore: IgnoreResolver,
        results: List[Path],
        seen: Set[str],
    ) -> None:
        try:
            entries = sorted(current.iterdir())
        except (PermissionError, OSError):
            return

        for entry in entries:
            effective = entry
            if entry.is_symlink():
                try:
                    resolved = entry.resolve()
                    # Safety: skip symlinks that escape the repo tree
                    if not str(resolved).startswith(str(root)):
                        continue
                    effective = resolved
                except OSError:
                    continue

            canonical = str(effective)
            if canonical in seen:
                continue
            seen.add(canonical)

            if effective.is_dir():
                if not ignore.should_ignore_dir(entry):
                    self._recurse(root, effective, ignore, results, seen)
            elif effective.is_file():
                if not ignore.should_ignore(entry):
                    results.append(effective)
