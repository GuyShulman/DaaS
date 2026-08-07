from abc import ABC, abstractmethod
from typing import Any

class BaseFormatter(ABC):
    @abstractmethod
    def serialize(self, data: Any, **kwargs) -> bytes:
        """
        Serialize Python dictionary/object data to bytes or string.
        """
        pass  # pragma: no cover

    @abstractmethod
    def deserialize(self, data: bytes, **kwargs) -> Any:
        """
        Deserialize bytes or string data back to a Python dictionary/object.
        """
        pass  # pragma: no cover

