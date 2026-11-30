"""Reproduce the saved 0.7.0 payload-equivalence proof without model calls."""

import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def normalized(payload):
    # Keep object key order and every value except the private temp directory.
    encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return re.sub(r"/private/tmp/incise-sensenova-pi-[a-zA-Z0-9_]+", "/PRIVATE", encoded)


def main():
    baseline = ROOT / "bench/results/sensenova_loop_9b_q8_pi_release_v1_20261130_cpu.json"
    current = ROOT / "bench/results/sensenova_loop_9b_q8_pi_metadata_070_20261130_cpu.json"
    evidence = ROOT / "bench/results/sensenova_loop_9b_q8_pi_metadata_070_20261130_verification.json"
    before, after, report = (json.loads(file.read_text()) for file in (baseline, current, evidence))
    assert before["model_requests"] == after["model_requests"] == report["model_requests"] == 0
    assert hashlib.sha256(baseline.read_bytes()).hexdigest() == report["baseline_cpu_sha256"]
    assert hashlib.sha256(current.read_bytes()).hexdigest() == report["new_cpu_sha256"]
    assert len(before["cases"]) == len(after["cases"]) == 49
    count = 0
    for old, new in zip(before["cases"], after["cases"], strict=True):
        assert old["ok"] and new["ok"]
        assert (old["task"], old["condition"]) == (new["task"], new["condition"])
        assert len(old["provider_requests"]) == len(new["provider_requests"]) == 4
        for left, right in zip(old["provider_requests"], new["provider_requests"], strict=True):
            assert normalized(left["payload"]) == normalized(right["payload"]), old["task"]
            count += 1
    assert count == report["provider_payloads_identical_after_private_path_normalization"] == 196
    print("49 sessions, 196 identical normalized provider payloads; zero model requests")


if __name__ == "__main__":
    main()
