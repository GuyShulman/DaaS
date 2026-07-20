import os
import json
import tempfile
from click.testing import CliRunner
from daas.cli import main

def test_cli_help():
    runner = CliRunner()
    result = runner.invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "generate" in result.output

def test_cli_generate_json_stdout():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        rules_path = os.path.join(tmpdir, "rules.json")

        template_data = {"id": 1, "name": "Jane Doe"}
        rules_data = {
            "rules": {
                "id": {"type": "range", "min": 100, "max": 200},
                "name": {"type": "constant", "value": "Test CLI User"}
            }
        }

        with open(template_path, "w", encoding="utf-8") as f:
            json.dump(template_data, f)
        with open(rules_path, "w", encoding="utf-8") as f:
            json.dump(rules_data, f)

        # Normal run
        result = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", rules_path])
        assert result.exit_code == 0
        parsed = json.loads(result.output)
        assert 100 <= parsed["id"] <= 200
        assert parsed["name"] == "Test CLI User"

        # Verbose run
        result_verbose = runner.invoke(main, ["-v", "generate", "-f", "json", "-i", template_path, "-r", rules_path])
        assert result_verbose.exit_code == 0
        # When verbose is enabled, logs print to stderr, output returns JSON
        parsed_verbose = json.loads(result_verbose.output)
        assert parsed_verbose["name"] == "Test CLI User"

def test_cli_generate_json_to_file():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        rules_path = os.path.join(tmpdir, "rules.json")
        output_path = os.path.join(tmpdir, "output.json")

        template_data = {"id": 1, "name": "Jane"}
        rules_data = {"rules": {"id": {"type": "constant", "value": 999}}}

        with open(template_path, "w", encoding="utf-8") as f:
            json.dump(template_data, f)
        with open(rules_path, "w", encoding="utf-8") as f:
            json.dump(rules_data, f)

        # Single count to file
        result = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", rules_path, "-o", output_path])
        assert result.exit_code == 0
        with open(output_path, "r", encoding="utf-8") as f:
            res_data = json.load(f)
        assert res_data["id"] == 999

        # Multiple count to file (should generate a JSON list)
        result_multi = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", rules_path, "-c", "3", "-o", output_path])
        assert result_multi.exit_code == 0
        with open(output_path, "r", encoding="utf-8") as f:
            res_list = json.load(f)
        assert isinstance(res_list, list)
        assert len(res_list) == 3
        for item in res_list:
            assert item["id"] == 999

def test_cli_generate_xml_stdout():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.xml")
        rules_path = os.path.join(tmpdir, "rules.json")

        xml_data = "<user><id>1</id><name>Jane</name></user>"
        rules_data = {"rules": {"id": {"type": "constant", "value": 12345}}}

        with open(template_path, "w", encoding="utf-8") as f:
            f.write(xml_data)
        with open(rules_path, "w", encoding="utf-8") as f:
            json.dump(rules_data, f)

        result = runner.invoke(main, ["generate", "-f", "xml", "-i", template_path, "-r", rules_path])
        assert result.exit_code == 0
        assert "<id>12345</id>" in result.output
        assert "<name>Jane</name>" in result.output

def test_cli_generate_protobuf():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        proto_path = os.path.join(tmpdir, "cli_test.proto")
        rules_path = os.path.join(tmpdir, "rules.json")
        output_path = os.path.join(tmpdir, "output.bin")

        proto_content = """
        syntax = "proto3";
        message CliUser {
            int32 id = 1;
            string name = 2;
        }
        """
        rules_data = {"rules": {"id": {"type": "constant", "value": 555}}}

        with open(proto_path, "w", encoding="utf-8") as f:
            f.write(proto_content)
        with open(rules_path, "w", encoding="utf-8") as f:
            json.dump(rules_data, f)

        # Test A: No template provided (construct default protobuf message as template)
        result_default = runner.invoke(main, [
            "generate", "-f", "protobuf", "-p", proto_path, "-m", "CliUser", "-r", rules_path, "-o", output_path
        ])
        assert result_default.exit_code == 0
        assert os.path.exists(output_path)

        # Test B: Pass template as JSON
        template_path = os.path.join(tmpdir, "template.json")
        with open(template_path, "w", encoding="utf-8") as f:
            json.dump({"id": 1, "name": "Jane"}, f)
        result_json_tmpl = runner.invoke(main, [
            "generate", "-f", "protobuf", "-p", proto_path, "-m", "CliUser", "-i", template_path, "-r", rules_path, "-o", output_path
        ])
        assert result_json_tmpl.exit_code == 0

        # Test C: Pass template as binary protobuf (Option A main use case)
        result_bin_tmpl = runner.invoke(main, [
            "generate", "-f", "protobuf", "-p", proto_path, "-m", "CliUser", "-i", output_path, "-r", rules_path, "-o", output_path
        ])
        assert result_bin_tmpl.exit_code == 0

def test_cli_validation_errors():
    runner = CliRunner()
    
    # 1. Invalid format
    res = runner.invoke(main, ["generate", "-f", "invalid_format"])
    assert res.exit_code != 0

    # 2. Protobuf missing --proto
    res = runner.invoke(main, ["generate", "-f", "protobuf", "-m", "User"])
    assert res.exit_code != 0
    assert "Protobuf format requires --proto" in res.output

    # 3. Protobuf missing --message
    with tempfile.TemporaryDirectory() as tmpdir:
        dummy_proto = os.path.join(tmpdir, "dummy.proto")
        with open(dummy_proto, "w", encoding="utf-8") as f:
            f.write("")
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", dummy_proto])
        assert res.exit_code != 0
        assert "Protobuf format requires --message" in res.output

    # 4. JSON missing input template
    res = runner.invoke(main, ["generate", "-f", "json"])
    assert res.exit_code != 0
    assert "JSON format requires --input" in res.output

    # 5. Mutual exclusivity (specifying both --output-file and --output-dir)
    res = runner.invoke(main, ["generate", "-f", "json", "-o", "f.json", "-d", "d"])
    assert res.exit_code != 0
    assert "Cannot specify both --output-file / -o and --output-dir / -d." in res.output

def test_cli_file_loading_and_parsing_errors():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        with open(template_path, "w", encoding="utf-8") as f:
            json.dump({"id": 1}, f)

        # 1. Rules file with invalid JSON syntax
        bad_rules = os.path.join(tmpdir, "bad_rules.json")
        with open(bad_rules, "w", encoding="utf-8") as f:
            f.write("invalid_json_syntax")
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", bad_rules])
        assert res.exit_code == 1
        assert "Error loading rules file" in res.output

        # 2. Template file with invalid JSON syntax
        bad_tmpl = os.path.join(tmpdir, "bad_tmpl.json")
        with open(bad_tmpl, "w", encoding="utf-8") as f:
            f.write("invalid_json_syntax")
        res = runner.invoke(main, ["generate", "-f", "json", "-i", bad_tmpl])
        assert res.exit_code == 1
        assert "Error parsing input template" in res.output

        # 3. Protobuf template message compile failure (nonexistent message name)
        proto_path = os.path.join(tmpdir, "cli_err.proto")
        with open(proto_path, "w", encoding="utf-8") as f:
            f.write('syntax = "proto3"; message ErrSimple { int32 val = 1; }')
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "Nonexistent", "-o", os.path.join(tmpdir, "out.bin")])
        assert res.exit_code == 1
        assert "Error constructing default protobuf template" in res.output

def test_cli_serialization_and_writing_errors():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        with open(template_path, "w", encoding="utf-8") as f:
            json.dump({"id": 1}, f)

        # 1. Single sample JSON serialization failure (rule produces a datetime, which is not JSON serializable)
        rules_path = os.path.join(tmpdir, "rules.json")
        with open(rules_path, "w", encoding="utf-8") as f:
            json.dump({"rules": {"id": {"type": "faker", "provider": "date_time"}}}, f)
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", rules_path])
        assert res.exit_code == 1
        assert "Serialization error" in res.output

        # 2. Single sample output file writing failure (invalid directory path)
        ok_rules = os.path.join(tmpdir, "ok_rules.json")
        with open(ok_rules, "w", encoding="utf-8") as f:
            json.dump({"rules": {"id": {"type": "constant", "value": 99}}}, f)
        invalid_file = os.path.join(tmpdir, "invalid*file.json")
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", ok_rules, "-o", invalid_file])
        assert res.exit_code == 1
        assert "Error writing output file" in res.output

        # 3. Protobuf requires output target (UsageError, exit code 2)
        proto_path = os.path.join(tmpdir, "cli_ser.proto")
        with open(proto_path, "w", encoding="utf-8") as f:
            f.write('syntax = "proto3"; message SerSimple { int32 val = 1; }')
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "SerSimple"])
        assert res.exit_code == 2
        assert "Protobuf format requires --output-file / -o" in res.output

def test_cli_multiple_outputs_handling():
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        with open(template_path, "w", encoding="utf-8") as f:
            json.dump({"id": 1}, f)
        proto_path = os.path.join(tmpdir, "cli_multi.proto")
        with open(proto_path, "w", encoding="utf-8") as f:
            f.write('syntax = "proto3"; message MultiSimple { int32 val = 1; }')

        # 1. Multiple Protobuf output without output target option
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "MultiSimple", "-c", "2"])
        assert res.exit_code == 2
        assert "Protobuf format requires --output-file / -o or --output-dir / -d" in res.output

        # 2. Multiple Protobuf output with single-file error
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "MultiSimple", "-c", "2", "-o", "out.bin"])
        assert res.exit_code == 2
        assert "Protobuf format does not support writing multiple samples to a single file" in res.output

        # 3. Multiple Protobuf output folder writing error
        existing_file = os.path.join(tmpdir, "existing_proto.txt")
        with open(existing_file, "w") as f:
            f.write("existing")
        bad_proto_dir = os.path.join(existing_file, "nested")
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "MultiSimple", "-c", "2", "-d", bad_proto_dir])
        assert res.exit_code == 1
        assert "Error creating output directory" in res.output

        # 3b. Multiple Protobuf output serialization/writing loop failure
        output_dir_loop_err = os.path.join(tmpdir, "proto_loop_err")
        os.makedirs(output_dir_loop_err, exist_ok=True)
        os.makedirs(os.path.join(output_dir_loop_err, "sample_1.bin"), exist_ok=True)
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "MultiSimple", "-c", "2", "-d", output_dir_loop_err])
        assert res.exit_code == 1
        assert "Serialization/writing error for sample" in res.output

        # 4. Multiple Protobuf output success
        output_dir = os.path.join(tmpdir, "proto_out")
        res = runner.invoke(main, ["generate", "-f", "protobuf", "-p", proto_path, "-m", "MultiSimple", "-c", "2", "-d", output_dir])
        assert res.exit_code == 0
        assert os.path.exists(os.path.join(output_dir, "sample_1.bin"))
        assert os.path.exists(os.path.join(output_dir, "sample_2.bin"))

        # 5. Multiple XML output without output path option (succeeds and prints plural-wrapped XML to stdout)
        template_xml = os.path.join(tmpdir, "template.xml")
        with open(template_xml, "w", encoding="utf-8") as f:
            f.write("<user><id>1</id></user>")
        res = runner.invoke(main, ["generate", "-f", "xml", "-i", template_xml, "-c", "2"])
        assert res.exit_code == 0
        assert "<users>" in res.output
        assert "<user>" in res.output

        # 6. Multiple XML output folder creation writing error
        existing_xml_file = os.path.join(tmpdir, "existing_xml.txt")
        with open(existing_xml_file, "w") as f:
            f.write("existing")
        bad_xml_dir = os.path.join(existing_xml_file, "nested")
        res = runner.invoke(main, ["generate", "-f", "xml", "-i", template_xml, "-c", "2", "-d", bad_xml_dir])
        assert res.exit_code == 1
        assert "Error creating output directory" in res.output

        # 7. Multiple XML output directory success
        xml_dir = os.path.join(tmpdir, "xml_out")
        res = runner.invoke(main, ["generate", "-f", "xml", "-i", template_xml, "-c", "2", "-d", xml_dir])
        assert res.exit_code == 0
        assert os.path.exists(os.path.join(xml_dir, "template_1.xml"))
        assert os.path.exists(os.path.join(xml_dir, "template_2.xml"))

        # 8. Multiple XML output success (saves as a single XML file wrapped in plural root tag)
        output_xml = os.path.join(tmpdir, "out.xml")
        res = runner.invoke(main, ["generate", "-f", "xml", "-i", template_xml, "-c", "2", "-o", output_xml])
        assert res.exit_code == 0
        with open(output_xml, "r", encoding="utf-8") as f:
            content = f.read()
        assert "<users>" in content
        assert "<user>" in content

        # 9. Multiple JSON list serialization error (rule produces a datetime)
        bad_rules = os.path.join(tmpdir, "bad_rules.json")
        with open(bad_rules, "w", encoding="utf-8") as f:
            json.dump({"rules": {"id": {"type": "faker", "provider": "date_time"}}}, f)
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", bad_rules, "-c", "2"])
        assert res.exit_code == 1
        assert "Serialization error" in res.output

        # 10. Multiple JSON list writing error
        ok_rules = os.path.join(tmpdir, "ok_rules.json")
        with open(ok_rules, "w", encoding="utf-8") as f:
            json.dump({"rules": {"id": {"type": "constant", "value": 99}}}, f)
        invalid_file_multi = os.path.join(tmpdir, "invalid*file_multi.json")
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", ok_rules, "-c", "2", "-o", invalid_file_multi])
        assert res.exit_code == 1
        assert "Error writing output file" in res.output

        # 11. Multiple JSON printed directly to stdout
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", ok_rules, "-c", "2"])
        assert res.exit_code == 0
        parsed = json.loads(res.output)
        assert isinstance(parsed, list)
        assert len(parsed) == 2

        # 12. Multiple JSON directory success
        json_dir = os.path.join(tmpdir, "json_out")
        res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path, "-r", ok_rules, "-c", "2", "-d", json_dir])
        assert res.exit_code == 0
        assert os.path.exists(os.path.join(json_dir, "template_1.json"))
        assert os.path.exists(os.path.join(json_dir, "template_2.json"))

        # 13. CSV single file success
        template_csv = os.path.join(tmpdir, "template.csv")
        with open(template_csv, "w", encoding="utf-8") as f:
            f.write("id,name\n1,Jane\n")
        output_csv = os.path.join(tmpdir, "out.csv")
        res = runner.invoke(main, ["generate", "-f", "csv", "-i", template_csv, "-r", ok_rules, "-c", "2", "-o", output_csv])
        assert res.exit_code == 0
        with open(output_csv, "r", encoding="utf-8") as f:
            csv_content = f.read()
        assert "id" in csv_content
        assert "99" in csv_content

        # 14. CSV directory success
        csv_dir = os.path.join(tmpdir, "csv_out")
        res = runner.invoke(main, ["generate", "-f", "csv", "-i", template_csv, "-r", ok_rules, "-c", "2", "-d", csv_dir])
        assert res.exit_code == 0
        assert os.path.exists(os.path.join(csv_dir, "template_1.csv"))
        assert os.path.exists(os.path.join(csv_dir, "template_2.csv"))

        # 15. CSV validation schema rejection (exit code 2)
        res = runner.invoke(main, ["generate", "-f", "csv", "-i", template_csv, "-r", ok_rules, "-s", template_csv])
        assert res.exit_code == 2
        assert "CSV format does not support --schema" in res.output

def test_cli_formatter_registry_exception():
    from unittest.mock import patch
    runner = CliRunner()
    with tempfile.TemporaryDirectory() as tmpdir:
        template_path = os.path.join(tmpdir, "template.json")
        with open(template_path, "w", encoding="utf-8") as f:
            json.dump({"id": 1}, f)
        
        with patch("daas.core.registry.FormatterRegistry.get", side_effect=Exception("Mocked registry error")):
            res = runner.invoke(main, ["generate", "-f", "json", "-i", template_path])
            assert res.exit_code == 1

def test_cli_main_block():
    import runpy
    import sys
    import pytest
    cached_mod = sys.modules.get("daas.cli")
    if "daas.cli" in sys.modules:
        del sys.modules["daas.cli"]
    try:
        with pytest.raises(SystemExit):
            runpy.run_module("daas.cli", run_name="__main__")
    finally:
        if cached_mod is not None:
            sys.modules["daas.cli"] = cached_mod
