# DaaS (Data as a Service) - CLI Usage Examples

This guide contains copyable commands for generating mock data in JSON, XML, and Protobuf formats. Make sure your virtual environment is activated before running these commands.

---

## 1. JSON Format Examples

### Print Single Sample to Console (Stdout)
```bash
daas generate --format json --input manual_testing/template.json --rules manual_testing/rules.json
```

### Save Multiple Samples to a Single File
Combines all generated samples into a single JSON array structure:
```bash
daas generate --format json --input manual_testing/template.json --rules manual_testing/rules.json --count 3 --output-file manual_testing/output.json
```

### Save Multiple Samples individually to a Directory
Stores each generated sample as a separate file inside the directory:
```bash
daas generate --format json --input manual_testing/template.json --rules manual_testing/rules.json --count 3 --output-dir manual_testing/output_dir_json
```

### Generate and Validate output against a JSON Schema
```bash
daas generate --format json --input manual_testing/template.json --rules manual_testing/rules.json --schema manual_testing/schema.json
```

---

## 2. XML Format Examples

### Print Single Sample to Console (Stdout)
```bash
daas generate --format xml --input manual_testing/template.xml --rules manual_testing/rules.json
```

### Save Multiple Samples to a Single File
Combines all generated samples into a single XML document wrapped in a plural root tag (e.g. `<users>`):
```bash
daas generate --format xml --input manual_testing/template.xml --rules manual_testing/rules.json --count 3 --output-file manual_testing/output.xml
```

### Save Multiple Samples individually to a Directory
Stores each generated XML document as a separate file inside the directory:
```bash
daas generate --format xml --input manual_testing/template.xml --rules manual_testing/rules.json --count 3 --output-dir manual_testing/output_dir_xml
```

### Generate and Validate output against an XML Schema (XSD)
```bash
daas generate --format xml --input manual_testing/template.xml --rules manual_testing/rules.json --schema manual_testing/schema.xsd
```

---

## 3. Protobuf Format Examples

### Save Single Sample to a File
```bash
daas generate --format protobuf --proto manual_testing/user.proto --message User --input manual_testing/template.json --rules manual_testing/rules.json --output-file manual_testing/user.bin
```

### Save Multiple Samples individually to a Directory
Stores each generated serialized Protobuf message as a separate binary file inside the directory:
```bash
daas generate --format protobuf --proto manual_testing/user.proto --message User --input manual_testing/template.json --rules manual_testing/rules.json --count 3 --output-dir manual_testing/output_dir_proto
```
*(Note: Protobuf does not support combining multiple samples into a single file without wrapping definitions, so single-file output for multiple Protobuf counts is restricted).*

### Print Single Decoded Protobuf Sample to Console (Stdout)
Prints the generated Protobuf message in the human-readable TextFormat directly on-the-spot without requiring output files:
```bash
daas generate --format protobuf --proto manual_testing/user.proto --message User --input manual_testing/template.json --rules manual_testing/rules.json --decoded
```

---

## 4. CSV Format Examples

### Print Single Sample to Console (Stdout)
```bash
daas generate --format csv --input manual_testing/template.csv --rules manual_testing/rules.json
```

### Save Multiple Samples to a Single File
Combines all generated samples into a single CSV file, with the headers on the first line:
```bash
daas generate --format csv --input manual_testing/template.csv --rules manual_testing/rules.json --count 3 --output-file manual_testing/output.csv
```

### Save Multiple Samples individually to a Directory
Stores each generated CSV document as a separate file inside the directory:
```bash
daas generate --format csv --input manual_testing/template.csv --rules manual_testing/rules.json --count 3 --output-dir manual_testing/output_dir_csv
```
*(Note: Schema validation is not supported for CSV, so passing `--schema` with CSV will raise an error).*

---

## 5. Standalone Script Export Examples (`daas export`)

Compiles templates and rules into standalone mock data generator Python scripts that run with zero DaaS dependencies.

### Export JSON Standalone Script
```bash
daas export --format json --input manual_testing/template.json --rules manual_testing/rules.json --output-file mock_gen.py
```

### Export XML Standalone Script
```bash
daas export --format xml --input manual_testing/template.xml --rules manual_testing/rules.json --output-file mock_gen_xml.py
```

### Export CSV Standalone Script
```bash
daas export --format csv --input manual_testing/template.csv --rules manual_testing/rules.json --output-file mock_gen_csv.py
```

### Export Protobuf Standalone Script
```bash
daas export --format protobuf --proto manual_testing/user.proto --message User --input manual_testing/template.json --rules manual_testing/rules.json --output-file mock_gen_proto.py
```

---

## 6. Standalone Generated Script CLI Usage

Once exported, the generated scripts run independently:

```bash
# Print a single mock payload in the target serialization format (e.g. binary Protobuf)
python mock_gen.py --count 1

# Print a single mock payload as a decoded JSON object (very useful for Protobuf / XML / CSV!)
python mock_gen.py --count 1 --decoded

# Generate 100,000 mock data entries directly into a single JSON array file
python mock_gen.py --count 100000 --output-file stress_test_data.json

# Generate 10,000 separate mock files in a directory
python mock_gen.py --count 10000 --output-dir stress_test_dir/

# Generate 10,000 separate JSON files using a Protobuf exporter
python mock_gen.py --count 10000 --output-dir stress_test_dir/ --decoded
```
