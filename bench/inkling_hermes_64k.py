#!/usr/bin/env python3
"""Qualify native Hermes at the approved, accurately reported 64K runtime."""
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import uuid

import inkling_hermes as base

base.NAME = "inkling2_mini_q3_hermes_64k_v2_20261129"
base.BASE = base.ROOT / "bench/results" / base.NAME
base.PLAN_PATH = base.ROOT / "bench" / f"{base.NAME}_plan.json"
base.HOME = Path(f"/private/tmp/{base.NAME}_home")
base.SANDBOX = Path(f"/private/tmp/{base.NAME}_sandbox")
original_configure = base.configure
original_run_one = base.host.run_one


def configure(plan, endpoint, *, home=None, sandbox=None):
    home = home or base.HOME
    sandbox = sandbox or base.SANDBOX
    args = original_configure(plan, endpoint, home=home, sandbox=sandbox)
    config_path = home / "config.yaml"
    config = json.loads(config_path.read_text())
    config["model"]["context_length"] = 65536
    config["agent"]["context_length"] = 65536
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    return args


class NativeMetadataMock(base.MockProvider):
    def do_GET(self):
        plan = json.loads(base.PLAN_PATH.read_text())
        if self.path.rstrip("/") == "/props":
            self.reply(plan["runtime"])
        else:
            self.reply(plan["native_models"])


def run_one(*args, **kwargs):
    row, grade = original_run_one(*args, **kwargs)
    errors = list(row.get("framing_errors") or [])
    if not row.get("provider_requests"):
        errors.append("no native provider request trace; stop before further trials")
    if row.get("error") and not base.pi.is_transport(row["error"]):
        errors.append("native host initialization or execution failed")
    row["framing_errors"] = list(dict.fromkeys(errors))
    grade["framing_errors"] = row["framing_errors"]
    return row, grade


base.configure = configure
base.MockProvider = NativeMetadataMock
base.host.run_one = run_one


def initialize_only():
    plan = json.loads(base.PLAN_PATH.read_text())
    run_id = uuid.uuid4().hex
    home = Path(f"/private/tmp/{base.NAME}_init_home_{run_id}")
    sandbox = Path(f"/private/tmp/{base.NAME}_init_files_{run_id}")
    sandbox.mkdir()
    configure(plan, plan["endpoint"], home=home, sandbox=sandbox)
    wrapper = home / "constructor-only.py"
    wrapper.write_text('''import sys, traceback
from run_agent import AIAgent
original = AIAgent.__init__
def constructor(self, *args, **kwargs):
    try:
        original(self, *args, **kwargs)
    except Exception:
        traceback.print_exc(file=sys.stderr)
        raise
    raise RuntimeError("INIT_ACCEPTED_STOP_BEFORE_INFERENCE")
AIAgent.__init__ = constructor
from hermes_cli.main import main
main()
''')
    environment = os.environ.copy()
    environment.update(HERMES_HOME=str(home), INCISE_BIN=plan["binary"],
        INCISE_PROFILE="safe-routed", HERMES_DISABLE_LAZY_INSTALLS="1")
    environment.pop("INCISE_MODEL_FAMILY", None)
    url = "http://127.0.0.1:8081/slots"
    before = json.load(urllib.request.urlopen(url))
    process = subprocess.run([plan["hermes_python"], str(wrapper), "chat", "--query",
        "Initialize only; the constructor wrapper must stop before inference.",
        "--oneshot", "--format", "stream-json", "--model", "inkling-2-mini-q3",
        "--provider", "inkling-local", "--toolsets", "incise", "--max-turns", "4",
        "--run-budget", "540", "--in", str(sandbox), "--ignore-rules", "--source", "tool"],
        env=environment, text=True, capture_output=True, timeout=120)
    after = json.load(urllib.request.urlopen(url))
    accepted = "INIT_ACCEPTED_STOP_BEFORE_INFERENCE" in process.stdout
    unchanged = [(slot.get("id_task"), slot["is_processing"]) for slot in before] == [
        (slot.get("id_task"), slot["is_processing"]) for slot in after]
    base.pi.write_new_json(Path(f"{base.BASE}_constructor.json"), {
        "kind": "Actual native 64K initialization, forcibly stopped before inference",
        "accepted": accepted, "native_slot_unchanged": unchanged,
        "stdout": process.stdout, "stderr": process.stderr,
        "home": str(home), "sandbox": str(sandbox), "exit_code": process.returncode})
    assert accepted and unchanged, (process.stdout, process.stderr)
    print("Hermes accepted actual 64K context; no inference requested.")


if __name__ == "__main__":
    if sys.argv[1:] == ["initialize-only"]:
        initialize_only()
    else:
        if sys.argv[1:] == ["held"]:
            check = json.loads(Path(f"{base.BASE}_constructor.json").read_text())
            assert check["accepted"] and check["native_slot_unchanged"]
            plan = json.loads(base.PLAN_PATH.read_text())
            for path, expected in plan["previous_pools_sha256"].items():
                assert base.pi.sha256_file(base.ROOT / path) == expected, path
        base.main()
