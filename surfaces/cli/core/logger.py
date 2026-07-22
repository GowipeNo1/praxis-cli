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
        
        # File handler
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
        # Stream handler (for debug mode, but normally silent on stdout to not interfere with CLI)
        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(logging.ERROR)  # only print errors to stderr
        stream_handler.setFormatter(formatter)
        logger.addHandler(stream_handler)
