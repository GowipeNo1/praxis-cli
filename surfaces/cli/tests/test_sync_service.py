import time
import json
from pathlib import Path
from surfaces.cli.services.sync_service import SyncService
from typer.testing import CliRunner
from surfaces.cli.app import app

runner = CliRunner()

def test_sync_service_auto_push_schedule(tmp_path: Path):
    svc = SyncService(data_dir=tmp_path)
    svc.set_auto_push(enabled=True, interval_hours=1)
    
    # Newly created state should be due (last_push_timestamp = 0.0)
    assert svc.is_auto_push_due() is True

    # Record a push right now
    state = svc.get_state()
    state["last_push_timestamp"] = time.time()
    svc.state_file.write_text(json.dumps(state))

    # Should no longer be due (< 3600 seconds)
    assert svc.is_auto_push_due() is False

def test_push_auto_cli_command():
    result = runner.invoke(app, ["push", "--auto"])
    assert result.exit_code == 0
