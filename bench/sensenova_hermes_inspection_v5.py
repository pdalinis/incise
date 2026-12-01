"""Private V4 candidate plus explicit typed-value refusal guard."""
from sensenova_hermes_inspection_v4 import build_host, build_plugin as build_guidance, MARKER
from sensenova_intent_guard_v1 import apply_hermes


def build_plugin(directory):
    build_guidance(directory);apply_hermes(directory)
