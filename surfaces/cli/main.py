import sys
# Reconfigure streams to support UTF-8 on Windows to prevent UnicodeEncodeError
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

from surfaces.cli.app import app
from surfaces.cli.core.errors import CLIError
from surfaces.cli.core.console import console_ui

def run():
    try:
        app()
    except CLIError as e:
        console_ui.error(str(e))
        sys.exit(e.exit_code)
    except Exception as e:
        console_ui.error(f"An unexpected error occurred: {e}")
        # Log the unexpected traceback
        from surfaces.cli.core.logger import logger
        logger.exception("Unexpected error:")
        sys.exit(1)

if __name__ == "__main__":
    run()
