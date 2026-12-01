"""Private exact-ID auto candidate with prepared-aware recovery guards."""
from sensenova_pi_inspection_v2 import build_plugin as build_auto
from sensenova_prepared_guard_v1 import apply_pi


def build_plugin(directory):
    build_auto(directory);apply_pi(directory)
