"""Private pre-inspection candidate with exact-ID auto selection."""
from sensenova_pi_inspection_v1 import build_plugin as build_inspection
from sensenova_auto_profile_v1 import apply_pi


def build_plugin(directory):
    build_inspection(directory);apply_pi(directory)
