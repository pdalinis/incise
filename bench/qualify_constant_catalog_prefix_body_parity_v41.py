"""Check that diagnostic copies retain all original non-native check bodies."""
import ast
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path('/private/tmp/incise-lfm3-constant-catalog-system-refs-v40-20261123/bench')
HERE = Path(__file__).resolve().parent
dump = lambda value: ast.dump(value, include_attributes=False)
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()


def function(path, name):
    return next(node for node in ast.parse(path.read_text()).body if isinstance(node, ast.FunctionDef) and node.name == name)


def assignment(body, name):
    return next(index for index, node in enumerate(body)
                if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == name)


old = function(ROOT/'constant_catalog_original_review_v41.py', 'verify')
new = function(HERE/'constant_catalog_prefix_native_v41.py', 'verify')
body = new.body[3:]  # Declared module aliases, with original local names.
original_parsed, current_parsed = assignment(old.body, 'parsed'), assignment(body, 'parsed')
assert original_parsed == current_parsed
assert dump(ast.Module(body=old.body[:original_parsed+1], type_ignores=[])) == dump(ast.Module(body=body[:current_parsed+1], type_ignores=[]))
assert isinstance(old.body[original_parsed+1], ast.Assert)
assert dump(body[current_parsed+1]) == dump(ast.parse('native_failures=classify_native(cases,parsed)').body[0])
assert dump(body[current_parsed+2]) == dump(ast.parse('annotate_rows(rows,native_failures)').body[0])
old_proof = old.body[assignment(old.body, 'proof')].value
new_proof = body[assignment(body, 'proof')].value
before = {keyword.arg: keyword.value for keyword in old_proof.keywords}
after = {keyword.arg: keyword.value for keyword in new_proof.keywords}
assert set(after)-set(before) == {'original_verifier_sha256', 'original_full_verifier_passed', 'native_identity_all_verified', 'native_identity_verified_cases', 'native_identity_failures'}
for key, value in before.items():
    if key not in ('effect_helper_sha256', 'scope'):
        assert dump(value) == dump(after[key]), key
assert dump(after['effect_helper_sha256']) == dump(ast.parse("sha(Path(r.__file__).with_name('constant_catalog_original_effects_v41.py'))", mode='eval').body)
assert isinstance(after['original_full_verifier_passed'], ast.Constant) and after['original_full_verifier_passed'].value is False
assert 'Original strict verifier did not pass' in after['scope'].value
assert dump(old.body[-2]) == dump(body[-2])  # Exclusive original proof save.


class PacketEligibilityOnly(ast.NodeTransformer):
    def visit_Constant(self, node):
        if node.value == 40 and type(node.value) is int:
            return ast.copy_location(ast.Constant(36), node)
        if isinstance(node.value, str) and node.value.startswith('Forty label/timing-hidden'):
            return ast.copy_location(ast.Constant(node.value.replace('Forty label/timing-hidden', 'Thirty-six diagnostic label/timing-hidden')), node)
        return node


original = function(ROOT/'constant_catalog_original_review_v41.py', 'packets')
current = function(HERE/'constant_catalog_prefix_packets_v41.py', 'packets')
expected = PacketEligibilityOnly().visit(copy.deepcopy(original))
current.args.args = current.args.args[1:]
current.body = current.body[2:]  # Explicit original review helpers.
assert dump(expected) == dump(current), 'An undeclared factual packet field/body changed.'
assert (HERE/'constant_catalog_prefix_inspections_v41.py').read_bytes() == (HERE.parent/'incise-v41-prefix-diagnostic-code-v2/constant_catalog_prefix_inspections_v41.py').read_bytes()
proof = dict(all_original_preparser_capture_runtime_source_budget_effect_checks_ast_identical=True,
             original_proof_fields_preserved_except_declared_scope_and_provenance=True,
             factual_packet_body_ast_identical_except_declared36_eligibility_and_aliases=True,
             inspection_accounting_identical_to_v2=True,
             original_verifier_sha256=sha(ROOT/'constant_catalog_original_review_v41.py'),
             new_native_verifier_sha256=sha(HERE/'constant_catalog_prefix_native_v41.py'),
             packet_helper_sha256=sha(HERE/'constant_catalog_prefix_packets_v41.py'),
             model_generations=0, human_outcome_judgments=0)
with (HERE/'body-parity-proof-v1.json').open('x') as stream:
    json.dump(proof, stream, indent=2); stream.write('\n')
print(json.dumps(proof, indent=2))
