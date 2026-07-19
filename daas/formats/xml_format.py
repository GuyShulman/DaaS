import xmltodict
from typing import Any
from daas.core.base import BaseFormatter
from daas.core.registry import FormatterRegistry
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

@FormatterRegistry.register("xml")
class XMLFormatter(BaseFormatter):
    def __init__(self):
        super().__init__()
        self.root_tag = "root"  # Default fallback

    def serialize(self, data: Any, **kwargs) -> bytes:
        """
        Serialize Python dict to XML formatted bytes.
        If the data is not wrapped in the root element tag, it wraps it automatically.
        """
        super().serialize(data, **kwargs)
        logger.debug("Serializing dict data to XML...")
        try:
            pretty = kwargs.get("pretty", True)
            
            # If data is a list, wrap under a plural root tag
            if isinstance(data, list):
                plural_tag = f"{self.root_tag}s" if self.root_tag != "root" else "records"
                wrapped = {plural_tag: {self.root_tag: data}}
            # If data is already wrapped under the correct root tag, use it as is.
            # Otherwise, wrap it under self.root_tag.
            elif isinstance(data, dict) and len(data) == 1 and list(data.keys())[0] == self.root_tag:
                wrapped = data
            else:
                wrapped = {self.root_tag: data}
                
            xml_str = xmltodict.unparse(wrapped, pretty=pretty)
            return xml_str.encode("utf-8")
        except Exception as e:
            logger.error("XML serialization failed: %s", e)
            raise

    def deserialize(self, data: bytes, **kwargs) -> Any:
        """
        Deserialize XML bytes back to Python dict, unwrapping the single root element
        so that field paths remain format-agnostic.
        """
        super().deserialize(data, **kwargs)
        logger.debug("Deserializing XML bytes to dict...")
        try:
            parsed = xmltodict.parse(data.decode("utf-8"))
            if isinstance(parsed, dict) and len(parsed) == 1:
                self.root_tag = list(parsed.keys())[0]
                logger.debug("Detected XML root element tag: '%s'. Unwrapping contents.", self.root_tag)
                return parsed[self.root_tag]
            return parsed
        except Exception as e:
            logger.error("XML deserialization failed: %s", e)
            raise

    def validate_schema(self, data: Any, schema_path: str) -> None:
        """
        Validate XML data against an XSD schema file.
        data can be either bytes (serialized XML), string, or a dictionary.
        """
        logger.info("Validating XML data against XSD schema '%s'...", schema_path)
        try:
            import xmlschema
            if isinstance(data, dict):
                logger.debug("Validating parsed dictionary by serializing it to XML bytes first...")
                xml_bytes = self.serialize(data)
            elif isinstance(data, bytes):
                xml_bytes = data
            elif isinstance(data, str):
                xml_bytes = data.encode("utf-8")
            else:
                raise TypeError("XML data to validate must be bytes, string, or dictionary.")
                
            xsd = xmlschema.XMLSchema(schema_path)
            xsd.validate(xml_bytes.decode("utf-8"))
            logger.info("XML schema validation succeeded.")
        except Exception as e:
            logger.error("XML schema validation failed: %s", e)
            raise
