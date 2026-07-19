import sys
import os
import json
import click

from daas.core.registry import FormatterRegistry
from daas.core.rules import RuleEngine
from daas.core.generator import TemplateGenerator
from daas.core.utils import load_json_file, compile_and_load_proto
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

@click.group()
@click.option('--verbose', '-v', is_flag=True, help="Enable verbose debug logging.")
def main(verbose):
    """DaaS: Data as a Service CLI tool for generating mock data based on templates."""
    DaaSLogger.setup(verbose)
    logger.debug("Logging initialized (verbose=%s).", verbose)

@main.command()
@click.option('--format', '-f', type=click.Choice(FormatterRegistry.list_formats(), case_sensitive=False), required=True, help="Target file format.")
@click.option('--input', '-i', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to input template file.")
@click.option('--rules', '-r', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to JSON file specifying custom field generation rules.")
@click.option('--output', '-o', type=click.Path(dir_okay=False), required=False, help="Path to write the generated output file.")
@click.option('--proto', '-p', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to .proto file (required for protobuf).")
@click.option('--message', '-m', type=str, required=False, help="Name of Protobuf message (required for protobuf).")
@click.option('--count', '-c', type=int, default=1, show_default=True, help="Number of samples to generate.")
@click.option('--schema', '-s', type=click.Path(exists=True, dir_okay=False), required=False, help="Path to JSON Schema (.json) or XML Schema (.xsd) for output validation.")
def generate(format, input, rules, output, proto, message, count, schema):
    """Generate mock data objects from a template file and generation rules."""
    format_lower = format.lower()
    logger.info("Starting generation process. Format: %s, Count: %d", format, count)
    
    # Input validation checks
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
    if count == 1:
        single_sample = samples[0]
        logger.info("Serializing generated sample...")
        try:
            if format_lower == "protobuf":
                serialized_bytes = formatter.serialize(single_sample, proto_path=proto, message_name=message)
            else:
                serialized_bytes = formatter.serialize(single_sample)
        except Exception as e:
            logger.error("Failed to serialize sample: %s", e)
            click.echo(f"Serialization error: {e}", err=True)
            sys.exit(1)

        if output:
            logger.info("Writing output to '%s'...", output)
            try:
                with open(output, "wb") as outf:
                    outf.write(serialized_bytes)
                logger.info("Successfully wrote output file '%s'.", output)
                click.echo(f"Successfully generated 1 sample in {format_lower} format to '{output}'.")
            except Exception as e:
                logger.error("Failed to write output to file '%s': %s", output, e)
                click.echo(f"Error writing output file: {e}", err=True)
                sys.exit(1)
        else:
            if format_lower == "protobuf":
                logger.error("Attempted to print binary Protobuf directly to console (stdout).")
                click.echo("Cannot print binary Protobuf directly to stdout. Please specify --output / -o file path.")
                sys.exit(1)
            else:
                logger.debug("Printing generated JSON to console.")
                click.echo(serialized_bytes.decode("utf-8"))
    else:
        if format_lower == "protobuf":
            if not output:
                logger.error("Attempted to generate multiple Protobuf files without specifying --output / -o path.")
                click.echo("For multiple Protobuf samples, --output / -o is required to write indexed files.", err=True)
                sys.exit(1)
            
            dir_name = os.path.dirname(output)
            base_name = os.path.basename(output)
            name_part, ext_part = os.path.splitext(base_name)
            logger.info("Writing multiple Protobuf binary outputs to '%s' with index suffixes...", dir_name or ".")
            
            for idx, sample in enumerate(samples, start=1):
                indexed_filename = f"{name_part}_{idx}{ext_part}"
                indexed_path = os.path.join(dir_name, indexed_filename) if dir_name else indexed_filename
                logger.debug("Writing sample %d to '%s'...", idx, indexed_path)
                try:
                    serialized_bytes = formatter.serialize(sample, proto_path=proto, message_name=message)
                    with open(indexed_path, "wb") as outf:
                        outf.write(serialized_bytes)
                except Exception as e:
                    logger.error("Failed to serialize or write sample %d: %s", idx, e)
                    click.echo(f"Serialization/writing error for sample {idx}: {e}", err=True)
                    sys.exit(1)
            logger.info("Successfully wrote all multiple Protobuf indexed output files.")
            click.echo(f"Successfully generated {count} samples to files matching '{name_part}_<idx>{ext_part}'.")
        else:
            logger.info("Serializing list of generated %s samples...", format.upper())
            try:
                serialized_bytes = formatter.serialize(samples)
            except Exception as e:
                logger.error("Failed to serialize list of samples: %s", e)
                click.echo(f"Serialization error: {e}", err=True)
                sys.exit(1)

            if output:
                logger.info("Writing %s output to '%s'...", format.upper(), output)
                try:
                    with open(output, "wb") as outf:
                        outf.write(serialized_bytes)
                    logger.info("Successfully wrote %s output file '%s'.", format.upper(), output)
                    click.echo(f"Successfully generated {count} samples in {format_lower} format to '{output}'.")
                except Exception as e:
                    logger.error("Failed to write %s output to file '%s': %s", format.upper(), output, e)
                    click.echo(f"Error writing output file: {e}", err=True)
                    sys.exit(1)
            else:
                logger.debug("Printing multiple generated %s samples array to console.", format.upper())
                click.echo(serialized_bytes.decode("utf-8"))

if __name__ == '__main__':  # pragma: no cover
    main()
