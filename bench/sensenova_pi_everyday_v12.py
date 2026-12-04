"""Native typed-assignment guard; malformed scripted call only in CPU mode."""
import sensenova_pi_everyday_v9 as framing
from sensenova_pi_inspection_v5 import build_plugin
from sensenova_intent_guard_cpu_v1 import actions

framing.controller.build_plugin=build_plugin
base=framing.controller.cpu_actions
framing.controller.cpu_actions=lambda step,project,probe=False: actions(base,step,project,probe)

if __name__=='__main__':framing.controller.main()
