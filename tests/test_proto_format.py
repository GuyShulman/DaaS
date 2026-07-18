import os
from daas.core.registry import FormatterRegistry

def test_proto_formatter():
    formatter_cls = FormatterRegistry.get("protobuf")
    formatter = formatter_cls()
    
    current_dir = os.path.dirname(os.path.abspath(__file__))
    proto_path = os.path.join(current_dir, "test.proto")
    
    data = {
        "id": 42,
        "name": "Alice",
        "email": "alice@example.com",
        "active": True
    }
    
    # Serialize dict to Protobuf binary
    serialized = formatter.serialize(data, proto_path=proto_path, message_name="TestUser")
    assert isinstance(serialized, bytes)
    
    # Deserialize back
    deserialized = formatter.deserialize(serialized, proto_path=proto_path, message_name="TestUser")
    
    assert deserialized["id"] == 42
    assert deserialized["name"] == "Alice"
    assert deserialized["email"] == "alice@example.com"
    assert deserialized["active"] is True
