"""Validate the already completed normal-SDK continuation; do not repeat the canary."""
from pathlib import Path
import datetime
import hashlib
import json
import sys

sys.path.insert(0, 'bench')
from mellum_native_receipt_v2 import native_receipt
from mellum_check_receipt_v1 import check_receipt

out = Path('bench/results/mellum_paired_package_preflight_v14_20261204')
pool = out / 'installed-typed-normal-finish'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
resultpath = pool / 'typed-key-preservation-result.json'
row = json.loads(resultpath.read_text())
requests = json.loads((pool / 'mock-requests.json').read_text())
case = next(c for c in json.loads(Path('bench/synthetic/mellum-kb-independent4-v1-20261204/cases.json').read_text())['cases'] if c['id'] == 'metadata-nested')
assert row['final_sha256'] == case['expected_sha256']
assert native_receipt(row) is None
assert 'preserving kiln.count=6' in row['final_content'] and 'Incise check: clean.' in row['final_content']
assert len(row['tool_calls']) == 1 and row['tool_calls'][0]['function']['name'] == 'frontmatter_set_boolean'
assert not any(t.get('is_error') for t in row['tool_results'])
receipt = check_receipt(row)
assert receipt and receipt['hash'] == row['final_sha256'] and receipt['status'] == 'clean'
assert len(requests) == 2
freeze = json.loads(Path('bench/results/mellum_studio_regression_freeze_v15_20261204.json').read_text())
assert all(sha(p) == h for p, h in freeze['source_union_sha256'].items())
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'Actual installed Pi normal SDK guarded typed setter followed by a scripted standard reply;zero actual model calls. Completed canary not rerun.',
          'source_freeze_inputs_unchanged': len(freeze['source_union_sha256']),
          'whole_document_independent_oracle_match': True, 'one_successful_tool_call': True,
          'provider_requests': len(requests), 'native_receipt_expected': False,
          'actual_final_hash_check': receipt, 'actual_model_calls': 0, 'candidate_gate': False,
          'result_sha256': sha(resultpath), 'producer_sha256': sha(__file__),
          'prior_producer_refusal': 'The canary process succeeded and saved its evidence,then the report assertion incorrectly required the optional native_completion field. SDK omits it for this normal reply. This additive verifier validates the existing result and real final-hash check without another canary execution.',
          'continuation_limit': 'Existing completion guard treats the unquoted count key token as a reason for a standard reply. Product source remains frozen;no native performance claim.'}
with (pool / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'whole_file': True, 'actual_check': True, 'sdk_provider_requests': len(requests), 'actual_model_calls': 0}))
