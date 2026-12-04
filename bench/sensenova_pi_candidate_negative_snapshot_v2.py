"""Original native Pi negative controller plus preregistered CPU refusal probes."""
import sensenova_pi_candidate_negative_snapshot_v1 as base
from sensenova_readonly_dispatch_controller_v1 import run

if __name__ == '__main__':
    run(base, 'pi')
