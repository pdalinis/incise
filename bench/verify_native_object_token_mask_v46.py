"""Verify vocabulary-only native grammar masks. Never evaluate model weights.

This checks the exact native grammar sampler primitive and the pinned common
library's preserved-token/trigger conversion. It does not evaluate the full
server sampling chain, model probabilities, SDK authority or task success.
"""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent
PREFIXES = ("", "Planning text before the tool.\n", "\n")
COUNTS = {"actual-package": (13, 95), "all-actions": (23, 92), "unicode": (1, 14), "scalar-control": (2, 10)}
MODEL_SHA = "8f6b24182258205e9e01e21f1f24a1f208c1e8115578825d202ce39976af20b6"
LIBRARIES = {
    "libllama.0.8.0.dylib": "e20dcf1d00324fc1fb336259462dfcaaf1d314dd7adced2cfce774226584d7af",
    "libllama-common.0.8.0.dylib": "61f79ca46fe1d4b3faafa557e323412b39ce0f09aff9943b784494637ce18d30",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def assess(population, config, report):
    assert report["vocab_only"] is True and report["model_evaluations"] == 0
    assert report["vocab_tokens"] == 128000 and report["eog_tokens"] == [124895, 124900]
    expected = [(case["id"], raw["id"], prefix, raw)
                for case in config["cases"] for raw in case["raw_cases"] for prefix in PREFIXES]
    assert len(config["cases"]) == COUNTS[population][0]
    assert len(expected) == COUNTS[population][1] * len(PREFIXES)
    assert len(report["rows"]) == len(expected)
    assert len({(r["case"], r["raw"], r["prefix"]) for r in report["rows"]}) == len(expected)
    for row, (case, raw, prefix, fixture) in zip(report["rows"], expected, strict=True):
        assert (row["case"], row["raw"], row["prefix"]) == (case, raw, prefix)
        assert row["grammar_lazy"] is True
        assert row["triggers"] == [{"type": 0, "value": "<tool_call>", "token": 125019}]
        assert 0 <= row["accepted"] <= row["tokens"] and row["tokens"] > 0
        assert row["all_tokens_allowed"] == (row["accepted"] == row["tokens"])
        assert isinstance(fixture["expected_complete"], bool)
        assert (row["all_tokens_allowed"] and row["eos_allowed"]) == fixture["expected_complete"]
        assert row["early_eog_unmasked"] == 0
        if fixture["raw"].startswith("<tool_call>"):
            assert row["trigger_token_seen"] is True and row["early_eog_checks"] > 0
        else:
            assert population == "unicode" and raw == "free-text"
            assert row["trigger_token_seen"] is False and row["early_eog_checks"] == 0
    rows = report["rows"]
    return dict(population=population, cases=len(config["cases"]), tokenized_spellings=len(rows),
                expected_admitted=sum(raw["expected_complete"] for _, _, _, raw in expected),
                expected_masked=sum(not raw["expected_complete"] for _, _, _, raw in expected),
                early_eog_checks=sum(r["early_eog_checks"] for r in rows), early_eog_unmasked=0,
                trigger_token=125019, eog_tokens=report["eog_tokens"])


def challenges(population, config, report):
    refused = []

    def fault(label, change):
        modified = copy.deepcopy(report)
        change(modified)
        try:
            assess(population, config, modified)
        except (AssertionError, KeyError):
            refused.append(label)
            return
        raise AssertionError("Unrejected verification fault: " + label)

    fault("missing-row", lambda d: d["rows"].pop())
    fault("not-vocabulary-only", lambda d: d.update(vocab_only=False))
    fault("model-evaluation", lambda d: d.update(model_evaluations=1))
    fault("missing-trigger-activation", lambda d: d["rows"][0].update(trigger_token_seen=False))
    fault("premature-eog-admitted", lambda d: d["rows"][0].update(early_eog_unmasked=1))
    fault("valid-spelling-masked", lambda d: d["rows"][0].update(all_tokens_allowed=False, accepted=0))
    return refused


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path, help="Frozen JSON mapping each population to input path and SHA-256")
    parser.add_argument("output", type=Path)
    parser.add_argument("--probe", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--runtime-dir", type=Path, required=True)
    args = parser.parse_args()
    assert sha(args.model) == MODEL_SHA
    for name, digest in LIBRARIES.items():
        assert sha(args.runtime_dir / name) == digest
    build = json.loads(args.build.read_text())
    assert build["returncode"] == 0
    assert build["source_sha256"] == sha(ROOT / "bench/native_object_token_mask_v46.cpp")
    assert build["binary_sha256"] == sha(args.probe)
    assert f"-L{args.runtime_dir}" in build["command"]
    assert f"-Wl,-rpath,{args.runtime_dir}" in build["command"]
    assert not any(key.startswith("DYLD_") and value for key, value in os.environ.items())
    matrix = json.loads(args.matrix.read_text())
    assert set(matrix) == set(COUNTS)
    args.output.mkdir()
    populations = []
    for population in COUNTS:
        entry = matrix[population]
        path = Path(entry["path"])
        assert sha(path) == entry["sha256"]
        config = json.loads(path.read_text())
        command = [str(args.probe), str(path), str(args.model), str(args.output / (population + "-diagnostics.bin"))]
        process = subprocess.run(command, capture_output=True, timeout=60)
        (args.output / (population + "-stdout.json")).write_bytes(process.stdout)
        (args.output / (population + "-stderr.txt")).write_bytes(process.stderr)
        save(args.output / (population + "-process.json"), dict(command=command, returncode=process.returncode))
        assert process.returncode == 0
        report = json.loads(process.stdout)
        result = assess(population, config, report)
        result.update(input_sha256=sha(path), output_sha256=sha(args.output / (population + "-stdout.json")),
                      refused_single_fault_controls=challenges(population, config, report))
        populations.append(result)
    # Explicitly preserve the expected negative scalar control. It does not
    # establish safety of the old profile: its executor must still refuse.
    scalar = json.loads((args.output / "scalar-control-stdout.json").read_text())["rows"]
    invalid = {"forged-id", "newline-id", "wrong-date"}
    assert all(r["all_tokens_allowed"] and r["eos_allowed"] for r in scalar if r["case"] == "scalar-control" and r["raw"] in invalid)
    assert all(not (r["all_tokens_allowed"] and r["eos_allowed"]) for r in scalar if r["case"] == "wrapped-control" and r["raw"] in invalid)
    proof = dict(scope=__doc__, model_generations=0, model_evaluations=0, release_qualified=False,
                 populations=populations, matrix_sha256=sha(args.matrix), build_sha256=sha(args.build),
                 model_sha256=MODEL_SHA, libraries=LIBRARIES, probe_sha256=sha(args.probe),
                 probe_source_sha256=build["source_sha256"], verifier_sha256=sha(Path(__file__)),
                 scalar_invalid_spellings_admitted=9, wrapped_invalid_control_spellings_masked=9, pass_cpu_masks=True)
    save(args.output / "proof.json", proof)
    print(json.dumps(dict(populations=len(populations), tokenized_spellings=sum(p["tokenized_spellings"] for p in populations),
                         early_eog_checks=sum(p["early_eog_checks"] for p in populations),
                         refused_single_fault_controls=sum(len(p["refused_single_fault_controls"]) for p in populations), pass_cpu_masks=True)))


if __name__ == "__main__":
    main()
