import logging
import os
from surfaces.cli.core.paths import get_log_dir

logger = logging.getLogger("praxis")

def setup_logger(level: str = "INFO"):
    """Set up structured logger writing to ~/.praxis/logs/praxis.log."""
    log_dir = get_log_dir()
    log_file = log_dir / "praxis.log"
    
    # Map level string to logger int level
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(numeric_level)
    
    # Avoid duplicate handlers
    if not logger.handlers:
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s'
        )
        
        # File handler — the full traceback always lands here, never on the user's screen.
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        # Console handler ONLY under PRAXIS_DEBUG. Without this gate the ERROR-level
        # stream handler dumped every logger.exception() traceback to the terminal —
        # a wall of Python stack trace on any unexpected error, when main.py already
        # prints a clean one-line message. Details go to the log file above.
        if os.environ.get("PRAXIS_DEBUG"):
            stream_handler = logging.StreamHandler()
            stream_handler.setLevel(logging.ERROR)
            stream_handler.setFormatter(formatter)
            logger.addHandler(stream_handler)
