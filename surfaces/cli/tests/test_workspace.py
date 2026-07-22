import json
import pytest
from unittest.mock import patch
from typer.testing import CliRunner
from surfaces.cli.app import app, container
from surfaces.cli.core.config import ConfigRepository
from surfaces.cli.core.workspace import WorkspaceRepository
from surfaces.cli.services.workspace_service import WorkspaceService
from surfaces.cli.core.errors import (
    WorkspaceValidationError,
    WorkspaceAlreadyExistsError,
    WorkspaceNotFoundError,
    WorkspaceActiveError
)

runner = CliRunner()

def test_workspace_service_lifecycle(tmp_path):
    config_file = tmp_path / "config.json"
    workspaces_dir = tmp_path / "workspaces"
    
    config_repo = ConfigRepository(config_path=config_file)
    ws_repo = WorkspaceRepository(workspaces_dir=workspaces_dir)
    service = WorkspaceService(config_repo, ws_repo)
    
    # 1. Create workspace
    contract = service.create_workspace("demo", org="acme-corp")
    assert contract.name == "demo"
    assert contract.id == "demo"
    assert contract.organization == "acme-corp"
    assert ws_repo.exists("demo")
    
    # Verify subdirectories exist
    ws_path = ws_repo.get_workspace_path("demo")
    assert (ws_path / "repositories").exists()
    assert (ws_path / "company_brain").exists()
    assert (ws_path / "workspace.json").exists()
    
    # 2. List workspaces
    assert service.list_workspaces() == ["demo"]
    
    # 3. Switch workspace (fails if not found, succeeds if exists)
    with pytest.raises(WorkspaceNotFoundError):
        service.use_workspace("missing")
        
    service.use_workspace("demo")
    assert service.get_active_workspace() == "demo"
    
    # 4. show details
    details = service.show_workspace("demo")
    assert details.name == "demo"
    assert details.status == "active"
    
    # 5. Delete fails if active
    with pytest.raises(WorkspaceActiveError):
        service.delete_workspace("demo")
        
    # Switch active workspace to another one before deleting
    service.create_workspace("default")
    service.use_workspace("default")
    
    service.delete_workspace("demo")
    assert not ws_repo.exists("demo")
    assert service.list_workspaces() == ["default"]

def test_workspace_name_validations(tmp_path):
    config_repo = ConfigRepository(config_path=tmp_path / "config.json")
    ws_repo = WorkspaceRepository(workspaces_dir=tmp_path / "workspaces")
    service = WorkspaceService(config_repo, ws_repo)
    
    # Too short
    with pytest.raises(WorkspaceValidationError):
        service.validate_name("ab")
        
    # Too long
    with pytest.raises(WorkspaceValidationError):
        service.validate_name("a" * 65)
        
    # Spaces
    with pytest.raises(WorkspaceValidationError):
        service.validate_name("workspace name")
        
    # Special characters
    with pytest.raises(WorkspaceValidationError):
        service.validate_name("work#space")
        
    # Reserved name
    with pytest.raises(WorkspaceValidationError):
        service.validate_name("logs")

def test_workspace_rename(tmp_path):
    config_repo = ConfigRepository(config_path=tmp_path / "config.json")
    ws_repo = WorkspaceRepository(workspaces_dir=tmp_path / "workspaces")
    service = WorkspaceService(config_repo, ws_repo)
    
    service.create_workspace("old")
    service.create_workspace("other")
    service.use_workspace("other") # Set other active
    
    # Rename
    service.rename_workspace("old", "new")
    assert not ws_repo.exists("old")
    assert ws_repo.exists("new")
    assert service.show_workspace("new").name == "new"
    
    # Try duplicate rename
    with pytest.raises(WorkspaceAlreadyExistsError):
        service.rename_workspace("new", "other")
        
    # Try rename active
    with pytest.raises(WorkspaceActiveError):
        service.rename_workspace("other", "brand-new")

def test_workspace_commands(tmp_path):
    # Patch config and workspace repository locations for CliRunner tests
    with patch("surfaces.cli.core.config.get_config_path", return_value=tmp_path / "config.json"):
        with patch("surfaces.cli.core.paths.get_workspaces_dir", return_value=tmp_path / "workspaces"):
            # Ensure container config provider and workspace repo match the patched ones
            container.context.config_path = tmp_path / "config.json"
            container.context.workspace_dir = tmp_path / "workspace"
            
            result = runner.invoke(app, ["workspace", "create", "demo"])
            assert result.exit_code == 0
            assert "Workspace Ready" in result.output
            
            result_list = runner.invoke(app, ["workspace", "list"])
            assert result_list.exit_code == 0
            assert "● demo" in result_list.output
            
            result_show = runner.invoke(app, ["workspace", "show", "demo"])
            assert result_show.exit_code == 0
            assert "Workspace: demo" in result_show.output
            
            # Switch back to default workspace test
            runner.invoke(app, ["workspace", "create", "other"])
            result_use = runner.invoke(app, ["workspace", "use", "demo"])
            assert result_use.exit_code == 0
            assert "Switched active workspace" in result_use.output
            
            # Rename
            result_rename = runner.invoke(app, ["workspace", "rename", "other", "renamed"])
            assert result_rename.exit_code == 0
            assert "successfully renamed" in result_rename.output
            
            # Delete
            result_delete = runner.invoke(app, ["workspace", "delete", "renamed"])
            assert result_delete.exit_code == 0
            assert "safely deleted" in result_delete.output

def test_workspace_errors_and_corruption(tmp_path):
    from surfaces.cli.core.errors import ConfigurationError
    config_repo = ConfigRepository(config_path=tmp_path / "config.json")
    ws_repo = WorkspaceRepository(workspaces_dir=tmp_path / "workspaces")
    service = WorkspaceService(config_repo, ws_repo)
    
    # 1. Test corrupted workspace.json
    service.create_workspace("corrupted")
    ws_path = ws_repo.get_workspace_path("corrupted")
    meta_file = ws_path / "workspace.json"
    meta_file.write_text("invalid-json{", encoding="utf-8")
    
    with pytest.raises(ConfigurationError):
        ws_repo.load_metadata("corrupted")
        
    # 2. Test missing metadata file
    meta_file.unlink()
    with pytest.raises(WorkspaceNotFoundError):
        ws_repo.load_metadata("corrupted")
        
    # 3. Test delete missing workspace
    with pytest.raises(WorkspaceNotFoundError):
        ws_repo.delete("non-existent")
        
    # 4. Test rename missing workspace
    with pytest.raises(WorkspaceNotFoundError):
        ws_repo.rename("non-existent", "target")

    # 5. Test empty/none validations
    with pytest.raises(WorkspaceValidationError):
        service.validate_name("")
    with pytest.raises(WorkspaceValidationError):
        service.validate_name(None)
        
    # 6. Test save metadata failure (e.g. read-only target or invalid character path)
    meta_file.write_text("{}", encoding="utf-8")
    with patch("builtins.open", side_effect=IOError("Permission denied")):
        with pytest.raises(ConfigurationError):
            ws_repo.save_metadata("corrupted", {})
            
        with pytest.raises(ConfigurationError):
            ws_repo.load_metadata("corrupted")
            
    # 7. Test delete folder failure
    service.create_workspace("fail-delete")
    with patch("shutil.rmtree", side_effect=OSError("Access denied")):
        with pytest.raises(ConfigurationError):
            ws_repo.delete("fail-delete")
            
    # 8. Test rename folder failure
    with patch("pathlib.Path.rename", side_effect=OSError("Drive lock")):
        with pytest.raises(ConfigurationError):
            ws_repo.rename("fail-delete", "some-target")
            
    # 9. List when workspaces folder does not exist
    empty_ws_repo = WorkspaceRepository(workspaces_dir=tmp_path / "does-not-exist")
    assert empty_ws_repo.list() == []

def test_workspace_service_missing_branches(tmp_path):
    """Target the 4 uncovered exception branches in workspace_service.py."""
    from surfaces.cli.core.errors import ConfigurationError
    config_repo = ConfigRepository(config_path=tmp_path / "config.json")
    ws_repo = WorkspaceRepository(workspaces_dir=tmp_path / "workspaces")
    service = WorkspaceService(config_repo, ws_repo)

    # Line 44 — WorkspaceAlreadyExistsError in create_workspace
    service.create_workspace("alpha")
    with pytest.raises(WorkspaceAlreadyExistsError):
        service.create_workspace("alpha")

    # Line 69 — WorkspaceNotFoundError in show_workspace
    with pytest.raises(WorkspaceNotFoundError):
        service.show_workspace("ghost")

    # Line 87 — WorkspaceNotFoundError in rename_workspace (old_name missing)
    with pytest.raises(WorkspaceNotFoundError):
        service.rename_workspace("ghost", "target")

    # Line 111 — WorkspaceNotFoundError in delete_workspace
    with pytest.raises(WorkspaceNotFoundError):
        service.delete_workspace("ghost")


def test_workspace_locking_and_immutability(tmp_path, monkeypatch):
    """Verify that users cannot change workspace when locked by env var or org policy."""
    config_repo = ConfigRepository(config_path=tmp_path / "config.json")
    ws_repo = WorkspaceRepository(workspaces_dir=tmp_path / "workspaces")
    service = WorkspaceService(config_repo, ws_repo)

    service.create_workspace("org-default")
    service.create_workspace("org-secondary")

    # When PRAXIS_WORKSPACE env var is set, switching workspace must raise WorkspaceActiveError
    monkeypatch.setenv("PRAXIS_WORKSPACE", "org-default")
    assert service.get_active_workspace() == "org-default"
    assert service.is_workspace_locked() is True

    with pytest.raises(WorkspaceActiveError, match="disabled"):
        service.use_workspace("org-secondary")

    with pytest.raises(WorkspaceActiveError, match="disabled"):
        service.rename_workspace("org-default", "org-renamed")

    with pytest.raises(WorkspaceActiveError, match="disabled"):
        service.delete_workspace("org-secondary")

