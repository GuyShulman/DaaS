import os
import random
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Type

class BaseExporter(ABC):
    @abstractmethod
    def export(self, template_data: Any, rules: Any, format_name: str, **kwargs) -> str:  # pragma: no cover
        """
        Compile template and rules into executable generator code.
        Returns the generated code string.
        """
        pass

class ExporterRegistry:
    _registry: Dict[str, Type[BaseExporter]] = {}

    @classmethod
    def register(cls, name: str):
        """
        Decorator to register an exporter class.
        """
        def decorator(subclass: Type[BaseExporter]):
            cls._registry[name.lower()] = subclass
            return subclass
        return decorator

    @classmethod
    def get(cls, name: str) -> Type[BaseExporter]:
        """
        Retrieve a registered exporter class by name.
        """
        name_lower = name.lower()
        if name_lower not in cls._registry:
            # Dynamically import to ensure discovery
            try:
                import daas.core.exporter
            except ImportError:  # pragma: no cover
                pass

        if name_lower not in cls._registry:
            raise ValueError(f"No exporter registered for target: '{name}'")
        return cls._registry[name_lower]

    @classmethod
    def list_exporters(cls) -> List[str]:
        """
        List all registered exporter names.
        """
        try:
            import daas.core.exporter
        except ImportError:  # pragma: no cover
            pass
        return list(cls._registry.keys())

@ExporterRegistry.register("python")
class PythonStandaloneExporter(BaseExporter):
    def export(self, template_data: Any, rules: Any, format_name: str, **kwargs) -> str:
        needs_faker = False

        def compile_node(node: Any, path: str = "", indent_level: int = 4) -> str:
            nonlocal needs_faker
            # Query the rule from the rule engine
            rule = rules.get_rule(path)
            if rule is not None and "type" in rule:
                rule_type = rule["type"]
                if rule_type == "constant":
                    return repr(rule["value"])
                elif rule_type == "range":
                    min_val = rule["min"]
                    max_val = rule["max"]
                    if isinstance(min_val, float) or isinstance(max_val, float):
                        return f"random.uniform({min_val}, {max_val})"
                    else:
                        return f"random.randint({min_val}, {max_val})"
                elif rule_type == "faker":
                    provider = rule["provider"]
                    args = rule.get("args", [])
                    kw = rule.get("kwargs", {})
                    arg_str_list = [repr(a) for a in args]
                    for k, v in kw.items():
                        arg_str_list.append(f"{k}={repr(v)}")
                    arg_str = ", ".join(arg_str_list)
                    needs_faker = True
                    return f"fake.{provider}({arg_str})"
                else:
                    raise ValueError(f"Unsupported rule type: '{rule_type}'")

            # Dictionary traversal
            if isinstance(node, dict):
                if not node:
                    return "{}"
                lines = []
                next_indent = " " * (indent_level + 4)
                for k, v in node.items():
                    next_path = f"{path}.{k}" if path else k
                    val_str = compile_node(v, next_path, indent_level + 4)
                    lines.append(f"{next_indent}{repr(k)}: {val_str}")
                return "{\n" + ",\n".join(lines) + "\n" + (" " * indent_level) + "}"
            # List traversal
            elif isinstance(node, list):
                if not node:
                    return "[]"

                length_expr = str(len(node))
                array_rule = rules.get_rule(path)
                if array_rule:
                    if "length" in array_rule:
                        length_expr = str(array_rule["length"])
                    elif "min_items" in array_rule and "max_items" in array_rule:
                        length_expr = f"random.randint({array_rule['min_items']}, {array_rule['max_items']})"

                elem_template = node[0]
                elem_str = compile_node(elem_template, f"{path}[]", indent_level)
                return f"[{elem_str} for _ in range({length_expr})]"
            else:
                return repr(node)

        # Build compiled body representation
        compiled_body = compile_node(template_data, "", 4)

        # Determine XML root elements if XML
        root_tag = "root"
        if format_name.lower() == "xml" and kwargs.get("raw_template"):
            try:
                import xml.etree.ElementTree as ET
                root = ET.fromstring(kwargs["raw_template"])
                root_tag = root.tag
            except Exception:
                pass

        # Prepare formatting code blocks
        imports_block = "import random\nimport json"
        if needs_faker:
            imports_block += "\nfrom faker import Faker\nfake = Faker()"

        helpers_block = ""
        serialize_block = ""
        multi_file_block = ""
        ext = format_name.lower()

        def indent_block(text: str, spaces: int = 12) -> str:
            prefix = " " * spaces
            return "\n".join(prefix + line if line.strip() else line for line in text.splitlines())

        if format_name.lower() == "json":
            serialize_block = "def serialize(data, decoded=False):\n    return json.dumps(data).encode('utf-8')"
            multi_file_block = """samples = [generate_sample() for _ in range(args.count)]
res = json.dumps(samples).encode('utf-8')
if args.output_file:
    with open(args.output_file, 'wb') as f:
        f.write(res)
else:
    sys.stdout.buffer.write(res)"""

        elif format_name.lower() == "xml":
            imports_block += "\nimport xml.etree.ElementTree as ET"
            helpers_block = """
def dict_to_xml(tag, d):
    elem = ET.Element(tag)
    for k, v in d.items():
        if isinstance(v, list):
            for item in v:
                if isinstance(item, dict):
                    elem.append(dict_to_xml(k, item))
                else:
                    child = ET.SubElement(elem, k)
                    child.text = str(item)
        elif isinstance(v, dict):
            elem.append(dict_to_xml(k, v))
        else:
            child = ET.SubElement(elem, k)
            child.text = str(v)
    return elem
"""
            serialize_block = f"""def serialize(data, decoded=False):
    root_tag = {repr(root_tag)}
    root_elem = dict_to_xml(root_tag, data)
    return ET.tostring(root_elem, encoding='utf-8')"""

            multi_file_block = f"""plural_tag = {repr(root_tag)} + "s"
root_elem = ET.Element(plural_tag)
for _ in range(args.count):
    root_elem.append(dict_to_xml({repr(root_tag)}, generate_sample()))
res = ET.tostring(root_elem, encoding='utf-8')
if args.output_file:
    with open(args.output_file, 'wb') as f:
        f.write(res)
else:
    sys.stdout.buffer.write(res)"""

        elif format_name.lower() == "csv":
            imports_block += "\nimport csv\nimport io"
            helpers_block = """
def flatten_dict(d, parent_key='', sep='.'):
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)
"""
            serialize_block = """def serialize(data, decoded=False):
    flat = flatten_dict(data)
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(flat.keys()), lineterminator='\\n')
    writer.writerow(flat)
    return output.getvalue().encode('utf-8')"""

            multi_file_block = """samples = [generate_sample() for _ in range(args.count)]
flat_samples = [flatten_dict(s) for s in samples]
headers = []
for s in flat_samples:
    for k in s.keys():
        if k not in headers:
            headers.append(k)
output = io.StringIO()
writer = csv.DictWriter(output, fieldnames=headers, lineterminator='\\n')
writer.writeheader()
for s in flat_samples:
    writer.writerow(s)
res = output.getvalue().encode('utf-8')
if args.output_file:
    with open(args.output_file, 'wb') as f:
        f.write(res)
else:
    sys.stdout.buffer.write(res)"""

        elif format_name.lower() == "protobuf":
            ext = "bin"
            imports_block += "\nimport os\nimport sys\nimport tempfile\nimport importlib.util\nfrom google.protobuf import json_format\nfrom google.protobuf import text_format"
            helpers_block = """
def compile_and_load_proto(proto_path, message_name):
    if not os.path.exists(proto_path):
        raise FileNotFoundError(f"Proto file not found: '{proto_path}'")
    temp_dir = tempfile.mkdtemp()
    proto_dir = os.path.abspath(os.path.dirname(proto_path))
    abs_proto_path = os.path.abspath(proto_path)
    proto_filename = os.path.basename(proto_path)
    try:
        from grpc_tools import protoc
        args = ['grpc_tools.protoc', f'-I{proto_dir}', f'--python_out={temp_dir}', abs_proto_path]
        code = protoc.main(args)
        if code != 0:
            raise RuntimeError(f"grpc_tools.protoc compilation failed with exit code {code}")
    except ImportError:
        import subprocess
        cmd = ['protoc', f'-I{proto_dir}', f'--python_out={temp_dir}', abs_proto_path]
        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)
        except (FileNotFoundError, subprocess.CalledProcessError) as e:
            raise RuntimeError("Failed to compile proto. Ensure grpcio-tools is installed or protoc is on PATH.")
    base_name = os.path.splitext(proto_filename)[0]
    pb2_path = os.path.join(temp_dir, f"{base_name}_pb2.py")
    module_name = f"dynamic_proto_{base_name}"
    spec = importlib.util.spec_from_file_location(module_name, pb2_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return getattr(module, message_name)
"""
            proto_path = kwargs.get("proto_path", "")
            message_name = kwargs.get("message_name", "")
            if proto_path:
                proto_path = os.path.abspath(proto_path).replace("\\", "\\\\")

            serialize_block = f"""def serialize(data, decoded=False):
    proto_path = {repr(proto_path)}
    message_name = {repr(message_name)}
    message_cls = compile_and_load_proto(proto_path, message_name)
    msg = message_cls()
    json_format.ParseDict(data, msg, ignore_unknown_fields=True)
    if decoded:
        return text_format.MessageToString(msg).encode('utf-8')
    return msg.SerializeToString()"""

            multi_file_block = """if not args.decoded:
    print("Error: Protobuf binary format does not support single-file output for multiple samples without --decoded.", file=sys.stderr)
    sys.exit(1)
samples = [generate_sample() for _ in range(args.count)]
parts = [serialize(s, decoded=True) for s in samples]
res = b"\\n---\\n".join(parts)
if args.output_file:
    with open(args.output_file, 'wb') as f:
        f.write(res)
else:
    sys.stdout.buffer.write(res)"""

        # Indent multi_file_block to match the nested template structure (16 spaces)
        indented_multi_file_block = indent_block(multi_file_block, 16)

        # Generate full standalone script code
        script_code = f"""# Generated standalone mock data generator script by DaaS
# Target Format: {format_name.upper()}

{imports_block}
{helpers_block}

def generate_sample() -> dict:
    \"\"\"Generates a single raw sample dictionary data.\"\"\"
    return {compiled_body}

{serialize_block}

def generate_serialized(decoded=False) -> bytes:
    \"\"\"Generates a single serialized sample as bytes.\"\"\"
    data = generate_sample()
    return serialize(data, decoded=decoded)

def generate_stream(count: int = 1, decoded=False):
    \"\"\"Yields serialized samples one by one.\"\"\"
    for _ in range(count):
        yield generate_serialized(decoded=decoded)

if __name__ == "__main__":
    import argparse
    import sys
    parser = argparse.ArgumentParser(description="Standalone Mock Data Generator")
    parser.add_argument("--count", "-c", type=int, default=1, help="Number of samples to generate")
    parser.add_argument("--output-file", "-o", type=str, help="Save output to single file")
    parser.add_argument("--output-dir", "-od", type=str, help="Save individual samples to directory")
    parser.add_argument("--decoded", "-d", action="store_true", help="Output raw decoded format instead of the target serialization format")
    args = parser.parse_args()

    if args.output_file and args.output_dir:
        print("Error: Cannot specify both --output-file and --output-dir", file=sys.stderr)
        sys.exit(1)

    if args.output_dir:
        import os
        os.makedirs(args.output_dir, exist_ok=True)
        base_name = "sample"
        ext = {repr(ext)}
        if args.decoded and {repr(format_name.lower())} == "protobuf":
            ext = "txt"
        for idx in range(1, args.count + 1):
            filepath = os.path.join(args.output_dir, f"{{base_name}}_{{idx}}.{{ext}}")
            with open(filepath, 'wb') as f:
                f.write(generate_serialized(decoded=args.decoded))
        print(f"Successfully generated {{args.count}} samples in '{{args.output_dir}}'")
    else:
        if args.count == 1:
            res = generate_serialized(decoded=args.decoded)
            if args.output_file:
                with open(args.output_file, 'wb') as f:
                    f.write(res)
            else:
                sys.stdout.buffer.write(res)
        else:
{indented_multi_file_block}
"""
        return script_code
