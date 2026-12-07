"""The sole required gate: require exactly the jobs selected by classification."""
import json
import os

FULL_JOBS = {"check", "bench_invariants", "bench_differential", "bench", "pi-package-platforms", "pi-package"}


def failures(needs):
    if needs.get("changes", {}).get("result") != "success":
        return ["Change classification did not succeed"]
    value = needs["changes"].get("outputs", {}).get("full")
    if value not in {"true", "false"}:
        return ["Missing or invalid full-CI decision"]
    full = value == "true"
    expected = {job: "success" if full else "skipped" for job in FULL_JOBS}
    expected["focused"] = "skipped" if full else "success"
    return [f"{job}: expected {result}, got {needs.get(job, {}).get('result', 'missing')}"
            for job, result in expected.items() if needs.get(job, {}).get("result") != result]


if __name__ == "__main__":
    errors = failures(json.loads(os.environ["NEEDS_JSON"]))
    if errors:
        raise SystemExit("\n".join(errors))
    print("All checks required for this change passed.")
