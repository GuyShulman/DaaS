import os
import sys
import tempfile
import importlib.util
import json
from typing import Any
from daas.core.logger import DaaSLogger

# Module-local logger instance
logger = DaaSLogger.get(__name__)

import shutil

def compile_and_load_proto(proto_path: str, message_name: str) -> Any:
    """
    Compile a .proto file on the fly and dynamically load the resulting python module,
    returning the specified Message class.
    """
    if not os.path.exists(proto_path):
        err_msg = f"Proto file not found: '{proto_path}'"
        logger.error(err_msg)
        raise FileNotFoundError(err_msg)

    logger.info("Compiling proto file '%s' dynamically for message '%s'...", proto_path, message_name)

    # Create a temporary directory inside a safe place
    temp_dir = tempfile.mkdtemp()
    try:
        proto_dir = os.path.abspath(os.path.dirname(proto_path))
        abs_proto_path = os.path.abspath(proto_path)
        proto_filename = os.path.basename(proto_path)
        
        logger.debug("Temp compilation directory: %s", temp_dir)
        logger.debug("Proto base directory: %s", proto_dir)

        # Programmatic compilation via grpc_tools (first choice)
        try:
            logger.debug("Attempting proto compilation using python package 'grpcio-tools'...")
            from grpc_tools import protoc
            args = [
                'grpc_tools.protoc',
                f'-I{proto_dir}',
                f'--python_out={temp_dir}',
                abs_proto_path
            ]
            code = protoc.main(args)
            if code != 0:
                err_msg = f"grpc_tools.protoc compilation failed with exit code {code}"
                logger.error(err_msg)
                raise RuntimeError(err_msg)
            logger.debug("Dynamic proto compilation via grpc_tools succeeded.")
        except ImportError:
            # Subprocess fallback using system protoc
            logger.debug("grpcio-tools package not found. Falling back to system 'protoc' compiler...")
            import subprocess
            cmd = [
                'protoc',
                f'-I{proto_dir}',
                f'--python_out={temp_dir}',
                abs_proto_path
            ]
            try:
                res = subprocess.run(cmd, capture_output=True, text=True, check=True)
                logger.debug("System protoc compilation succeeded: %s", res.stdout)
            except FileNotFoundError:
                err_msg = (
                    "Neither python package 'grpcio-tools' nor system 'protoc' compiler were found. "
                    "Please run: pip install grpcio-tools"
                )
                logger.error(err_msg)
                raise RuntimeError(err_msg)
            except subprocess.CalledProcessError as e:
                err_msg = f"System protoc compilation failed: {e.stderr}"
                logger.error(err_msg)
                raise RuntimeError(err_msg)

        base_name = os.path.splitext(proto_filename)[0]
        pb2_filename = f"{base_name}_pb2.py"
        pb2_path = os.path.join(temp_dir, pb2_filename)

        if not os.path.exists(pb2_path):
            err_msg = f"Generated pb2 file not found at: '{pb2_path}'"
            logger.error(err_msg)
            raise FileNotFoundError(err_msg)

        # Dynamic import
        logger.debug("Loading generated pb2 module from '%s'...", pb2_path)
        module_name = f"dynamic_proto_{base_name}"
        spec = importlib.util.spec_from_file_location(module_name, pb2_path)
        if spec is None or spec.loader is None:
            err_msg = f"Failed to load module spec from '{pb2_path}'"
            logger.error(err_msg)
            raise ImportError(err_msg)

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
        logger.debug("Dynamically loaded module '%s' successfully.", module_name)

        if not hasattr(module, message_name):
            err_msg = f"Message type '{message_name}' not found in proto module '{pb2_filename}'"
            logger.error(err_msg)
            raise AttributeError(err_msg)

        logger.info("Successfully compiled and loaded message class '%s'.", message_name)
        return getattr(module, message_name)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

def load_json_file(file_path: str) -> dict:
    """
    Open and parse a JSON file securely with utf-8 encoding.
    """
    logger.debug("Loading JSON file: %s", file_path)
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)
