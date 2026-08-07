import os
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
                if rule_type in ("constant", "value"):
                    return repr(rule["value"])
                elif rule_type == "range":
                    min_val = rule["min"]
                    max_val = rule["max"]
                    if isinstance(min_val, float) or isinstance(max_val, float):
                        return f"random.uniform({min_val}, {max_val})"
                    else:
                        return f"random.randint({min_val}, {max_val})"
                elif rule_type == "choices":
                    choices = rule.get("choices", [])
                    return f"random.choice({repr(choices)})"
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

@ExporterRegistry.register("qaas")
class QaasCsharpExporter(BaseExporter):
    def export(self, template_data: Any, rules: Any, format_name: str, **kwargs) -> str:
        fmt = format_name.lower()
        if fmt not in ("json", "xml", "csv", "protobuf"):
            raise ValueError(f"Unsupported format for QaaS exporter: {format_name}")

        if fmt == "xml":
            parser_type_str = "JsonParserType.Xml"
            gen_namespace_suffix = "XmlGenerators"
            extra_import_str = "using System.Xml.Linq;\n"
        elif fmt == "csv":
            parser_type_str = "JsonParserType.Csv"
            gen_namespace_suffix = "CsvGenerators"
            extra_import_str = "using System.Text;\n"
        elif fmt == "protobuf":
            parser_type_str = "JsonParserType.ProtobufMessage"
            gen_namespace_suffix = "ProtobufGenerators"
            proto_ns = kwargs.get("proto_namespace") or "QaaS.Common.Generators.ProtobufMessages"
            extra_import_str = f"using Google.Protobuf;\nusing {proto_ns};\n"
        else:
            parser_type_str = "JsonParserType.Json"
            gen_namespace_suffix = "JsonGenerators"
            extra_import_str = "using System.Text.Json.Nodes;\n"

        def to_pascal_case(path: str) -> str:
            clean_path = path.replace("[]", "").replace("[", "").replace("]", "")
            parts = clean_path.replace("_", ".").replace("-", ".").split(".")
            res = "".join(p.capitalize() for p in parts if p)
            return res if res else "Value"

        def map_type(val: Any) -> str:
            if isinstance(val, bool):
                return "bool"
            elif isinstance(val, int):
                return "int"
            elif isinstance(val, float):
                return "double"
            else:
                return "string"

        def format_csharp_val(val: Any) -> str:
            if isinstance(val, bool):
                return "true" if val else "false"
            elif isinstance(val, int):
                return str(val)
            elif isinstance(val, float):
                return f"{val:g}"
            elif val is None:
                return "null"
            else:
                escaped = str(val).replace('"', '\\"')
                return f'"{escaped}"'

        properties = []
        added_props = set()

        def get_leaf_csharp_expr(rule: Any, default_val: Any, prop_name: str) -> str:
            if rule and rule.get("type") in ("constant", "value"):
                prop_type = map_type(rule["value"])
                if prop_name not in added_props:
                    added_props.add(prop_name)
                    properties.append(f"        public {prop_type} {prop_name} {{ get; set; }} = {format_csharp_val(rule['value'])};")
                return f"Configuration.{prop_name}"
            elif rule and rule.get("type") == "range":
                min_val = rule["min"]
                max_val = rule["max"]
                prop_type = "double" if (isinstance(min_val, float) or isinstance(max_val, float)) else "int"
                min_prop = f"{prop_name}Min"
                max_prop = f"{prop_name}Max"
                if min_prop not in added_props:
                    added_props.add(min_prop)
                    added_props.add(max_prop)
                    properties.append(f"        public {prop_type} {min_prop} {{ get; set; }} = {format_csharp_val(min_val)};")
                    properties.append(f"        public {prop_type} {max_prop} {{ get; set; }} = {format_csharp_val(max_val)};")
                if prop_type == "double":
                    return f"Random.Shared.NextDouble() * (Configuration.{max_prop} - Configuration.{min_prop}) + Configuration.{min_prop}"
                else:
                    return f"Random.Shared.Next(Configuration.{min_prop}, Configuration.{max_prop} + 1)"
            elif rule and rule.get("type") == "choices":
                choices = rule.get("choices", [])
                formatted_choices = ", ".join(format_csharp_val(c) for c in choices)
                choices_prop = f"{prop_name}Choices"
                if choices_prop not in added_props:
                    added_props.add(choices_prop)
                    properties.append(f"        public string[] {choices_prop} {{ get; set; }} = new[] {{ {formatted_choices} }};")
                return f"Configuration.{choices_prop}[Random.Shared.Next(Configuration.{choices_prop}.Length)]"
            elif rule and rule.get("type") == "faker":
                provider = rule["provider"]
                if prop_name not in added_props:
                    added_props.add(prop_name)
                    properties.append(f"        public string {prop_name} {{ get; set; }} = \"\";")
                return f"!string.IsNullOrEmpty(Configuration.{prop_name}) ? Configuration.{prop_name} : GetMockFakerValue(\"{provider}\")"
            else:
                prop_type = map_type(default_val)
                if prop_name not in added_props:
                    added_props.add(prop_name)
                    properties.append(f"        public {prop_type} {prop_name} {{ get; set; }} = {format_csharp_val(default_val)};")
                return f"Configuration.{prop_name}"

        def walk_json(node: Any, path: str, var_name: str, indent_level: int) -> List[str]:
            lines = []
            if isinstance(node, dict):
                for k, v in node.items():
                    next_path = f"{path}.{k}" if path else k
                    if isinstance(v, dict):
                        child_var = f"{var_name}_{k.replace('-', '_').replace('.', '_')}"
                        lines.append(f"{' ' * indent_level}var {child_var} = new JsonObject();")
                        lines.extend(walk_json(v, next_path, child_var, indent_level))
                        lines.append(f"{' ' * indent_level}{var_name}[\"{k}\"] = {child_var};")
                    elif isinstance(v, list):
                        child_var = f"{var_name}_{k.replace('-', '_').replace('.', '_')}"
                        lines.append(f"{' ' * indent_level}var {child_var} = new JsonArray();")
                        lines.extend(walk_json(v, next_path, child_var, indent_level))
                        lines.append(f"{' ' * indent_level}{var_name}[\"{k}\"] = {child_var};")
                    else:
                        prop_name = to_pascal_case(next_path)
                        rule = rules.get_rule(next_path)
                        val_expr = get_leaf_csharp_expr(rule, v, prop_name)
                        lines.append(f"{' ' * indent_level}{var_name}[\"{k}\"] = {val_expr};")
            elif isinstance(node, list):
                if not node:
                    return []
                elem_template = node[0]
                prop_name = to_pascal_case(path) + "Count"
                array_rule = rules.get_rule(path)
                length_default = len(node)
                if array_rule:
                    if "length" in array_rule:
                        length_default = array_rule["length"]
                    elif "min_items" in array_rule and "max_items" in array_rule:
                        length_default = array_rule["max_items"]
                if prop_name not in added_props:
                    added_props.add(prop_name)
                    properties.append(f"        public int {prop_name} {{ get; set; }} = {length_default};")
                
                loop_var = f"i_{var_name}"
                lines.append(f"{' ' * indent_level}for (int {loop_var} = 0; {loop_var} < Configuration.{prop_name}; {loop_var}++)")
                lines.append(f"{' ' * indent_level}{{")
                
                if isinstance(elem_template, dict):
                    child_var = f"item_{var_name}"
                    lines.append(f"{' ' * (indent_level + 4)}var {child_var} = new JsonObject();")
                    lines.extend(walk_json(elem_template, f"{path}[]", child_var, indent_level + 4))
                    lines.append(f"{' ' * (indent_level + 4)}{var_name}.Add({child_var});")
                elif isinstance(elem_template, list):
                    child_var = f"item_{var_name}"
                    lines.append(f"{' ' * (indent_level + 4)}var {child_var} = new JsonArray();")
                    lines.extend(walk_json(elem_template, f"{path}[]", child_var, indent_level + 4))
                    lines.append(f"{' ' * (indent_level + 4)}{var_name}.Add({child_var});")
                else:
                    leaf_prop_name = to_pascal_case(path) + "Item"
                    leaf_rule = rules.get_rule(f"{path}[]")
                    val_expr = get_leaf_csharp_expr(leaf_rule, elem_template, leaf_prop_name)
                    lines.append(f"{' ' * (indent_level + 4)}{var_name}.Add({val_expr});")
                lines.append(f"{' ' * indent_level}}}")
            return lines

        def walk_xml(node: Any, path: str, parent_var: str, indent_level: int) -> List[str]:
            lines = []
            if isinstance(node, dict):
                for k, v in node.items():
                    next_path = f"{path}.{k}" if path else k
                    elem_var = f"elem_{k.replace('-', '_').replace('.', '_')}"
                    prop_name = to_pascal_case(next_path)
                    rule = rules.get_rule(next_path)
                    
                    if isinstance(v, dict):
                        lines.append(f"{' ' * indent_level}var {elem_var} = new XElement(\"{k}\");")
                        lines.extend(walk_xml(v, next_path, elem_var, indent_level))
                        lines.append(f"{' ' * indent_level}{parent_var}.Add({elem_var});")
                    elif isinstance(v, list):
                        if not v:
                            continue
                        elem_template = v[0]
                        array_rule = rules.get_rule(next_path)
                        length_default = len(v)
                        if array_rule:
                            if "length" in array_rule:
                                length_default = array_rule["length"]
                            elif "min_items" in array_rule and "max_items" in array_rule:
                                length_default = array_rule["max_items"]
                        count_prop = prop_name + "Count"
                        if count_prop not in added_props:
                            added_props.add(count_prop)
                            properties.append(f"        public int {count_prop} {{ get; set; }} = {length_default};")
                        
                        loop_var = f"i_{elem_var}"
                        lines.append(f"{' ' * indent_level}for (int {loop_var} = 0; {loop_var} < Configuration.{count_prop}; {loop_var}++)")
                        lines.append(f"{' ' * indent_level}{{")
                        
                        if isinstance(elem_template, dict):
                            child_var = f"item_{elem_var}"
                            lines.append(f"{' ' * (indent_level + 4)}var {child_var} = new XElement(\"{k}\");")
                            lines.extend(walk_xml(elem_template, f"{next_path}[]", child_var, indent_level + 4))
                            lines.append(f"{' ' * (indent_level + 4)}{parent_var}.Add({child_var});")
                        else:
                            leaf_prop_name = prop_name + "Item"
                            leaf_rule = rules.get_rule(f"{next_path}[]")
                            val_expr = get_leaf_csharp_expr(leaf_rule, elem_template, leaf_prop_name)
                            lines.append(f"{' ' * (indent_level + 4)}{parent_var}.Add(new XElement(\"{k}\", {val_expr}));")
                        lines.append(f"{' ' * indent_level}}}")
                    else:
                        val_expr = get_leaf_csharp_expr(rule, v, prop_name)
                        lines.append(f"{' ' * indent_level}{parent_var}.Add(new XElement(\"{k}\", {val_expr}));")
            return lines

        def walk_proto(node: Any, path: str, var_name: str, indent_level: int) -> List[str]:
            lines = []
            if isinstance(node, dict):
                for k, v in node.items():
                    next_path = f"{path}.{k}" if path else k
                    field_prop = to_pascal_case(k)
                    prop_name = to_pascal_case(next_path)
                    rule = rules.get_rule(next_path)
                    
                    if isinstance(v, dict):
                        child_class = to_pascal_case(k)
                        child_var = f"child_{k.replace('-', '_').replace('.', '_')}"
                        lines.append(f"{' ' * indent_level}var {child_var} = new {child_class}();")
                        lines.extend(walk_proto(v, next_path, child_var, indent_level))
                        lines.append(f"{' ' * indent_level}{var_name}.{field_prop} = {child_var};")
                    elif isinstance(v, list):
                        if not v:
                            continue
                        elem_template = v[0]
                        array_rule = rules.get_rule(next_path)
                        length_default = len(v)
                        if array_rule:
                            if "length" in array_rule:
                                length_default = array_rule["length"]
                            elif "min_items" in array_rule and "max_items" in array_rule:
                                length_default = array_rule["max_items"]
                        count_prop = prop_name + "Count"
                        if count_prop not in added_props:
                            added_props.add(count_prop)
                            properties.append(f"        public int {count_prop} {{ get; set; }} = {length_default};")
                        
                        loop_var = f"i_{var_name}_{field_prop}"
                        lines.append(f"{' ' * indent_level}for (int {loop_var} = 0; {loop_var} < Configuration.{count_prop}; {loop_var}++)")
                        lines.append(f"{' ' * indent_level}{{")
                        
                        if isinstance(elem_template, dict):
                            child_class = to_pascal_case(k)
                            child_var = f"item_{field_prop}"
                            lines.append(f"{' ' * (indent_level + 4)}var {child_var} = new {child_class}();")
                            lines.extend(walk_proto(elem_template, f"{next_path}[]", child_var, indent_level + 4))
                            lines.append(f"{' ' * (indent_level + 4)}{var_name}.{field_prop}.Add({child_var});")
                        else:
                            leaf_prop_name = prop_name + "Item"
                            leaf_rule = rules.get_rule(f"{next_path}[]")
                            val_expr = get_leaf_csharp_expr(leaf_rule, elem_template, leaf_prop_name)
                            lines.append(f"{' ' * (indent_level + 4)}{var_name}.{field_prop}.Add({val_expr});")
                        lines.append(f"{' ' * indent_level}}}")
                    else:
                        val_expr = get_leaf_csharp_expr(rule, v, prop_name)
                        lines.append(f"{' ' * indent_level}{var_name}.{field_prop} = {val_expr};")
            return lines

        def walk_csv(node: Any, path: str = "") -> List[tuple]:
            items = []
            if isinstance(node, dict):
                for k, v in node.items():
                    next_path = f"{path}.{k}" if path else k
                    if isinstance(v, dict):
                        items.extend(walk_csv(v, next_path))
                    elif isinstance(v, list):
                        if v:
                            items.extend(walk_csv(v[0], f"{next_path}[]"))
                    else:
                        prop_name = to_pascal_case(next_path)
                        rule = rules.get_rule(next_path)
                        val_expr = get_leaf_csharp_expr(rule, v, prop_name)
                        items.append((next_path, val_expr))
            elif isinstance(node, list):
                if node:
                    items.extend(walk_csv(node[0], path))
            else:
                prop_name = to_pascal_case(path)
                rule = rules.get_rule(path)
                val_expr = get_leaf_csharp_expr(rule, node, prop_name)
                items.append((path or "value", val_expr))
            return items

        body_lines = []
        if fmt == "xml":
            root_tag = "root"
            if kwargs.get("raw_template"):
                try:
                    import xml.etree.ElementTree as ET
                    root = ET.fromstring(kwargs["raw_template"])
                    root_tag = root.tag
                except Exception:
                    pass

            if isinstance(template_data, dict):
                if len(template_data) == 1 and list(template_data.keys())[0] == root_tag:
                    root_key = list(template_data.keys())[0]
                    body_lines.append(f'                var rootNode = new XElement("{root_key}");')
                    body_lines.extend(walk_xml(template_data[root_key], "", "rootNode", 16))
                    body_lines.append("                yield return new Data<object> { Body = rootNode.ToString() };")
                else:
                    body_lines.append(f'                var rootNode = new XElement("{root_tag}");')
                    body_lines.extend(walk_xml(template_data, "", "rootNode", 16))
                    body_lines.append("                yield return new Data<object> { Body = rootNode.ToString() };")
            elif isinstance(template_data, list):
                plural_tag = f"{root_tag}s" if root_tag != "root" else "records"
                body_lines.append(f'                var rootNode = new XElement("{plural_tag}");')
                count_prop = "RootItemCount"
                if count_prop not in added_props:
                    added_props.add(count_prop)
                    properties.append(f"        public int {count_prop} {{ get; set; }} = {len(template_data)};")
                body_lines.append(f"                for (int i_root = 0; i_root < Configuration.{count_prop}; i_root++)")
                body_lines.append("                {")
                elem_tmpl = template_data[0] if template_data else {}
                if isinstance(elem_tmpl, dict):
                    body_lines.append(f'                    var itemNode = new XElement("{root_tag}");')
                    body_lines.extend(walk_xml(elem_tmpl, "[]", "itemNode", 20))
                    body_lines.append("                    rootNode.Add(itemNode);")
                else:
                    leaf_rule = rules.get_rule("[]")
                    val_expr = get_leaf_csharp_expr(leaf_rule, elem_tmpl, "RootItem")
                    body_lines.append(f'                    rootNode.Add(new XElement("{root_tag}", {val_expr}));')
                body_lines.append("                }")
                body_lines.append("                yield return new Data<object> { Body = rootNode.ToString() };")
            else:
                body_lines.append(f'                var rootNode = new XElement("{root_tag}", {get_leaf_csharp_expr(rules.get_rule(""), template_data, "Value")});')
                body_lines.append("                yield return new Data<object> { Body = rootNode.ToString() };")

        elif fmt == "csv":
            csv_fields = walk_csv(template_data)
            header_str = ",".join(f[0] for f in csv_fields)
            body_lines.append("                var sb = new StringBuilder();")
            body_lines.append(f'                sb.AppendLine("{header_str}");')
            if csv_fields:
                expr_parts = [f"({f[1]})" for f in csv_fields]
                val_concat = ' + "," + '.join(expr_parts)
                body_lines.append(f'                sb.AppendLine({val_concat});')
            body_lines.append("                yield return new Data<object> { Body = sb.ToString() };")

        elif fmt == "protobuf":
            msg_class = to_pascal_case(kwargs.get("message_name") or "User")
            if isinstance(template_data, dict):
                body_lines.append(f"                var rootNode = new {msg_class}();")
                body_lines.extend(walk_proto(template_data, "", "rootNode", 16))
                body_lines.append("                yield return new Data<object> { Body = rootNode };")
            elif isinstance(template_data, list):
                count_prop = "RootItemCount"
                if count_prop not in added_props:
                    added_props.add(count_prop)
                    properties.append(f"        public int {count_prop} {{ get; set; }} = {len(template_data)};")
                body_lines.append(f"                for (int i_root = 0; i_root < Configuration.{count_prop}; i_root++)")
                body_lines.append("                {")
                elem_tmpl = template_data[0] if template_data else {}
                if isinstance(elem_tmpl, dict):
                    body_lines.append(f"                    var itemNode = new {msg_class}();")
                    body_lines.extend(walk_proto(elem_tmpl, "[]", "itemNode", 20))
                    body_lines.append("                    yield return new Data<object> { Body = itemNode };")
                else:
                    body_lines.append(f"                    var itemNode = new {msg_class}();")
                    leaf_rule = rules.get_rule("[]")
                    val_expr = get_leaf_csharp_expr(leaf_rule, elem_tmpl, "Value")
                    body_lines.append(f"                    itemNode.Value = {val_expr};")
                    body_lines.append("                    yield return new Data<object> { Body = itemNode };")
                body_lines.append("                }")
            else:
                body_lines.append(f"                var rootNode = new {msg_class}();")
                body_lines.append(f'                rootNode.Value = {get_leaf_csharp_expr(rules.get_rule(""), template_data, "Value")};')
                body_lines.append("                yield return new Data<object> { Body = rootNode };")

        else:  # json
            var_name = "rootNode"
            if isinstance(template_data, dict):
                body_lines.append("                var rootNode = new JsonObject();")
                body_lines.extend(walk_json(template_data, "", var_name, 16))
                body_lines.append("                yield return new Data<object> { Body = rootNode };")
            elif isinstance(template_data, list):
                body_lines.append("                var rootNode = new JsonArray();")
                body_lines.extend(walk_json(template_data, "", var_name, 16))
                body_lines.append("                yield return new Data<object> { Body = rootNode };")
            else:
                body_lines.append(f"                yield return new Data<object> {{ Body = JsonValue.Create({format_csharp_val(template_data)}) }};")

        properties_str = "\n".join(properties)
        body_str = "\n".join(body_lines)

        csharp_code = f"""// === 1. ConfigurationObjects/TemplateGeneratorConfiguration.cs ===
using System.ComponentModel.DataAnnotations;
using QaaS.Common.Generators.ConfigurationObjects.JsonConfigurations;

namespace QaaS.Common.Generators.ConfigurationObjects
{{
    public record TemplateGeneratorConfiguration : JsonConfiguration
    {{
        public TemplateGeneratorConfiguration()
        {{
            OutputObjectType = {parser_type_str};
        }}

{properties_str}
    }}
}}

// === 2. {gen_namespace_suffix}/TemplateGenerator.cs ===
using System;
using System.Collections.Generic;
using System.Collections.Immutable;
{extra_import_str}using QaaS.Framework.SDK;
using QaaS.Framework.SDK.DataSourceObjects;
using QaaS.Framework.SDK.Hooks.Generator;
using QaaS.Framework.SDK.Session.DataObjects;
using QaaS.Common.Generators.ConfigurationObjects;

namespace QaaS.Common.Generators.{gen_namespace_suffix}
{{
    public class TemplateGenerator : BaseGenerator<TemplateGeneratorConfiguration>
    {{
        public override IEnumerable<Data<object>> Generate(
            IImmutableList<SessionData> sessionDataList,
            IImmutableList<DataSource> dataSourceList)
        {{
            var count = Configuration.Count ?? 1;
            for (int i = 0; i < count; i++)
            {{
{body_str}
            }}
        }}

        private static string GetMockFakerValue(string provider)
        {{
            var random = Random.Shared;
            switch (provider.ToLower())
            {{
                case "name":
                case "first_name":
                case "last_name":
                    var names = new[] {{ "John Doe", "Jane Smith", "Alice Johnson", "Bob Brown", "Charlie Davis" }};
                    return names[random.Next(names.Length)];
                case "email":
                case "free_email":
                case "company_email":
                    var emails = new[] {{ "john.doe@example.com", "jane.smith@example.com", "alice.j@example.com", "bob.b@example.com" }};
                    return emails[random.Next(emails.Length)];
                case "phone_number":
                    return $"+1-555-{{random.Next(100, 999)}}-{{random.Next(1000, 9999)}}";
                case "company":
                    var companies = new[] {{ "Acme Corp", "Globex Corporation", "Initech", "Umbrella Corp", "Vehement Capital" }};
                    return companies[random.Next(companies.Length)];
                case "city":
                    var cities = new[] {{ "New York", "Los Angeles", "Chicago", "Houston", "Phoenix" }};
                    return cities[random.Next(cities.Length)];
                case "country":
                    var countries = new[] {{ "United States", "Canada", "United Kingdom", "Germany", "Australia" }};
                    return countries[random.Next(countries.Length)];
                default:
                    return $"mock_{{provider}}_{{random.Next(1000, 9999)}}";
            }}
        }}
    }}
}}

// === 3. Tests/TemplateGeneratorTests.cs ===
using NUnit.Framework;
using System.Collections.Immutable;
using QaaS.Framework.SDK.DataSourceObjects;
using QaaS.Framework.SDK.Session.DataObjects;
using QaaS.Common.Generators.{gen_namespace_suffix};
using QaaS.Common.Generators.ConfigurationObjects;

namespace QaaS.Common.Generators.Tests
{{
    [TestFixture]
    public class TemplateGeneratorTests
    {{
        [Test]
        public void TestGenerate_WithDefaultConfiguration_ReturnsValidNode()
        {{
            var generator = new TemplateGenerator();
            generator.Configuration = new TemplateGeneratorConfiguration {{ Count = 1 }};
            
            var result = generator.Generate(
                ImmutableList<SessionData>.Empty,
                ImmutableList<DataSource>.Empty
            );
            
            Assert.That(result, Is.Not.Null);
            var list = System.Linq.Enumerable.ToList(result);
            Assert.That(list, Is.Not.Empty);
            Assert.That(list[0].Body, Is.Not.Null);
        }}
    }}
}}
"""
        return csharp_code

