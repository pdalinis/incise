"""Private candidate with typed values and exact literal item refusals."""
from sensenova_hermes_inspection_v5 import build_host, build_plugin as build_typed, MARKER
from sensenova_item_guard_v1 import apply_hermes


def build_plugin(directory):
    build_typed(directory);apply_hermes(directory)
