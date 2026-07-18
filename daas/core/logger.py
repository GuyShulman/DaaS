import logging
import sys

class DaaSLogger:
    _configured = False

    @classmethod
    def setup(cls, verbose: bool = False):
        """
        Configure the root logging handlers globally once.
        """
        if not cls._configured:
            log_level = logging.DEBUG if verbose else logging.INFO
            logging.basicConfig(
                level=log_level,
                format='[%(levelname)s] %(asctime)s - %(name)s - %(message)s',
                stream=sys.stderr
            )
            cls._configured = True

    @classmethod
    def get(cls, name: str) -> logging.Logger:
        """
        Get standard named logger.
        """
        return logging.getLogger(name)
