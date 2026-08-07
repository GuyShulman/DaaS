# DaaS (Data as a Service)

DaaS is a flexible, template-based QA mock object and data generator. It parses standard template files (such as JSON or Protobuf templates), applies custom randomization or generation rules to specific fields, and serializes the output into your desired file formats.

By design, **DaaS only modifies fields that have an explicit rule specified**. All other fields retain their template values exactly as they are.

---

## Key Features

*   **Template-Based Generation**: Retain your exact structure (nested structures, lists, etc.) and specify rules only for the fields you want to change.
*   **Multi-Format Support**: Native serializers and deserializers for JSON, XML, CSV, and Protobuf (with dynamic `.proto` compilation on the fly).
*   **Extensible Format Registry**: Decorator-based registry pattern makes it trivial to register custom formatters (e.g., CSV, XML, YAML).
*   **Powerful Rules Engine**: Support for numeric ranges (integers and floats), choice list selections, constant values, and Python `Faker` providers.
*   **Decoupled Logging System**: Clean CLI logging that directs execution messages to `sys.stderr` and generated payloads to `sys.stdout` for safe shell piping. Includes verbose mode (`-v`) for tracing rule matches step-by-step.

---

## Architectural Explanation

DaaS is built with a highly decoupled, modular architecture split into a **Core Engine** and a **Formats Layer**.

### System Diagram

```mermaid
graph TD
    CLI[daas generate CLI] -->|Loads Rules| RE[RuleEngine]
    CLI -->|Loads Formatter| FR[FormatterRegistry]
    CLI -->|Invokes| TG[TemplateGenerator]
    TG -->|Parses Template Structure| TG
    TG -->|Queries Path Rules| RE
    RE -->|Generates Mock Values| TG
    TG -->|Returns Python Dict| CLI
    CLI -->|Invokes serialize| BF[BaseFormatter Implementation]
    BF -->|Outputs JSON/Protobuf| Output[Stdout / Output File]
```

### Module Breakdown

*   **[daas/core/logger.py](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/core/logger.py)**: Centralizes configuration of standard loggers on the stderr stream.
*   **[daas/core/registry.py](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/core/registry.py)**: Formatter registration hub. New formats decorate themselves with `@FormatterRegistry.register("name")` and are resolved dynamically at runtime.
*   **[daas/core/rules.py](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/core/rules.py)**: Evaluates rule directives, resolves nested path mappings, and hooks into `Faker` for mock data generation.
*   **[daas/core/generator.py](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/core/generator.py)**: Recursively traverses templates (objects and arrays). If a path matches a rule, it evaluates it; otherwise, it leaves the template value intact.
*   **[daas/core/utils.py](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/core/utils.py)**: Contains shared helper functions like `load_json_file` and `compile_and_load_proto` (which compiles `.proto` schemas using Python's `grpcio-tools` wrapper and imports the generated classes).
*   **[daas/formats/](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/formats/)**: Holds individual serializer/deserializer wrappers inheriting from [BaseFormatter](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/core/base.py).

---

## Installation

Ensure your Python virtual environment is activated, then install the package in editable mode:

```bash
# Activate virtual environment (CMD example)
.venv\Scripts\activate.bat

# Install package and dependencies
pip install -e .
```

---

## User Guide & Walkthrough

Here are examples of how to configure templates, define rules, and run the generator CLI.

### 1. JSON Generation Example

#### Create your template file (`template.json`):
```json
{
  "id": 1,
  "name": "Jane Doe",
  "email": "jane@example.com",
  "profile": {
    "age": 25,
    "score": 85.5
  },
  "roles": ["User"]
}
```

#### Define your rules file (`rules.json`):
```json
{
  "rules": {
    "id": { "type": "range", "min": 5000, "max": 9999 },
    "name": { "type": "faker", "provider": "name" },
    "email": { "type": "faker", "provider": "email" },
    "profile.age": { "type": "range", "min": 18, "max": 65 },
    "profile.score": { "type": "range", "min": 90.0, "max": 100.0 }
  }
}
```
*Note: Since `roles` is omitted from `rules.json`, it will stay exactly `["User"]` in the output.*

#### Run the command:
```bash
# Output single generated sample directly to the console
daas generate --format json --input template.json --rules rules.json

# Save 3 generated samples (as a JSON array) to a file
daas generate --format json --input template.json --rules rules.json --count 3 --output output.json
```

---

### 2. Protobuf Generation Example

DaaS can dynamically compile your `.proto` file and output a byte-compliant binary message matching your template and rules.

#### Create your schema file (`user.proto`):
```protobuf
syntax = "proto3";

message Profile {
  int32 age = 1;
  double score = 2;
}

message User {
  int32 id = 1;
  string name = 2;
  string email = 3;
  Profile profile = 4;
  repeated string roles = 5;
}
```

DaaS supports two types of input templates for Protobuf generation:

#### Option A: Using a Binary Protobuf File as the Template (Main Use Case)
If the user uploads an example Protobuf binary file (e.g. `example.bin`), DaaS will deserialize it automatically using your `.proto` schema, apply the rules, and save a new binary:
```bash
daas generate --format protobuf --proto user.proto --message User --input example.bin --rules rules.json --output new_user.bin
```

#### Option B: Using a JSON File as the Template
If the user wants to use a human-readable JSON template structure:
```bash
daas generate --format protobuf --proto user.proto --message User --input template.json --rules rules.json --output new_user.bin
```

#### Verify your output:
You can quickly parse and inspect the generated binary `new_user.bin` file with Python:
```bash
python -c "from daas.formats.proto_format import ProtobufFormatter; fmt = ProtobufFormatter(); data = open('new_user.bin', 'rb').read(); print(fmt.deserialize(data, proto_path='user.proto', message_name='User'))"
```

---

### 3. XML Generation Example

DaaS dynamically deserializes your XML templates to Python dictionaries using the `xmltodict` parser, automatically unwrapping the single root element. This allows you to use the **exact same rules file** (`rules.json`) across all JSON, Protobuf, and XML formats without needing to prefix paths with the root tag name. During serialization, DaaS automatically wraps the generated dictionary back under the root element.

#### Create your XML template file (`template.xml`):
```xml
<user>
  <id>1</id>
  <name>Jane Doe</name>
  <email>jane@example.com</email>
  <profile>
    <age>25</age>
    <score>85.5</score>
  </profile>
</user>
```

#### Run the command:
```bash
daas generate --format xml --input template.xml --rules rules.json
```

---

### 4. Verbose Tracking Mode
Use the `-v` / `--verbose` flag (must be passed directly after `daas`) to inspect the path traversal and rule evaluations in real time:
```bash
daas -v generate --format json --input template.json --rules rules.json
```
**Example Console Log:**
```text
[DEBUG] 2026-07-18 18:07:55 - daas.core.rules - Looking up rule for path 'profile.age'
[DEBUG] 2026-07-18 18:07:55 - daas.core.rules - Direct match found for path 'profile.age'
[DEBUG] 2026-07-18 18:07:55 - daas.core.rules - Range rule (int) evaluated to: 38 (min=18, max=65)
[DEBUG] 2026-07-18 18:07:55 - daas.core.rules - Looking up rule for path 'roles'
[DEBUG] 2026-07-18 18:07:55 - daas.core.rules - No rule matches path 'roles'
[DEBUG] 2026-07-18 18:07:55 - daas.core.generator - No rule specified for path 'roles[]'. Keeping value as-is: User
```

---

## Rule Types Reference

| Rule Type | Parameters | Description | Example |
| :--- | :--- | :--- | :--- |
| `range` | `min`, `max` | Generates a random number in bounds. Evaluates to floats or integers depending on input types. | `{"type": "range", "min": 1, "max": 100}` |
| `choices` | `choices` (list) | Randomly selects a value from a list of options. | `{"type": "choices", "choices": ["A", "B", "C"]}` |
| `faker` | `provider` (string), optional `args` & `kwargs` | Evaluates standard Python `Faker` methods. | `{"type": "faker", "provider": "email"}` |
| `constant` / `value` | `value` | Injects a static value. | `{"type": "constant", "value": "custom_static_string"}` |

---

## How to Add a New File Format

DaaS formatters are extensible. To support a new format (e.g., YAML), create a module in [daas/formats/](file:///c:/Users/guy/CodeProjects/DaaS/DaaS/daas/formats/) and register it:

```python
import yaml
from typing import Any
from daas.core.base import BaseFormatter
from daas.core.registry import FormatterRegistry

@FormatterRegistry.register("yaml")
class YAMLFormatter(BaseFormatter):
    def serialize(self, data: Any, **kwargs) -> bytes:
        return yaml.safe_dump(data).encode("utf-8")

    def deserialize(self, data: bytes, **kwargs) -> Any:
        return yaml.safe_load(data.decode("utf-8"))
```
When DaaS is loaded, the file registry registers `"yaml"`, enabling the format for use via `--format yaml` automatically.

---

## Running the Tests

To run the automated suite, install `pytest` and execute:
```bash
pytest
```
