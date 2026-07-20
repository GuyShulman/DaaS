import csv
import io
from typing import Any, List, Dict
from daas.core.base import BaseFormatter
from daas.core.registry import FormatterRegistry
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

def flatten_dict(d: Any, parent_key: str = '', sep: str = '.') -> Dict[str, Any]:
    """
    Recursively flattens a nested dictionary using a separator.
    e.g. {"profile": {"age": 25}} -> {"profile.age": 25}
    """
    items = []
    for k, v in d.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else k
        if isinstance(v, dict):
            items.extend(flatten_dict(v, new_key, sep=sep).items())
        else:
            items.append((new_key, v))
    return dict(items)

def unflatten_dict(d: Dict[str, Any], sep: str = '.') -> Dict[str, Any]:
    """
    Unflattens a flat dictionary back into its nested representation.
    e.g. {"profile.age": "25"} -> {"profile": {"age": "25"}}
    """
    result = {}
    for key, value in d.items():
        parts = key.split(sep)
        target = result
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = value
    return result

@FormatterRegistry.register("csv")
class CSVFormatter(BaseFormatter):
    def serialize(self, data: Any, **kwargs) -> bytes:
        """
        Serialize Python dict or list of dicts to CSV formatted bytes.
        """
        super().serialize(data, **kwargs)
        logger.debug("Serializing data to CSV...")
        try:
            if isinstance(data, dict):
                rows = [data]
            elif isinstance(data, list):
                rows = data
            else:
                raise TypeError("CSV serialization requires a dictionary or a list of dictionaries.")

            if not rows:
                return b""

            flat_rows = [flatten_dict(row) for row in rows]

            # Collect all unique headers across all rows
            headers = []
            for r in flat_rows:
                for k in r.keys():
                    if k not in headers:
                        headers.append(k)

            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=headers, lineterminator='\n')
            writer.writeheader()
            for r in flat_rows:
                writer.writerow(r)

            return output.getvalue().encode("utf-8")
        except Exception as e:
            logger.error("CSV serialization failed: %s", e)
            raise

    def deserialize(self, data: bytes, **kwargs) -> Any:
        """
        Deserialize CSV bytes to unflattened Python dict(s).
        """
        super().deserialize(data, **kwargs)
        logger.debug("Deserializing CSV bytes...")
        try:
            csv_str = data.decode("utf-8")
            input_stream = io.StringIO(csv_str)
            reader = csv.DictReader(input_stream)
            
            rows = []
            for row in reader:
                rows.append(unflatten_dict(row))

            if len(rows) == 1:
                return rows[0]
            return rows
        except Exception as e:
            logger.error("CSV deserialization failed: %s", e)
            raise

    def validate_schema(self, data: Any, schema_path: str) -> None:
        """
        CSV format does not support schema validation.
        """
        logger.error("CSV format does not support schema validation.")
        raise ValueError("CSV format does not support schema validation.")
