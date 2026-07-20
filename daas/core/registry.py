from typing import Dict, Type, List
from daas.core.base import BaseFormatter

class FormatterRegistry:
    _registry: Dict[str, Type[BaseFormatter]] = {}

    @classmethod
    def register(cls, name: str):
        """
        Decorator to register a formatter class.
        """
        def decorator(subclass: Type[BaseFormatter]):
            cls._registry[name.lower()] = subclass
            return subclass
        return decorator

    @classmethod
    def get(cls, name: str) -> Type[BaseFormatter]:
        """
        Retrieve a registered formatter class by name.
        """
        name_lower = name.lower()
        if name_lower not in cls._registry:
            # Dynamically import formats to trigger registration and avoid circular imports
            try:
                import daas.formats.json_format
                import daas.formats.proto_format
                import daas.formats.xml_format
                import daas.formats.csv_format
            except ImportError:  # pragma: no cover
                pass

        if name_lower not in cls._registry:
            raise ValueError(f"No formatter registered for format: '{name}'")
        return cls._registry[name_lower]

    @classmethod
    def list_formats(cls) -> List[str]:
        """
        List all registered format names.
        """
        # Ensure formats are registered
        try:
            import daas.formats.json_format
            import daas.formats.proto_format
            import daas.formats.xml_format
            import daas.formats.csv_format
        except ImportError:  # pragma: no cover
            pass
        return list(cls._registry.keys())
