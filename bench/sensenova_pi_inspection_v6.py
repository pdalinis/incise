"""Private candidate with typed values and exact literal item refusals."""
from sensenova_pi_inspection_v5 import build_plugin as build_typed
from sensenova_item_guard_v1 import apply_pi


def build_plugin(directory):
    build_typed(directory);apply_pi(directory)
