import pathlib
from surfaces.cli.core.paths import get_praxis_dir, get_config_path, get_log_dir, get_cache_dir, get_workspace_dir

def test_paths():
    praxis_dir = get_praxis_dir()
    assert isinstance(praxis_dir, pathlib.Path)
    assert praxis_dir.name == ".praxis"
    
    config_path = get_config_path()
    assert config_path == praxis_dir / "config.json"
    
    log_dir = get_log_dir()
    assert log_dir == praxis_dir / "logs"
    assert log_dir.exists()
    
    cache_dir = get_cache_dir()
    assert cache_dir == praxis_dir / "cache"
    assert cache_dir.exists()
    
    workspace_dir = get_workspace_dir()
    assert workspace_dir == praxis_dir / "workspace"
    assert workspace_dir.exists()
