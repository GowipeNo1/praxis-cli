import logging
from unittest.mock import patch
from surfaces.cli.core.logger import setup_logger, logger

def test_logging_setup(tmp_path):
    # Clear existing handlers for test isolation
    logger.handlers.clear()
    
    with patch("surfaces.cli.core.logger.get_log_dir", return_value=tmp_path):
        setup_logger("DEBUG")
        assert logger.level == logging.DEBUG
        assert len(logger.handlers) > 0
        
        log_file = tmp_path / "praxis.log"
        logger.debug("test log message")
        
        # Flush, close and check
        for h in list(logger.handlers):
            h.flush()
            h.close()
            
        assert log_file.exists()
        content = log_file.read_text(encoding="utf-8")
        assert "test log message" in content
        
        # Clean up handlers again to prevent side effects in other tests
        logger.handlers.clear()
