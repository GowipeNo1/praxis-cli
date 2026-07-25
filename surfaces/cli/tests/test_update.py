from unittest.mock import patch, MagicMock
from typer.testing import CliRunner
from surfaces.cli.app import app
from surfaces.cli.services.update_service import UpdateService, parse_version

runner = CliRunner()


def test_update_command():
    result = runner.invoke(app, ["update"])
    assert result.exit_code == 0
    assert "Checking for Updates" in result.output
    assert "Praxis is up to date" in result.output or "Update available" in result.output


def test_update_service_up_to_date():
    service = UpdateService()
    generator = service.check_for_updates()
    percents = []
    try:
        for val in generator:
            percents.append(val)
    except StopIteration as e:
        assert "Praxis is up to date" in e.value or "Update available" in e.value
    assert len(percents) > 0


def test_parse_version():
    assert parse_version("v1.9.1") == (1, 9, 1)
    assert parse_version("1.9.0") == (1, 9, 0)
    assert parse_version("v2.0.0") > parse_version("v1.9.0")


def test_update_service_notification():
    service = UpdateService()
    # Pin the installed version so the test isn't coupled to the real package version.
    with patch("surfaces.cli.services.update_service.current_version", return_value="1.9.0"):
        with patch.object(service, "fetch_latest_version", return_value="2.0.0"):
            notice = service.get_update_notification()
            assert notice is not None
            assert "v2.0.0" in notice

        with patch.object(service, "fetch_latest_version", return_value="1.0.0"):
            notice = service.get_update_notification()
            assert notice is None


def test_update_command_displays_available_update():
    # Regression: the command consumed the status generator with a `for` loop, which
    # swallows StopIteration, so it always printed "up to date". It must surface a real
    # "Update available" result. (CliRunner stdin isn't a TTY, so the command shows the
    # install command instead of shelling out to pip — see test_update_installs_with_yes.)
    with patch("surfaces.cli.services.update_service.current_version", return_value="0.1.0"), \
         patch.object(UpdateService, "fetch_latest_version", return_value="9.9.9"):
        result = runner.invoke(app, ["update"])
    assert result.exit_code == 0
    assert "Update available" in result.output and "9.9.9" in result.output


def test_update_installs_with_yes():
    # --yes performs the upgrade: it must actually call perform_upgrade (never a real pip
    # run in tests — perform_upgrade is mocked).
    with patch("surfaces.cli.services.update_service.current_version", return_value="0.1.0"), \
         patch.object(UpdateService, "fetch_latest_version", return_value="9.9.9"), \
         patch.object(UpdateService, "perform_upgrade", return_value=(True, "ok")) as up:
        result = runner.invoke(app, ["update", "--yes"])
    assert result.exit_code == 0
    up.assert_called_once()
    assert "Upgraded to v9.9.9" in result.output


def test_perform_upgrade_invokes_pip():
    service = UpdateService()
    fake = MagicMock(returncode=0, stdout="Successfully installed praxis-cli-9.9.9", stderr="")
    with patch("surfaces.cli.services.update_service.subprocess.run", return_value=fake) as run:
        ok, detail = service.perform_upgrade()
    assert ok is True
    cmd = run.call_args[0][0]
    assert "--upgrade" in cmd and "praxis-cli" in cmd
    assert "https://eldrion.in/dist/simple/" in cmd


def test_perform_upgrade_reports_failure():
    service = UpdateService()
    fake = MagicMock(returncode=1, stdout="", stderr="ERROR: No matching distribution")
    with patch("surfaces.cli.services.update_service.subprocess.run", return_value=fake):
        ok, detail = service.perform_upgrade()
    assert ok is False and "ERROR" in detail

