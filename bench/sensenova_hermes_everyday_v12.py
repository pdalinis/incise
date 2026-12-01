"""Run native Hermes with current-family workflow candidate."""
import sensenova_hermes_everyday_v10 as controller
from sensenova_hermes_family_v1 import build_plugin

controller.build_plugin = build_plugin

if __name__ == '__main__':
    controller.main()
