"""Limit strict-collector changes to capability forwarding and explicit opt-in.

Original oracles, scripted native dispatch/repeats, prompts, sampling, budgets,
response forwarding, disk resume and review gates must remain byte-identical.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAIRS = [
    ('bench/sensenova_hermes_candidate_verified_cap_report_v3.py',
     'bench/sensenova_hermes_candidate_strict_prepared_v1.py'),
    ('bench/sensenova_hermes_candidate_negative_verified_cap_report_v1.py',
     'bench/sensenova_hermes_candidate_negative_strict_prepared_v1.py'),
]


def replace_once(source, before, after):
    assert source.count(before) == 1, before
    return source.replace(before, after, 1)


def expected(source):
    source = replace_once(source, 'import argparse\n',
        'import argparse\nfrom sensenova_hermes_capability_proxy_v1 import CapabilityProxy\n')
    source = replace_once(source, '    plan = json.loads(plan_path.read_text())\n',
        "    plan = json.loads(plan_path.read_text())\n    assert plan.get('strict_prepared_calls') is True, 'Strict collector requires explicit prepared-call treatment'\n")
    source = replace_once(source, '    calls, current = [], {}\n',
        '    calls, current = [], {}\n    capability = CapabilityProxy(plan, pool)\n')
    for method in ('GET', 'POST'):
        before = '        def do_' + method + '(self):\n'
        source = replace_once(source, before, before + '            if capability.handle(self):\n                return\n')
    before = "                if plan.get('verified_cap_report') is True:\n"
    addition = ("                if plan.get('strict_prepared_calls') is True:\n"
        "                    (home / 'relay-strict.toml').write_text('')\n"
        "                    env['INCISE_HERMES_TOOL_ONLY'] = '1'\n"
        "                    env['HERMES_NEMO_RELAY_PLUGINS_TOML'] = str(home / 'relay-strict.toml')\n")
    source = replace_once(source, before, addition + before)
    before = "                 'stopped':stop,'scope':"
    source = replace_once(source, before, "                 'parser_capability_requests':capability.count,\n" + before)
    assert source.count('User 24-hour deadline reached') == 4
    return source.replace('User 24-hour deadline reached', 'Preregistered process safety bound reached')


def audit():
    hashes = {}
    for old, new in PAIRS:
        assert expected((ROOT/old).read_text()) == (ROOT/new).read_text(), new
        for path in (old, new):
            hashes[path] = hashlib.sha256((ROOT/path).read_bytes()).hexdigest()
    old = 'bench/sensenova_hermes_candidate_negative_verified_cap_report_v2.py'
    new = 'bench/sensenova_hermes_candidate_negative_strict_prepared_v2.py'
    assert replace_once((ROOT/old).read_text(),
        'import sensenova_hermes_candidate_negative_verified_cap_report_v1 as base',
        'import sensenova_hermes_candidate_negative_strict_prepared_v1 as base') == (ROOT/new).read_text()
    for path in (old, new):
        hashes[path] = hashlib.sha256((ROOT/path).read_bytes()).hexdigest()
    return {'decision': 'PASS strict collector limited source delta', 'source_sha256': hashes,
            'model_requests': 0, 'scope': 'Exact source equivalence outside listed capability proxy, explicit flag/config, separate count and historical timebox wording. Does not prove capability helper correctness, native dispatch or actual model outcomes.'}


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
