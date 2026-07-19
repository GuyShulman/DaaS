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

def test_proto_formatter_errors():
    import pytest
    formatter = FormatterRegistry.get("protobuf")()
    
    current_dir = os.path.dirname(os.path.abspath(__file__))
    proto_path = os.path.join(current_dir, "test.proto")
    
    # 1. Missing args on serialize
    with pytest.raises(ValueError):
        formatter.serialize({"id": 1})
        
    # 2. Missing args on deserialize
    with pytest.raises(ValueError):
        formatter.deserialize(b"")
        
    # 3. Nonexistent proto file
    with pytest.raises(FileNotFoundError):
        formatter.serialize({"id": 1}, proto_path="nonexistent.proto", message_name="User")

    # 4. Invalid bytes for deserialize parsing
    with pytest.raises(Exception):
        formatter.deserialize(b"\xff\xff\xff\xff\xff", proto_path=proto_path, message_name="TestUser")

def test_proto_compiler_errors():
    import pytest
    import tempfile
    from daas.core.utils import compile_and_load_proto
    
    # 1. Compiling malformed proto syntax
    with tempfile.TemporaryDirectory() as tmpdir:
        bad_proto = os.path.join(tmpdir, "bad.proto")
        with open(bad_proto, "w", encoding="utf-8") as f:
            f.write("this is not valid proto syntax;")
        with pytest.raises(RuntimeError):
            compile_and_load_proto(bad_proto, "User")
            
    # 2. Compiling valid proto but requesting nonexistent message type
    current_dir = os.path.dirname(os.path.abspath(__file__))
    proto_path = os.path.join(current_dir, "test.proto")
    with pytest.raises(AttributeError):
        compile_and_load_proto(proto_path, "NonexistentUser")

def test_proto_compiler_fallback_trigger():
    import pytest
    import sys
    from unittest.mock import patch
    from daas.core.utils import compile_and_load_proto
    
    # Mock grpc_tools import to raise ImportError, forcing the subprocess fallback.
    # The subprocess will run but since protoc is usually not installed globally or will fail,
    # it raises RuntimeError.
    with patch.dict(sys.modules, {"grpc_tools": None}):
        current_dir = os.path.dirname(os.path.abspath(__file__))
        proto_path = os.path.join(current_dir, "test.proto")
        with pytest.raises(RuntimeError):
            compile_and_load_proto(proto_path, "TestUser")

def test_proto_compiler_fallback_success_and_errors():
    import pytest
    import sys
    import subprocess
    from unittest.mock import patch, MagicMock
    from daas.core.utils import compile_and_load_proto
    
    current_dir = os.path.dirname(os.path.abspath(__file__))
    proto_path = os.path.join(current_dir, "test.proto")

    # 1. Mock subprocess.run to succeed and simulate dynamic import spec error (spec = None)
    with patch.dict(sys.modules, {"grpc_tools": None}):
        mock_res = MagicMock()
        mock_res.stdout = "mocked success"
        with patch("subprocess.run", return_value=mock_res) as mock_run:
            with patch("os.path.exists", return_value=True):
                with patch("importlib.util.spec_from_file_location", return_value=None):
                    with pytest.raises(ImportError):
                        compile_and_load_proto(proto_path, "TestUser")
            mock_run.assert_called_once()

    # 2. Mock subprocess.run to raise CalledProcessError (covers line 69-72 of utils.py)
    with patch.dict(sys.modules, {"grpc_tools": None}):
        with patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "protoc", stderr="mocked err")) as mock_run:
            with pytest.raises(RuntimeError, match="System protoc compilation failed"):
                compile_and_load_proto(proto_path, "TestUser")
            mock_run.assert_called_once()

    # 3. Mock pb2 file missing check (covers line 79-81 of utils.py)
    # We let grpcio-tools run, but mock os.path.exists to return False when checking the compiled pb2 file path
    with patch("os.path.exists") as mock_exists:
        # os.path.exists is called first to check if proto_path exists (should be True), 
        # then to check if pb2 path exists (should be False).
        mock_exists.side_effect = lambda path: True if "test.proto" in path else False
        with pytest.raises(FileNotFoundError, match="Generated pb2 file not found"):
            compile_and_load_proto(proto_path, "TestUser")
