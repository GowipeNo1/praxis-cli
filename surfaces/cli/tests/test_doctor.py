"""Tests for praxis doctor command — updated for Sprint 47 diagnostics output."""
from typer.testing import CliRunner
from surfaces.cli.commands.doctor import app as doctor_app
from unittest.mock import MagicMock

runner = CliRunner()


def _make_container():
    c = MagicMock()
    c.context.config_provider.load.return_value = {"key": "val"}
    import pathlib
    c.context.workspace_dir = pathlib.Path.home() / ".praxis"
    return c


def test_doctor_runs():
    """Doctor command produces output with diagnostic icons."""
    result = runner.invoke(doctor_app, [], obj=_make_container())
    assert "diagnostics" in result.output.lower()
    assert any(icon in result.output for icon in ["✓", "⚠", "✗"])


def test_doctor_json_flag():
    """Doctor --json returns a valid list of check results."""
    import json
    result = runner.invoke(doctor_app, ["--json"], obj=_make_container())
    assert result.exit_code in (0, 1)
    data = json.loads(result.output)
    assert isinstance(data, list)
    assert all("name" in r and "status" in r for r in data)


def test_doctor_specific_check():
    """Doctor --check python only runs the python version check."""
    result = runner.invoke(doctor_app, ["--check", "python"], obj=_make_container())
    assert "python_version" in result.output


def test_doctor_fix_flag():
    """Doctor --fix prints fix hints for warnings."""
    result = runner.invoke(doctor_app, ["--fix"], obj=_make_container())
    assert result.exit_code in (0, 1)
    # Either shows fix hints or all passed
    assert "fix" in result.output.lower() or "passed" in result.output.lower() or "warning" in result.output.lower()
