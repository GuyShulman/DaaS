import os
import json
import tempfile
import pytest
from click.testing import CliRunner
from daas.core.registry import FormatterRegistry
from daas.cli import main

def test_json_schema_validation():
    json_formatter = FormatterRegistry.get("json")()
    
    # 1. Valid validation
    schema = {
        "type": "object",
        "properties": {
            "id": {"type": "integer"},
            "name": {"type": "string"}
        },
        "required": ["id", "name"]
    }
    data = {"id": 123, "name": "Alice"}
    
    with tempfile.TemporaryDirectory() as tmpdir:
        schema_path = os.path.join(tmpdir, "schema.json")
        with open(schema_path, "w") as f:
            json.dump(schema, f)
            
        # Success run
        json_formatter.validate_schema(data, schema_path)
        
        # Failure run (invalid type of id)
        bad_data = {"id": "not_an_int", "name": "Alice"}
        with pytest.raises(Exception):
            json_formatter.validate_schema(bad_data, schema_path)

def test_xml_xsd_validation():
    xml_formatter = FormatterRegistry.get("xml")()
    xml_formatter.root_tag = "user"
    
    # Simple XSD schema
    xsd_content = """<?xml version="1.0" encoding="UTF-8"?>
    <xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema">
      <xs:element name="user">
        <xs:complexType>
          <xs:sequence>
            <xs:element name="id" type="xs:integer"/>
            <xs:element name="name" type="xs:string"/>
          </xs:sequence>
        </xs:complexType>
      </xs:element>
    </xs:schema>
    """
    
    with tempfile.TemporaryDirectory() as tmpdir:
        schema_path = os.path.join(tmpdir, "schema.xsd")
        with open(schema_path, "w") as f:
            f.write(xsd_content)
            
        # 1. Validate dict input (succeeds)
        data = {"id": 456, "name": "Bob"}
        xml_formatter.validate_schema(data, schema_path)
        
        # 2. Validate bytes input (succeeds)
        xml_bytes = b"<user><id>789</id><name>Bob</name></user>"
        xml_formatter.validate_schema(xml_bytes, schema_path)
        
        # 3. Validate string input (succeeds)
        xml_str = "<user><id>789</id><name>Bob</name></user>"
        xml_formatter.validate_schema(xml_str, schema_path)

        # 4. Validate dict with bad XSD validation (id is a string that doesn't parse to int, or is missing)
        bad_data = {"id": "abc", "name": "Bob"}
        with pytest.raises(Exception):
            xml_formatter.validate_schema(bad_data, schema_path)
            
        # 5. Invalid type parameter (e.g. integer)
        with pytest.raises(TypeError):
            xml_formatter.validate_schema(12345, schema_path)

def test_cli_protobuf_schema_error():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        proto_path = os.path.join(tmpdir, "test.proto")
        with open(proto_path, "w") as f:
            f.write('syntax = "proto3"; message User { int32 id = 1; }')
        schema_path = os.path.join(tmpdir, "schema.json")
        with open(schema_path, "w") as f:
            json.dump({}, f)
            
        res = runner.invoke(main, [
            "generate", "-f", "protobuf", "-p", proto_path, "-m", "User", "-s", schema_path
        ])
        assert res.exit_code != 0
        assert "Protobuf format does not support --schema" in res.output

def test_cli_generic_format_no_template_error():
    runner = CliRunner()
    # XML requires template input, calling generate without input should fail with XML generic error
    res = runner.invoke(main, ["generate", "-f", "xml"])
    assert res.exit_code != 0
    assert "XML format requires --input" in res.output

def test_cli_schema_validation_success_and_failure():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        with open(template_path, "w") as f:
            json.dump({"id": 1, "name": "Jane"}, f)
            
        schema = {
            "type": "object",
            "properties": {
                "id": {"type": "integer"},
                "name": {"type": "string"}
            },
            "required": ["id", "name"]
        }
        schema_path = os.path.join(tmpdir, "schema.json")
        with open(schema_path, "w") as f:
            json.dump(schema, f)
            
        # 1. CLI Success with schema
        rules_ok = os.path.join(tmpdir, "rules_ok.json")
        with open(rules_ok, "w") as f:
            json.dump({"rules": {"id": {"type": "constant", "value": 999}}}, f)
            
        res = runner.invoke(main, [
            "generate", "-f", "json", "-i", template_path, "-r", rules_ok, "-s", schema_path
        ])
        assert res.exit_code == 0
        parsed = json.loads(res.output)
        assert parsed["id"] == 999
        
        # 2. CLI Failure with schema (rule makes "id" a string, violating schema)
        rules_bad = os.path.join(tmpdir, "rules_bad.json")
        with open(rules_bad, "w") as f:
            json.dump({"rules": {"id": {"type": "constant", "value": "not_an_int"}}}, f)
            
        res = runner.invoke(main, [
            "generate", "-f", "json", "-i", template_path, "-r", rules_bad, "-s", schema_path
        ])
        assert res.exit_code == 1
        assert "Schema validation error" in res.output
