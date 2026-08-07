import sys
import os
import json
import click

from daas.core.registry import FormatterRegistry
from daas.core.exporter import ExporterRegistry
from daas.core.rules import RuleEngine
from daas.core.generator import TemplateGenerator
from daas.core.utils import load_json_file, compile_and_load_proto
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

@click.group()
@click.option('--verbose', '-v', is_flag=True, help="Enable verbose debug logging.")
def main(verbose) -> None:
    """DaaS: Data as a Service CLI tool for generating mock data based on templates."""
    DaaSLogger.setup(verbose)
    logger.debug("Logging initialized (verbose=%s).", verbose)

@main.command()
@click.option('--format', '-f', type=click.Choice(FormatterRegistry.list_formats(), case_sensitive=False), required=True, help="Target file format.")
@click.option('--input', '-i', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to input template file.")
@click.option('--rules', '-r', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to JSON file specifying custom field generation rules.")
@click.option('--output-file', '-o', type=click.Path(dir_okay=False), required=False, help="Path to write the generated output file.")
@click.option('--output-dir', '-od', type=click.Path(file_okay=False), required=False, help="Directory to save each generated sample as an individual file.")
@click.option('--proto', '-p', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to .proto file (required for protobuf).")
@click.option('--message', '-m', type=str, required=False, help="Name of Protobuf message (required for protobuf).")
@click.option('--count', '-c', type=int, default=1, show_default=True, help="Number of samples to generate.")
@click.option('--schema', '-s', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to JSON Schema (.json) or XML Schema (.xsd) for output validation.")
@click.option('--decoded', '-d', is_flag=True, help="Output raw decoded format instead of the target serialization format.")
def generate(format, input, rules, output_file, output_dir, proto, message, count, schema, decoded) -> None:
    """Generate mock data objects from a template file and generation rules."""
    format_lower = format.lower()
    logger.info("Starting generation process. Format: %s, Count: %d", format, count)
    
    # Input validation checks
    if output_file and output_dir:
        logger.error("Both output_file and output_dir options were specified.")
        raise click.UsageError("Cannot specify both --output-file / -o and --output-dir / -od.")

    if format_lower == "protobuf":
        if not proto:
            logger.error("Protobuf format selected but no proto file path (--proto) provided.")
            raise click.UsageError("Protobuf format requires --proto / -p path to be specified.")
        if not message:
            logger.error("Protobuf format selected but no message name (--message) provided.")
            raise click.UsageError("Protobuf format requires --message / -m type name to be specified.")
        if schema:
            logger.error("Protobuf format selected with a schema option.")
            raise click.UsageError("Protobuf format does not support --schema / -s. Use --proto for protobuf schemas.")
        if count > 1 and not output_dir and not decoded:
            logger.error("Protobuf format does not support multiple samples without --output-dir / -od.")
            raise click.UsageError("Protobuf format does not support outputting multiple samples to a single file or stdout stream. Use --output-dir / -od instead.")
    if format_lower == "csv":
        if schema:
            logger.error("CSV format selected with a schema option.")
            raise click.UsageError("CSV format does not support --schema / -s.")

    # 1. Load custom rules
    rules_dict = {}
    if rules:
        logger.info("Loading rules file from '%s'...", rules)
        try:
            rules_dict = load_json_file(rules)
            logger.debug("Successfully loaded %d rules from file.", len(rules_dict.get("rules", {})))
        except Exception as e:
            logger.error("Failed to load rules file '%s': %s", rules, e)
            click.echo(f"Error loading rules file: {e}", err=True)
            sys.exit(1)
    else:
        logger.info("No rules file provided. Only template fields will be generated as-is.")

    rule_engine = RuleEngine(rules_dict)
    generator = TemplateGenerator(rule_engine)
    
    try:
        formatter_cls = FormatterRegistry.get(format_lower)
        formatter = formatter_cls()
    except Exception as e:  # pragma: no cover
        logger.error("Failed to get formatter for format '%s': %s", format_lower, e)
        sys.exit(1)

    # 2. Parse/Load template dictionary
    template_dict = {}
    if input:
        logger.info("Loading input template from '%s'...", input)
        try:
            with open(input, "rb") as inf:
                raw_data = inf.read()
            
            # Protobuf can accept JSON template format or binary format
            if format_lower == "protobuf":
                try:
                    logger.debug("Attempting to parse input template as JSON for Protobuf...")
                    decoded_str = raw_data.decode("utf-8")
                    template_dict = json.loads(decoded_str)
                    logger.info("Parsed template file as JSON format for Protobuf successfully.")
                except Exception:
                    logger.debug("Could not parse as JSON. Deserializing template file as binary Protobuf...")
                    template_dict = formatter.deserialize(raw_data, proto_path=proto, message_name=message)
                    logger.info("Deserialized template file as binary Protobuf successfully.")
            else:
                logger.debug("Deserializing JSON template...")
                template_dict = formatter.deserialize(raw_data)
                logger.info("Deserialized JSON template successfully.")
        except Exception as e:
            logger.error("Failed to parse input template '%s': %s", input, e)
            click.echo(f"Error parsing input template: {e}", err=True)
            sys.exit(1)
    else:
        # Protobuf option: construct empty/default object dictionary if no template provided
        if format_lower == "protobuf":
            logger.info("No template provided. Constructing default Protobuf message instance as template...")
            from google.protobuf.json_format import MessageToDict
            try:
                msg_cls = compile_and_load_proto(proto, message)
                msg = msg_cls()
                template_dict = MessageToDict(msg, preserving_proto_field_name=True, always_print_fields_with_no_presence=True)
                logger.debug("Constructed default message structure: %s", template_dict)
            except Exception as e:
                logger.error("Failed to construct default protobuf template from proto: %s", e)
                click.echo(f"Error constructing default protobuf template: {e}", err=True)
                sys.exit(1)
        else:
            logger.error("No template provided for %s generator.", format_lower)
            raise click.UsageError(f"{format.upper()} format requires --input / -i template file.")

    # 3. Generate mock samples
    logger.info("Generating %d sample(s)...", count)
    samples = []
    for idx in range(1, count + 1):
        logger.debug("Generating sample %d/%d...", idx, count)
        samples.append(generator.generate(template_dict))
    logger.info("Successfully generated all mock samples.")

    # Optional Schema Validation
    if schema:
        logger.info("Performing optional schema validation on generated samples...")
        try:
            for sample in samples:
                formatter.validate_schema(sample, schema)
            logger.info("Successfully validated all generated samples.")
        except Exception as e:
            logger.error("Schema validation failed: %s", e)
            click.echo(f"Schema validation error: {e}", err=True)
            sys.exit(1)

    # 4. Format and save/print results
    if output_dir:
        logger.info("Saving %d sample(s) individually to directory '%s'...", count, output_dir)
        try:
            os.makedirs(output_dir, exist_ok=True)
        except Exception as e:
            logger.error("Failed to create output directory '%s': %s", output_dir, e)
            click.echo(f"Error creating output directory: {e}", err=True)
            sys.exit(1)
        
        if input:
            base_name = os.path.splitext(os.path.basename(input))[0]
        else:
            base_name = "sample"
            
        if format_lower == "protobuf":
            ext = "txt" if decoded else "bin"
        else:
            ext = format_lower
        
        for idx, sample in enumerate(samples, start=1):
            filename = f"{base_name}_{idx}.{ext}"
            filepath = os.path.join(output_dir, filename)
            logger.debug("Serializing and writing sample %d/%d to '%s'...", idx, count, filepath)
            try:
                if format_lower == "protobuf":
                    serialized_bytes = formatter.serialize(sample, proto_path=proto, message_name=message, decoded=decoded)
                else:
                    serialized_bytes = formatter.serialize(sample)
                with open(filepath, "wb") as outf:
                    outf.write(serialized_bytes)
            except Exception as e:
                logger.error("Failed to serialize or write sample %d: %s", idx, e)
                click.echo(f"Serialization/writing error for sample {idx}: {e}", err=True)
                sys.exit(1)
        
        logger.info("Successfully wrote all samples to directory '%s'.", output_dir)
        click.echo(f"Successfully generated {count} samples in {format_lower} format to '{output_dir}'.")

    else:
        to_serialize = samples[0] if count == 1 else samples
        
        logger.info("Serializing generated sample data...")
        try:
            if format_lower == "protobuf":
                if isinstance(to_serialize, list):
                    parts = []
                    for sample in to_serialize:
                        parts.append(formatter.serialize(sample, proto_path=proto, message_name=message, decoded=decoded))
                    serialized_bytes = b"\n---\n".join(parts)
                else:
                    serialized_bytes = formatter.serialize(to_serialize, proto_path=proto, message_name=message, decoded=decoded)
            else:
                serialized_bytes = formatter.serialize(to_serialize)
        except Exception as e:
            logger.error("Failed to serialize sample data: %s", e)
            click.echo(f"Serialization error: {e}", err=True)
            sys.exit(1)
            
        if output_file:
            logger.info("Writing output to file '%s'...", output_file)
            try:
                with open(output_file, "wb") as outf:
                    outf.write(serialized_bytes)
                logger.info("Successfully wrote output file '%s'.", output_file)
                click.echo(f"Successfully generated {count} sample(s) in {format_lower} format to '{output_file}'.")
            except Exception as e:
                logger.error("Failed to write output to file '%s': %s", output_file, e)
                click.echo(f"Error writing output file: {e}", err=True)
                sys.exit(1)
        else:
            if format_lower == "protobuf" and not decoded:
                sys.stdout.buffer.write(serialized_bytes)
            else:
                try:
                    click.echo(serialized_bytes.decode("utf-8"))
                except UnicodeDecodeError:  # pragma: no cover
                    sys.stdout.buffer.write(serialized_bytes)

@main.command()
@click.option('--format', '-f', type=click.Choice(FormatterRegistry.list_formats(), case_sensitive=False), required=True, help="Target data format to generate.")
@click.option('--input', '-i', type=click.Path(exists=True, dir_okay=False), required=True, help="Path to input template file.")
@click.option('--rules', '-r', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to JSON file specifying custom field generation rules.")
@click.option('--output-file', '-o', type=click.Path(dir_okay=False), required=False, help="Path to save the generated standalone script.")
@click.option('--proto', '-p', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to .proto file (required for protobuf format).")
@click.option('--message', '-m', type=str, required=False, help="Protobuf message name (required for protobuf format).")
@click.option('--target', '-t', type=click.Choice(ExporterRegistry.list_exporters(), case_sensitive=False), default='python', show_default=True, help="Target exporter format/language.")
def export(format, input, rules, output_file, proto, message, target) -> None:
    """Export a template and rules into a standalone generator script."""
    format_lower = format.lower()
    logger.info("Starting script export process. Format: %s, Target: %s", format, target)
    
    # 1. Protobuf checks
    if format_lower == "protobuf":
        if not proto:
            logger.error("Protobuf format selected but no proto file path (--proto) provided.")
            raise click.UsageError("Protobuf format requires --proto / -p path to be specified.")
        if not message:
            logger.error("Protobuf format selected but no message name (--message) provided.")
            raise click.UsageError("Protobuf format requires --message / -m type name to be specified.")

    # 2. Load rules
    rules_dict = {}
    if rules:
        logger.info("Loading rules file from '%s'...", rules)
        try:
            rules_dict = load_json_file(rules)
        except Exception as e:
            logger.error("Failed to load rules file: %s", e)
            click.echo(f"Error loading rules file: {e}", err=True)
            sys.exit(1)
            
    rule_engine = RuleEngine(rules_dict)

    # 3. Read input template
    logger.info("Loading input template from '%s'...", input)
    try:
        with open(input, "rb") as f:
            raw_data = f.read()
    except Exception as e:
        logger.error("Failed to read input template file: %s", e)
        click.echo(f"Error reading input template file: {e}", err=True)
        sys.exit(1)

    # 4. Deserialize template
    try:
        formatter_cls = FormatterRegistry.get(format_lower)
        formatter = formatter_cls()
        if format_lower == "protobuf":
            try:
                decoded_str = raw_data.decode("utf-8")
                template_data = json.loads(decoded_str)
            except Exception:
                template_data = formatter.deserialize(raw_data, proto_path=proto, message_name=message)
        else:
            template_data = formatter.deserialize(raw_data)
    except Exception as e:
        logger.error("Failed to deserialize input template: %s", e)
        click.echo(f"Error deserializing template: {e}", err=True)
        sys.exit(1)

    # 5. Get exporter
    try:
        exporter_cls = ExporterRegistry.get(target.lower())
        exporter = exporter_cls()
        
        raw_template_str = ""
        try:
            raw_template_str = raw_data.decode("utf-8")
        except Exception:
            pass

        script_code = exporter.export(
            template_data=template_data,
            rules=rule_engine,
            format_name=format_lower,
            raw_template=raw_template_str,
            proto_path=proto,
            message_name=message
        )
    except Exception as e:
        logger.error("Export compilation failed: %s", e)
        click.echo(f"Export error: {e}", err=True)
        sys.exit(1)

    # 6. Write output
    if output_file:
        base, _ = os.path.splitext(output_file)
        if target.lower() == "qaas":
            output_file = base + ".cs"
        else:
            output_file = base + ".py"
            
        logger.info("Writing exported file to '%s'...", output_file)
        try:
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(script_code)
            logger.info("Successfully wrote output file '%s'.", output_file)
            if target.lower() == "qaas":
                click.echo(f"Successfully exported C# generator class to '{output_file}'.")
            else:
                click.echo(f"Successfully exported standalone generator script to '{output_file}'.")
        except Exception as e:
            logger.error("Failed to write exported output: %s", e)
            click.echo(f"Error writing output file: {e}", err=True)
            sys.exit(1)
    else:
        click.echo(script_code)

if __name__ == '__main__':  # pragma: no cover
    main()
