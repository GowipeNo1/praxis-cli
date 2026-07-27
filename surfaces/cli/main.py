import sys
# Reconfigure streams to support UTF-8 on Windows to prevent UnicodeEncodeError
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from surfaces.cli.app import app
from surfaces.cli.core.errors import CLIError, PraxisError, core_exit_code
from surfaces.cli.core.console import console_ui

def run():
    try:
        app()
    except CLIError as e:
        console_ui.error(str(e))
        sys.exit(e.exit_code)
    except PraxisError as e:
        # The shared core raises framework-free exceptions, so click never sees
        # them. Without this they fell through to the generic handler and a real,
        # actionable message ("re-run praxis build") read as an internal crash.
        console_ui.error(str(e))
        sys.exit(core_exit_code(e))
    except Exception as e:
        # Full traceback goes to the log file (and to the console only under
        # PRAXIS_DEBUG); the user sees one clean line pointing at it.
        from surfaces.cli.core.logger import logger
        from surfaces.cli.core.paths import get_log_dir
        logger.exception("Unexpected error:")
        console_ui.error(f"An unexpected error occurred: {e}")
        console_ui.error(f"Details: {get_log_dir() / 'praxis.log'}  (set PRAXIS_DEBUG=1 for full trace)")
        sys.exit(1)

if __name__ == "__main__":
    run()
