"""Private candidate with literal content and JSON-value guidance."""
from sensenova_hermes_inspection_v3 import build_host, build_plugin as build_prepared, MARKER
from sensenova_literal_guidance_v2 import apply_hermes


def build_plugin(directory):
    build_prepared(directory);apply_hermes(directory)
