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

def test_push_requires_a_gateway_url():
    # push was rewired to the ADR-0006 gateway; the parked GitHub-App --auto
    # sync is gone. With no --remote and no PRAXIS_CLOUD_URL it fails with guidance.
    result = runner.invoke(app, ["push"], env={"PRAXIS_CLOUD_URL": ""})
    assert result.exit_code == 1
    assert "gateway url" in result.output.lower()
