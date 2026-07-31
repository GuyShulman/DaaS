import os
import json
import pytest
import tempfile
import xml.etree.ElementTree as ET
from daas.core.exporter import ExporterRegistry
from daas.core.rules import RuleEngine

def test_exporter_registry_and_errors():
    # 1. Invalid target raises ValueError
    with pytest.raises(ValueError, match="No exporter registered for target"):
        ExporterRegistry.get("invalid_target")

    # 2. List exporters returns python
    exporters = ExporterRegistry.list_exporters()
    assert "python" in exporters

def test_python_exporter_json_generation():
    template = {
        "id": 1,
        "name": "Jane",
        "profile": {
            "age": 25,
            "score": 90.5
        },
        "tags": ["User"],
        "empty_d": {},
        "empty_l": []
    }
    rules_dict = {
        "rules": {
            "id": {"type": "range", "min": 100, "max": 200},
            "name": {"type": "faker", "provider": "sentence", "kwargs": {"nb_words": 5}},
            "profile.age": {"type": "constant", "value": 40},
            "profile.score": {"type": "range", "min": 95.0, "max": 99.0},
            "tags": {"length": 3},
            "tags[]": {"type": "constant", "value": "Admin"}
        }
    }
    rule_engine = RuleEngine(rules_dict)
    exporter = ExporterRegistry.get("python")()

    script_code = exporter.export(template, rule_engine, "json")
    
    # Verify generated script runs correctly
    context = {}
    exec(script_code, context)
    
    assert "generate_sample" in context
    assert "generate_serialized" in context
    assert "generate_stream" in context
    
    # Generate mock sample using the generated function
    sample = context["generate_sample"]()
    assert 100 <= sample["id"] <= 200
    assert isinstance(sample["name"], str)
    assert len(sample["name"]) > 0
    assert sample["profile"]["age"] == 40
    assert 95.0 <= sample["profile"]["score"] <= 99.0
    assert sample["tags"] == ["Admin", "Admin", "Admin"]

    # Verify serialize bytes
    serialized = context["serialize"](sample)
    parsed = json.loads(serialized.decode("utf-8"))
    assert parsed["id"] == sample["id"]

def test_python_exporter_xml_generation():
    raw_xml = "<user><id>1</id><name>Jane</name><roles><role>User</role></roles></user>"
    template = {
        "id": 1,
        "name": "Jane",
        "roles": {"role": ["User"]}
    }
    rules_dict = {
        "rules": {
            "id": {"type": "range", "min": 10, "max": 20},
            "roles.role": {"min_items": 2, "max_items": 4},
            "roles.role[]": {"type": "constant", "value": "Manager"}
        }
    }
    rule_engine = RuleEngine(rules_dict)
    exporter = ExporterRegistry.get("python")()

    # Verify invalid xml template doesn't crash the exporter (exception is caught, falls back to "root")
    exporter.export(template, rule_engine, "xml", raw_template="<invalid xml")

    script_code = exporter.export(template, rule_engine, "xml", raw_template=raw_xml)
    
    context = {}
    exec(script_code, context)
    
    # Generate and parse xml serialization
    serialized = context["generate_serialized"]()
    root = ET.fromstring(serialized)
    assert root.tag == "user"
    
    parsed_id = int(root.find("id").text)
    assert 10 <= parsed_id <= 20
    assert root.find("name").text == "Jane"
    
    roles = root.find("roles").findall("role")
    assert 2 <= len(roles) <= 4
    for r in roles:
        assert r.text == "Manager"

def test_python_exporter_csv_generation():
    template = {
        "id": 1,
        "profile": {"age": 25}
    }
    rules_dict = {
        "rules": {
            "id": {"type": "constant", "value": 777}
        }
    }
    rule_engine = RuleEngine(rules_dict)
    exporter = ExporterRegistry.get("python")()

    script_code = exporter.export(template, rule_engine, "csv")
    
    context = {}
    exec(script_code, context)
    
    serialized = context["generate_serialized"]()
    lines = serialized.decode("utf-8").strip().split(",")
    # CSV is key=id, profile.age
    assert len(lines) == 2
    assert lines[0] == "777"
    assert lines[1] == "25"

def test_python_exporter_protobuf_generation():
    template = {"id": 1}
    rules_dict = {"rules": {"id": {"type": "constant", "value": 55}}}
    rule_engine = RuleEngine(rules_dict)
    exporter = ExporterRegistry.get("python")()

    # Stub paths
    script_code = exporter.export(
        template,
        rule_engine,
        "protobuf",
        proto_path="dummy.proto",
        message_name="DummyMsg"
    )
    
    assert "def compile_and_load_proto" in script_code
    assert "dummy.proto" in script_code
    assert "DummyMsg" in script_code

def test_python_exporter_unsupported_rule_type():
    template = {"id": 1}
    rules_dict = {"rules": {"id": {"type": "unknown_rule"}}}
    rule_engine = RuleEngine(rules_dict)
    exporter = ExporterRegistry.get("python")()

    with pytest.raises(ValueError, match="Unsupported rule type"):
        exporter.export(template, rule_engine, "json")

def test_python_exporter_cli_execution():
    import subprocess
    import sys
    template = {"id": 1, "name": "Jane"}
    rules_dict = {"rules": {"id": {"type": "range", "min": 200, "max": 300}}}
    rule_engine = RuleEngine(rules_dict)
    exporter = ExporterRegistry.get("python")()

    script_code = exporter.export(template, rule_engine, "json")

    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "mock_gen.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script_code)

        # 1. Run with -d, count=1
        cmd = [sys.executable, script_path, "--count", "1", "-d"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        parsed = json.loads(res.stdout.strip())
        assert 200 <= parsed["id"] <= 300
        assert parsed["name"] == "Jane"

        # 2. Run with --decoded, count=3
        cmd = [sys.executable, script_path, "--count", "3", "--decoded"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        parsed_list = json.loads(res.stdout.strip())
        assert len(parsed_list) == 3
        for item in parsed_list:
            assert 200 <= item["id"] <= 300

        # 3. Run with -d and -od
        out_dir = os.path.join(tmpdir, "decoded_out")
        cmd = [sys.executable, script_path, "--count", "2", "-d", "-od", out_dir]
        subprocess.run(cmd, check=True)
        
        file1 = os.path.join(out_dir, "sample_1.json")
        file2 = os.path.join(out_dir, "sample_2.json")
        assert os.path.exists(file1)
        assert os.path.exists(file2)
        with open(file1, "r", encoding="utf-8") as f:
            parsed = json.load(f)
            assert 200 <= parsed["id"] <= 300

        # 4. Run with --decoded and --output-file
        out_file = os.path.join(tmpdir, "decoded_out.json")
        cmd = [sys.executable, script_path, "--count", "2", "--decoded", "--output-file", out_file]
        subprocess.run(cmd, check=True)
        assert os.path.exists(out_file)
        with open(out_file, "r", encoding="utf-8") as f:
            parsed = json.load(f)
            assert len(parsed) == 2

        # 5. Invalid options (both file and dir)
        cmd = [sys.executable, script_path, "--output-file", "a.json", "--output-dir", "a_dir"]
        res = subprocess.run(cmd, capture_output=True, text=True)
        assert res.returncode != 0
        assert "Cannot specify both" in res.stderr

    # Test xml format export with --decoded vs default (both should be XML under the new rule)
    raw_xml = "<user><id>1</id></user>"
    xml_script = exporter.export({"id": 1}, rule_engine, "xml", raw_template=raw_xml)
    with tempfile.TemporaryDirectory() as tmpdir:
        script_path = os.path.join(tmpdir, "mock_gen_xml.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(xml_script)

        # Decoded -> XML (decoded flag is ignored for XML)
        cmd = [sys.executable, script_path, "--count", "1", "--decoded"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        assert "<user>" in res.stdout

        # Default -> returns XML
        cmd = [sys.executable, script_path, "--count", "1"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        assert "<user>" in res.stdout

    # Test Protobuf format export with --decoded vs default
    with tempfile.TemporaryDirectory() as tmpdir_pb:
        proto_path = os.path.join(tmpdir_pb, "dummy_cli.proto")
        with open(proto_path, "w", encoding="utf-8") as f:
            f.write('syntax = "proto3"; message User { int32 id = 1; }')
        
        # Generate standalone proto script
        proto_script = exporter.export({"id": 1}, rule_engine, "protobuf", proto_path=proto_path, message_name="User")
        script_path = os.path.join(tmpdir_pb, "mock_gen_pb.py")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(proto_script)

        # 1. Run default (binary bytes)
        cmd = [sys.executable, script_path, "--count", "1"]
        res = subprocess.run(cmd, capture_output=True, check=True)
        # Binary protobuf id=varint. Should be small bytes (e.g. \x08\xfa\x01)
        assert len(res.stdout) > 0
        assert b"id:" not in res.stdout

        # 2. Run with --decoded (TextFormat)
        cmd = [sys.executable, script_path, "--count", "1", "--decoded"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        # Should be human readable text format like "id: 250"
        assert "id:" in res.stdout

        # 3. Directory output with -d and -od
        pb_out_dir = os.path.join(tmpdir_pb, "pb_out")
        cmd = [sys.executable, script_path, "--count", "2", "-d", "-od", pb_out_dir]
        subprocess.run(cmd, check=True)
        # Files should be written as .txt instead of .bin
        assert os.path.exists(os.path.join(pb_out_dir, "sample_1.txt"))
        assert os.path.exists(os.path.join(pb_out_dir, "sample_2.txt"))
        with open(os.path.join(pb_out_dir, "sample_1.txt"), "r", encoding="utf-8") as f:
            assert "id:" in f.read()

        # 4. Multi-sample default (binary bytes) should fail with exit code 1
        cmd = [sys.executable, script_path, "--count", "2"]
        res = subprocess.run(cmd, capture_output=True)
        assert res.returncode == 1

        # 5. Multi-sample with --decoded (TextFormat concatenated)
        cmd = [sys.executable, script_path, "--count", "2", "--decoded"]
        res = subprocess.run(cmd, capture_output=True, text=True, check=True)
        assert res.stdout.count("id:") == 2
        assert "---" in res.stdout


