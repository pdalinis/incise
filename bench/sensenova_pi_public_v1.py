"""Native public-task controller; scripted oracle calls are CPU-only."""
import sensenova_pi_everyday_v10 as candidate
from sensenova_full56_cpu_v1 import actions

controller=candidate.framing.controller
original_actions=controller.cpu_actions
controller.cpu_actions=lambda step,project,probe=False: actions(original_actions,step,project,probe)

if __name__=='__main__':controller.main()
