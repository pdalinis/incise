"""Private Hermes inspection candidate with exact-ID auto selection."""
from sensenova_hermes_inspection_v1 import build_host, build_plugin as build_inspection, MARKER
from sensenova_auto_profile_v1 import apply_hermes


def build_plugin(directory):
    build_inspection(directory);apply_hermes(directory)
