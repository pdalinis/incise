"""Original native Hermes negative controller plus preregistered CPU refusal probes."""
import sensenova_hermes_candidate_negative_v1 as base
from sensenova_readonly_dispatch_controller_v1 import run

if __name__ == '__main__':
    run(base, 'hermes')
