"""Native Hermes negative probes with writable disposable fixture copies."""
import sensenova_hermes_candidate_negative_snapshot_v2 as base
from sensenova_readonly_dispatch_controller_v1 import run

if __name__ == '__main__':
    run(base, 'hermes')
