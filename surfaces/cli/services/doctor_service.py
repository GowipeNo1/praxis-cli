import sys
import sqlite3
import shutil
import pathlib
from surfaces.cli.contracts.doctor_contract import DiagnosticCheckContract, DoctorReportContract
from surfaces.cli.core.interfaces import ConfigurationProvider

class DoctorService:
    def __init__(self, config_provider: ConfigurationProvider, praxis_dir: pathlib.Path):
        self._config_provider = config_provider
        self._praxis_dir = praxis_dir

    def run_checks(self) -> DoctorReportContract:
        checks = []
        healthy = True
        
        # 1. Python check
        py_ver = sys.version_info
        if py_ver >= (3, 8):
            checks.append(DiagnosticCheckContract(
                name="Python Version",
                passed=True,
                message=f"{py_ver.major}.{py_ver.minor}.{py_ver.micro}"
            ))
        else:
            checks.append(DiagnosticCheckContract(
                name="Python Version",
                passed=False,
                message=f"{py_ver.major}.{py_ver.minor} is below requirement 3.8"
            ))
            healthy = False
            
        # 2. SQLite check
        try:
            conn = sqlite3.connect(":memory:")
            conn.close()
            checks.append(DiagnosticCheckContract(name="SQLite Available", passed=True, message="SQLite3 loaded successfully"))
        except Exception as e:
            checks.append(DiagnosticCheckContract(name="SQLite Available", passed=False, message=str(e)))
            healthy = False
            
        # 3. Git check
        git_path = shutil.which("git")
        if git_path:
            checks.append(DiagnosticCheckContract(name="Git Installed", passed=True, message=f"Found git at {git_path}"))
        else:
            checks.append(DiagnosticCheckContract(name="Git Installed", passed=True, message="Git not found in path", is_warning=True))
            
        # 4. Workspace check
        try:
            self._praxis_dir.mkdir(parents=True, exist_ok=True)
            test_file = self._praxis_dir / ".doctor_write_test"
            test_file.write_text("write_ok", encoding="utf-8")
            test_file.unlink()
            checks.append(DiagnosticCheckContract(name="Workspace Writable", passed=True, message="Write permissions verified"))
        except Exception as e:
            checks.append(DiagnosticCheckContract(name="Workspace Writable", passed=False, message=str(e)))
            healthy = False
            
        # 5. Configuration check
        try:
            self._config_provider.load()
            checks.append(DiagnosticCheckContract(name="Configuration Loaded", passed=True, message="config.json loads successfully"))
        except Exception as e:
            checks.append(DiagnosticCheckContract(name="Configuration Loaded", passed=False, message=str(e)))
            healthy = False
            
        return DoctorReportContract(checks=checks, healthy=healthy)
