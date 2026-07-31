from typing import Any
from google.protobuf import json_format
from daas.core.base import BaseFormatter
from daas.core.registry import FormatterRegistry
from daas.core.utils import compile_and_load_proto
from daas.core.logger import DaaSLogger

logger = DaaSLogger.get(__name__)

@FormatterRegistry.register("protobuf")
class ProtobufFormatter(BaseFormatter):
    def serialize(self, data: Any, **kwargs) -> bytes:
        """
        Serialize Python dict to Protobuf binary bytes.
        Requires 'proto_path' and 'message_name' in kwargs.
        """
        super().serialize(data, **kwargs)
        proto_path = kwargs.get("proto_path")
        message_name = kwargs.get("message_name")
        if not proto_path or not message_name:
            err_msg = "Protobuf serialization requires both 'proto_path' and 'message_name' kwargs."
            logger.error(err_msg)
            raise ValueError(err_msg)

        logger.info("Serializing dictionary data to Protobuf message '%s' using schema '%s'...", message_name, proto_path)
        try:
            message_cls = compile_and_load_proto(proto_path, message_name)
            msg = message_cls()
            
            # Populate the protobuf message from Python dict
            logger.debug("Populating Protobuf message from dictionary...")
            json_format.ParseDict(data, msg, ignore_unknown_fields=True)
            
            decoded = kwargs.get("decoded", False)
            if decoded:
                from google.protobuf import text_format
                serialized = text_format.MessageToString(msg).encode('utf-8')
                logger.debug("Successfully serialized Protobuf message in TextFormat. Size: %d bytes.", len(serialized))
            else:
                serialized = msg.SerializeToString()
                logger.debug("Successfully serialized Protobuf message. Binary size: %d bytes.", len(serialized))
            return serialized
        except Exception as e:
            logger.error("Protobuf serialization failed for message '%s': %s", message_name, e)
            raise

    def deserialize(self, data: bytes, **kwargs) -> Any:
        """
        Deserialize Protobuf binary bytes to a Python dict.
        Requires 'proto_path' and 'message_name' in kwargs.
        """
        super().deserialize(data, **kwargs)
        proto_path = kwargs.get("proto_path")
        message_name = kwargs.get("message_name")
        if not proto_path or not message_name:
            err_msg = "Protobuf deserialization requires both 'proto_path' and 'message_name' kwargs."
            logger.error(err_msg)
            raise ValueError(err_msg)

        logger.info("Deserializing Protobuf binary data of size %d bytes to message '%s'...", len(data), message_name)
        try:
            message_cls = compile_and_load_proto(proto_path, message_name)
            msg = message_cls()
            
            logger.debug("Parsing binary string to Protobuf message instance...")
            msg.ParseFromString(data)
            
            logger.debug("Converting Protobuf message to Python dict...")
            res = json_format.MessageToDict(
                msg,
                preserving_proto_field_name=True,
                always_print_fields_with_no_presence=True
            )
            logger.debug("Successfully deserialized Protobuf message.")
            return res
        except Exception as e:
            logger.error("Protobuf deserialization failed for message '%s': %s", message_name, e)
            raise
