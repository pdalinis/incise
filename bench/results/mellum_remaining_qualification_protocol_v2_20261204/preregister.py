"""New named original and independent protocols after Hermes-only repairs."""
from pathlib import Path
import ast
import datetime
import hashlib
import json
import subprocess

root = Path.cwd()
out = Path(__file__).resolve().parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
read = lambda p: json.loads(Path(p).read_text())
def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

pairs = [
    ('mellum_pi_kb_regression_v41_original_20261204', 'mellum_pi_kb_regression_v43_original_20261204'),
    ('mellum_hermes_normal_v56_original_20261204', 'mellum_hermes_normal_v62_original_20261204'),
    ('mellum_pi_kb_independent5_v42_20261204', 'mellum_pi_kb_independent5_v44_20261204'),
    ('mellum_hermes_normal_independent5_v57_20261204', 'mellum_hermes_normal_independent5_v63_20261204'),
]
replacements = pairs + [
    ('mellum_pi_v41_operator', 'mellum_pi_v43_operator'),
    ('mellum_hermes_normal_v56_operator', 'mellum_hermes_normal_v62_operator'),
    ('mellum_pi_v42_operator', 'mellum_pi_v44_operator'),
    ('mellum_hermes_normal_v57_operator', 'mellum_hermes_normal_v63_operator'),
    ('mellum_studio_paired_regression_v1', 'mellum_studio_paired_regression_v2'),
    ('mellum_original_paired_regression_v1', 'mellum_original_paired_regression_v2'),
    ('mellum_original_regression_freeze_v1', 'mellum_original_regression_freeze_v2'),
    ('mellum_independent5_qualification_freeze_v1', 'mellum_independent5_qualification_freeze_v2'),
    ('mellum_original_regression_protocol_v1', 'mellum_original_regression_protocol_v2'),
    ('mellum_hermes_normal_v55_studio', 'mellum_hermes_normal_v61_studio'),
    ('mellum_studio_regression_freeze_v9', 'mellum_studio_regression_freeze_v11'),
    ('mellum_declared_ambiguity_v16', 'mellum_declared_ambiguity_v19'),
    ('incise-pi41-original-review', 'incise-pi43-original-review'),
    ('incise-pi42-independent5-review', 'incise-pi44-independent5-review'),
    ('mellum-v56-review', 'mellum-v62-review'),
    ('mellum-v57-review', 'mellum-v63-review'),
]
def convert(text):
    for old, new in replacements:
        text = text.replace(old, new)
    return text

plans = {}
host_pins = read('bench/mellum_hermes_normal_v60_scoped_cell_20261204_plan.json')['host_sha256']
commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
for old, new in pairs:
    oldpath = Path('bench') / (old + '_plan.json')
    previous = read(oldpath)
    plan = json.loads(convert(json.dumps(previous)))
    if '_pi_' in new:
        assert all(sha(p) == h for p, h in previous['source_sha256'].items()), 'Pi runtime source changed'
    plan['source_sha256'] = {p: sha(p) for p in plan['source_sha256']}
    if '_hermes_' in new:
        plan['host_sha256'] = host_pins
    plan.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(), executor_commit=commit,
        prior_unused_protocol={'plan': str(oldpath), 'reason': 'Old source/entry predates Hermes exact-patch and scoped-cell repairs. Original plans preserved;new named pools and current source freeze. No corresponding actual model calls occurred.'},
        source_epoch_declaration='Hermes-only guard and prepared scoped-cell repairs after independent5 authoring. Pi runtime and all prior138 Pi source pins unchanged. Independent5 remains model-unexposed;developer knows exposed failure classes. No corpus/request/oracle/seed/decoding change.',
        benchmark_impact='Current-source complete original regression or independent5 qualification as declared. Previous CPU evidence is historical;new scripted preflights and required full preceding gates must pass. No silent repin or completed-case retry.')
    if 'cases' in previous and isinstance(previous['cases'], list):
        assert plan['cases'] == previous['cases']
    for field in ['tasks', 'seeds', 'sampling', 'runtime', 'model_definition', 'max_turns',
                  'assistant_turns', 'fixture_sha256']:
        if field in previous:
            assert plan[field] == previous[field], field
    path = Path('bench') / (new + '_plan.json')
    write(path, plan)
    plans[new] = path

target = Path('bench/results/mellum_declared_ambiguity_v19_20261204/ambiguity-targets.json')
target.parent.mkdir()
targets = read('bench/results/mellum_declared_ambiguity_v16_20261204/ambiguity-targets.json')
fresh_h = plans[pairs[3][1]]
targets.update(plan=str(fresh_h), plan_sha256=sha(fresh_h),
    scope='Same predeclared independent5 ambiguity paths,new current-source Hermes63 plan. No model outcomes or corpus changes.')
write(target, targets)

for index, freeze_name in [(0, 'mellum_original_regression_freeze'),
                           (2, 'mellum_independent5_qualification_freeze')]:
    freeze = read('bench/results/' + freeze_name + '_v1_20261204.json')
    freeze.update(at=datetime.datetime.now(datetime.timezone.utc).isoformat(), source_commit=commit,
        scope='New named current-source epoch after Hermes-only repairs. Historical originals remain unchanged;exact corpus and controls retained. Gates require full current-source preceding cohorts.',
        source_union_sha256={p: sha(p) for p in freeze['source_union_sha256']},
        plans_sha256={str(plans[pairs[i][1]]): sha(plans[pairs[i][1]]) for i in [index, index + 1]})
    write('bench/results/' + freeze_name + '_v2_20261204.json', freeze)

for old, new in replacements[4:8]:
    prior = Path('bench/results') / (old + '_v1_20261204')
    destination = Path('bench/results') / (new + '_v1_20261204')
    destination.mkdir()
    for script in prior.glob('*.py'):
        text = convert(script.read_text())
        ast.parse(text)
        (destination / script.name).write_text(text)

destination = Path('bench/results/mellum_original_regression_protocol_v2_20261204')
destination.mkdir()
for script in Path('bench/results/mellum_original_regression_protocol_v1_20261204').glob('*.py'):
    text = convert(script.read_text())
    ast.parse(text)
    (destination / script.name).write_text(text)

report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Preregistered future protocols only;no CPU/model outcome or RC claim.',
    'source_commit': commit, 'plans_sha256': {str(p): sha(p) for p in plans.values()},
    'retained_controls': 'Exact tasks,prompts,fixtures,oracles,seeds,decoding,turn caps and graders. OriginalPi56,Hermes72 including8resumed;independentPi72/Hermes72,seeds6/7.',
    'sequence': 'Complete retainedPi40/currentHermes61 Studio pair,then originalPi43/Hermes62,then independent5Pi44/Hermes63. One actual model host at a time;every full reply and document reviewed;first real failure stops.',
    'independent5_actual_model_calls': 0, 'actual_model_calls': 0, 'candidate_gate': False}
write(out / 'declaration.json', report)
print(json.dumps(report))
