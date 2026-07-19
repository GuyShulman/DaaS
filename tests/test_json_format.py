from daas.core.registry import FormatterRegistry
import json

def test_json_formatter():
    formatter_cls = FormatterRegistry.get("json")
    formatter = formatter_cls()
    
    data = {"hello": "world", "value": 123}
    serialized = formatter.serialize(data)
    assert isinstance(serialized, bytes)
    
    parsed_dict = json.loads(serialized.decode("utf-8"))
    assert parsed_dict == data
    
    deserialized = formatter.deserialize(serialized)
    assert deserialized == data

def test_json_formatter_errors():
    import pytest
    formatter = FormatterRegistry.get("json")()
    with pytest.raises(Exception):
        formatter.deserialize(b"invalid_json{")
        
    # Serialize invalid dict (contains a set, which is not JSON serializable)
    with pytest.raises(Exception):
        formatter.serialize({"bad_value": {1, 2}})

def test_registry_dynamic_loading_and_errors():
    import pytest
    import sys
    # 1. Save original registry
    original = dict(FormatterRegistry._registry)
    try:
        # 2. Clear registry and format module caches from sys.modules
        FormatterRegistry._registry.clear()
        for mod in ["daas.formats.json_format", "daas.formats.proto_format", "daas.formats.xml_format"]:
            if mod in sys.modules:
                del sys.modules[mod]
        
        # 3. Call get("json") to trigger dynamic loading fallback
        formatter_cls = FormatterRegistry.get("json")
        assert formatter_cls is not None
        
        # 4. Call get("invalid") to trigger ValueError
        with pytest.raises(ValueError, match="No formatter registered"):
            FormatterRegistry.get("invalid")
    finally:
        # Restore original registry
        FormatterRegistry._registry.clear()
        FormatterRegistry._registry.update(original)

def test_registry_dynamic_loading_import_errors():
    import pytest
    from unittest.mock import patch
    
    original_import = __import__
    def mock_import(name, *args, **kwargs):
        if "daas.formats" in name:
            raise ImportError("mocked import error")
        return original_import(name, *args, **kwargs)
        
    with patch("builtins.__import__", side_effect=mock_import):
        original = dict(FormatterRegistry._registry)
        FormatterRegistry._registry.clear()
        try:
            with pytest.raises(ValueError):
                FormatterRegistry.get("json")
        finally:
            FormatterRegistry._registry.update(original)
            
        res = FormatterRegistry.list_formats()
        assert isinstance(res, list)
