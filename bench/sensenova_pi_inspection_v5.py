"""Private V4 candidate plus explicit typed-value refusal guard."""
from sensenova_pi_inspection_v4 import build_plugin as build_guidance
from sensenova_intent_guard_v1 import apply_pi


def build_plugin(directory):
    build_guidance(directory);apply_pi(directory)
