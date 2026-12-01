"""Native Hermes development screen with explicit JSON-value guidance."""
import sensenova_hermes_everyday_v14 as framing
from sensenova_hermes_inspection_v4 import build_plugin

framing.controller.build_plugin=build_plugin

if __name__=='__main__':framing.controller.main()
