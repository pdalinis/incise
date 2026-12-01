"""Private Hermes auto candidate with prepared-aware recovery guards."""
from sensenova_hermes_inspection_v2 import build_host, build_plugin as build_auto, MARKER
from sensenova_prepared_guard_v1 import apply_hermes


def build_plugin(directory):
    build_auto(directory);apply_hermes(directory)
