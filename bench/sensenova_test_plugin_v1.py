"""Load the current product in an isolated namespace for temporary-file unit tests."""
import importlib.util
from importlib import import_module
import os
from pathlib import Path
import sys
import tempfile
import uuid

ROOT=Path(__file__).resolve().parents[1]
BINARY=Path(os.environ.get('INCISE_BIN',str(ROOT/'target/debug/incise')))


class TemporaryFileSafety:
    @staticmethod
    def get_read_block_error(path):
        resolved=Path(path).resolve()
        allowed=[Path(tempfile.gettempdir()).resolve(),Path('/private/tmp').resolve()]
        return None if any(resolved.is_relative_to(root) for root in allowed) else 'Unit tests allow only temporary fixture files.'

    @staticmethod
    def get_write_denied_error(path,verb='Edit'):
        return TemporaryFileSafety.get_read_block_error(path)

    @staticmethod
    def is_write_approval_required(path):
        return TemporaryFileSafety.get_read_block_error(path) is not None


def load_plugin():
    directory=ROOT/'plugins/hermes';name='incise_unit_'+uuid.uuid4().hex
    spec=importlib.util.spec_from_file_location(name,directory/'__init__.py',submodule_search_locations=[str(directory)])
    plugin=importlib.util.module_from_spec(spec);sys.modules[name]=plugin;spec.loader.exec_module(plugin)
    plugin.safety._fs=TemporaryFileSafety();plugin.safety._IMPORT_ERROR=None
    return plugin


def load_helper(name):
    plugin=load_plugin()
    return import_module(plugin.__name__+'.'+name)
