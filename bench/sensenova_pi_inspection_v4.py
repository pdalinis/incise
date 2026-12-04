"""Private candidate with literal content and JSON-value guidance."""
from sensenova_pi_inspection_v3 import build_plugin as build_prepared
from sensenova_literal_guidance_v2 import apply_pi


def build_plugin(directory):
    build_prepared(directory);apply_pi(directory)
