"""Tests for ManifestStore — Sprint 33."""
import json
import pytest
from pathlib import Path
from unittest.mock import patch

from surfaces.cli.runtime.contracts.file_contract import FileContract
from surfaces.cli.runtime.contracts.scan_manifest_contract import ScanManifestContract
from surfaces.cli.runtime.scanner.manifest import ManifestStore
from surfaces.cli.core.errors import ManifestError


def make_manifest(repo: str = "backend", n_files: int = 2) -> ScanManifestContract:
    files = [
        FileContract(
            path=f"src/file{i}.py",
            language="python",
            sha256="a" * 64,
            size=100 + i,
            modified_at="2026-07-19T00:00:00+00:00",
            ignored=False,
        )
        for i in range(n_files)
    ]
    return ScanManifestContract(
        repository=repo,
        scan_version="1.0",
        generated_at="2026-07-19T00:00:00+00:00",
        files=files,
        total_files=n_files,
        total_size=sum(f.size for f in files),
        languages={"python": n_files},
    )


class TestManifestStore:
    def test_save_and_load(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        m = make_manifest("myrepo")
        store.save(m)
        loaded = store.load("myrepo")
        assert loaded.repository == "myrepo"
        assert loaded.total_files == 2

    def test_exists_true_after_save(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        store.save(make_manifest("alpha"))
        assert store.exists("alpha")

    def test_exists_false_before_save(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        assert not store.exists("beta")

    def test_manifest_dir_created_on_save(self, tmp_path):
        scanner_dir = tmp_path / "does" / "not" / "exist"
        store = ManifestStore(scanner_dir)
        store.save(make_manifest("repo"))
        assert scanner_dir.exists()

    def test_manifest_filename_is_lowercased(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        store.save(make_manifest("MyRepo"))
        assert (tmp_path / "scanner" / "myrepo.json").exists()

    def test_load_missing_raises(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        with pytest.raises(ManifestError, match="No manifest found"):
            store.load("ghost")

    def test_corrupted_manifest_raises(self, tmp_path):
        scanner_dir = tmp_path / "scanner"
        scanner_dir.mkdir()
        (scanner_dir / "broken.json").write_text("not valid json{{{", encoding="utf-8")
        store = ManifestStore(scanner_dir)
        with pytest.raises(ManifestError, match="Corrupted"):
            store.load("broken")

    def test_delete_removes_file(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        store.save(make_manifest("to_delete"))
        store.delete("to_delete")
        assert not store.exists("to_delete")

    def test_delete_nonexistent_does_not_raise(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        store.delete("ghost")  # Should not raise

    def test_save_overwrites_existing(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        store.save(make_manifest("repo", n_files=2))
        store.save(make_manifest("repo", n_files=5))
        assert store.load("repo").total_files == 5

    def test_files_round_trip(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        m = make_manifest("roundtrip")
        store.save(m)
        loaded = store.load("roundtrip")
        assert len(loaded.files) == 2
        assert loaded.files[0].path == "src/file0.py"
        assert loaded.files[0].language == "python"

    def test_future_extension_fields_preserved(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        m = make_manifest("ext")
        m.files[0].chunks = 42
        m.files[0].parser = "tree-sitter"
        store.save(m)
        loaded = store.load("ext")
        assert loaded.files[0].chunks == 42
        assert loaded.files[0].parser == "tree-sitter"

    def test_language_counts_preserved(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        m = make_manifest("langs")
        m.languages = {"python": 3, "typescript": 2}
        store.save(m)
        loaded = store.load("langs")
        assert loaded.languages["python"] == 3
        assert loaded.languages["typescript"] == 2

    def test_write_failure_raises(self, tmp_path):
        store = ManifestStore(tmp_path / "scanner")
        with patch("builtins.open", side_effect=IOError("disk full")):
            with pytest.raises(ManifestError):
                store.save(make_manifest("fail"))

    def test_read_failure_raises(self, tmp_path):
        scanner_dir = tmp_path / "scanner"
        scanner_dir.mkdir()
        (scanner_dir / "repo.json").write_text("{}", encoding="utf-8")
        store = ManifestStore(scanner_dir)
        with patch("builtins.open", side_effect=IOError("perm denied")):
            with pytest.raises(ManifestError):
                store.load("repo")


class TestFileContractRoundTrip:
    def test_to_from_dict(self):
        fc = FileContract(
            path="src/main.py", language="python", sha256="abc123",
            size=1024, modified_at="2026-01-01T00:00:00+00:00", ignored=False,
        )
        assert FileContract.from_dict(fc.to_dict()) == fc

    def test_future_fields_roundtrip(self):
        fc = FileContract(
            path="a.py", language="python", sha256="x" * 64,
            size=10, modified_at="2026-01-01", ignored=False,
            parser="tree-sitter", chunks=5,
        )
        assert FileContract.from_dict(fc.to_dict()).chunks == 5
        assert FileContract.from_dict(fc.to_dict()).parser == "tree-sitter"


class TestScanManifestContractRoundTrip:
    def test_to_from_dict(self):
        m = make_manifest("test")
        rebuilt = ScanManifestContract.from_dict(m.to_dict())
        assert rebuilt.repository == "test"
        assert len(rebuilt.files) == 2
