import json
from typing import Any
from daas.core.base import BaseFormatter
from daas.core.registry import FormatterRegistry
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

@FormatterRegistry.register("json")
class JSONFormatter(BaseFormatter):
    def serialize(self, data: Any, **kwargs) -> bytes:
        """
        Serialize Python dict to JSON formatted bytes.
        """
        super().serialize(data, **kwargs)
        indent = kwargs.get("indent", 2)
        logger.debug("Serializing dict to JSON (indent=%d). Data preview: %s", indent, str(data)[:100])
        try:
            json_str = json.dumps(data, indent=indent)
            return json_str.encode("utf-8")
        except Exception as e:
            logger.error("JSON serialization failed: %s", e)
            raise

    def deserialize(self, data: bytes, **kwargs) -> Any:
        """
        Deserialize JSON bytes to Python dict.
        """
        super().deserialize(data, **kwargs)
        logger.debug("Deserializing JSON bytes. Data preview: %s", str(data)[:100])
        try:
            return json.loads(data.decode("utf-8"))
        except Exception as e:
            logger.error("JSON deserialization failed: %s", e)
            raise
