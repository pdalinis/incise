"""Native Pi development screen with explicit JSON-value guidance."""
import sensenova_pi_everyday_v9 as framing
from sensenova_pi_inspection_v4 import build_plugin

framing.controller.build_plugin=build_plugin

if __name__=='__main__':framing.controller.main()
