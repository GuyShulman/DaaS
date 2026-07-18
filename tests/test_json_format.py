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
