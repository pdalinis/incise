"""Finish only V32's unstarted fortieth attempt after collector observation loss.

No completed/partial attempt can be retried. The original frozen invoke/worker,
capsule, model, source, environment, order, bounds and review gates are retained.
This launcher is committed separately without editing the frozen worktree.
"""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

MANIFEST_SHA = '61abc2bce6e9d328afa1b92bc4cd078343371e3108c32267310be2480c6e4b5d'
ROOT_COMMIT = '5e5d9deaf89fc669d47d2b89af31225a971c41ec'
MAIN = Path(__file__).resolve().parent.parent
SPECIAL = {'NODE_OPTIONS', 'TZ', 'LANG', 'LC_ALL', 'LC_TIME', 'PATH'}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def save(path, value):
    with Path(path).open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')


def check_prefix(expected, actual):
    if len(expected) != 40 or len(actual) != 39 or actual != expected[:39]:
        raise RuntimeError('Require the exact complete original thirty-nine-attempt prefix; no retry or replacement.')
    return expected[-1]


def require_unstarted(path):
    if path.exists() or path.is_symlink():
        raise RuntimeError('The remaining attempt has artifacts already; never retry or replace it.')


def inventory(directories):
    return {str(p): sha(p) for directory in directories for p in sorted(directory.rglob('*')) if p.is_file()}


def assert_inventory(expected, directories):
    if inventory(directories) != expected:
        raise RuntimeError('The retained prefix changed; preserve evidence and stop.')


def bootstrap(args):
    if sha(args.out/'manifest.json') != MANIFEST_SHA:
        raise RuntimeError('This continuation is restricted to the original frozen V32 cohort.')
    expected = load(args.out/'manifest.json')['parent_environment']
    actual = {k:v for k,v in os.environ.items() if k.startswith('INCISE_') or k in SPECIAL}
    if actual != expected:
        if args.frozen_parent:
            raise RuntimeError('Could not restore the original parent environment.')
        env = {k:v for k,v in os.environ.items() if not(k.startswith('INCISE_') or k in SPECIAL)}
        env.update(expected)
        python = shutil.which('python3', path=expected['PATH'])
        if not python:
            raise RuntimeError('Original PATH has no Python interpreter; stop without a model call.')
        os.execve(python, [python, str(Path(__file__).resolve()), *sys.argv[1:], '--frozen-parent'], env)
    root = args.source_root.resolve(strict=True)
    if subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip() != ROOT_COMMIT:
        raise RuntimeError('Original executor worktree commit changed.')
    manifest = load(args.out/'manifest.json')
    for name, digest in manifest['sources'].items():
        if sha(root/name) != digest:
            raise RuntimeError('Frozen source differs before importing its executor.')
    sys.path.insert(0, str(root/'bench'))
    module = importlib.import_module('stamped_workflow_live_v32')
    assert module.ROOT == root
    module.verify_frozen(args.out)
    module.model_guard()
    return module


def audit_prefix(m, out):
    plan, manifest, work = m.verify_frozen(out)
    _, pack = m.intake.load_prepared(work)
    expected = [(t['id'], arm) for n,t in enumerate(pack['tasks']) for arm in (('candidate','control') if (n+1)%2 else ('control','candidate'))]
    stage = out/'stage-1'
    paths = [stage/task/arm/'collection-row.json' for task,arm in expected[:39]]
    rows = [load(p) for p in paths]
    initial = {n:e['sha256'] for n,e in load(work/'snapshot-manifest.json')['files'].items()}
    pending = check_prefix(expected, [(r['task_id'],r['condition']) for r in rows])
    assert set(stage.glob('pilot-*/*/collection-row.json')) == set(paths)
    require_unstarted(stage/pending[0]/pending[1])
    require_unstarted(stage/'slots-before-40.json')
    require_unstarted(out/'stage-1.json')
    directories = []
    for row, (task,arm) in zip(rows,expected[:39],strict=True):
        trace = stage/task/arm
        assert Path(row['trace_dir']) == trace and row['mode']=='live' and row['seed']==2409
        data, request = load(trace/'result.json'), load(trace/'input.json')
        assert request['mode']=='live' and request['endpoint']=='http://127.0.0.1:8082/v1'
        assert all(k not in request for k in ('mockCalls','prefixCalls','prefixCount','rubric','goldens','expected_files'))
        assert data['cpu_scripted'] is False and data['scripted_prefix_requests']==0
        assert data['model_requests']==data['recorded_requests']==row['model_requests']==row['recorded_requests']
        assert row['files']==data['final_files']==m.intake.tree_hashes(trace/'final-wiki')
        assert load(trace/'initial-files.json') == initial
        assert load(trace/'cleanup.json')['idle'] is True
        capsule = Path(manifest['capsules'][task+'/'+arm]['path'])
        assert load(trace/'request-0001.json') == {**load(capsule),'seed':2409}
        tags = [f'{n:04d}' for n in range(1,row['recorded_requests']+1)]
        assert [p.stem.removeprefix('request-') for p in sorted(trace.glob('request-*.json'))] == tags
        assert [p.stem.removeprefix('audit-') for p in sorted(trace.glob('audit-*.json'))] == tags
        directories.append(trace)
    return plan, manifest, work, pack, rows, pending, directories


def prepare(m,args):
    args.recovery.mkdir(mode=0o700)
    plan,manifest,work,pack,rows,pending,directories = audit_prefix(m,args.out)
    assert not(args.out/'collection.lock').exists()
    hashes = inventory(directories)
    save(args.recovery/'prefix-seal.json',dict(files=hashes,rows=rows,pending=list(pending),manifest_sha256=MANIFEST_SHA))
    for name in ('progress.json','monitoring.jsonl'):
        if (args.out/name).exists():
            with (args.recovery/('before-'+name)).open('xb') as f:
                f.write((args.out/name).read_bytes())
    # Real unchanged SDK/worker, same copied runtime paths, exact frozen first
    # request, scripted transport only. This never contacts inference.
    task = next(t for t in pack['tasks'] if t['id']==pending[0])
    capsule = Path(manifest['capsules']['/'.join(pending)]['path'])
    qualification = m.invoke(work,args.recovery/'qualification',task,pending[1],2409,'qualification',capsule,calls=[])
    assert qualification['model_requests']==0 and qualification['recorded_requests']==1
    assert qualification['files']=={n:e['sha256']for n,e in load(work/'snapshot-manifest.json')['files'].items()}
    assert qualification['all_normal8192'] and not qualification['timed_out'] and not qualification['capped']
    usage = load(Path(qualification['trace_dir'])/'cpu-usage-0001.json')
    assert usage['model_generations']==0 and usage['native_full8192_with4096_reserve_fits']
    assert_inventory(hashes,directories)
    audit_prefix(m,args.out)
    record = dict(schema_version=1,created_at=m.shared.now(),study='stamped-workflow-v32-terminal-boundary-continuation',
        benchmark_impact='No model-facing effect: unchanged frozen invoke, worker, capsule, runtime, tasks, order and per-attempt timing contract. Orchestration resumes only the never-started final attempt.',
        reason='Tool-session observation became unavailable while the original collector was still live. OS observations then confirmed it exited after durably completing attempt39 and before starting40. Exact original exit status/exception is unavailable; a broken observation/output channel is suspected, not proven.',
        original_executor_commit=ROOT_COMMIT,manifest_sha256=MANIFEST_SHA,plan_sha256=sha(m.PLAN),controls_sha256=sha(m.CONTROLS),
        continuation_source_sha256=sha(__file__),prefix_seal_sha256=sha(args.recovery/'prefix-seal.json'),
        retained_complete_attempts=39,retained_model_requests=sum(r['model_requests']for r in rows),
        remaining_attempts=1,remaining_ordinal=40,remaining_condition=pending[1],seed=2409,
        qualification_model_generations=0,qualification_exact_first_request=True,qualification_no_document_changes=True,
        original_prefix_bytes_unchanged=True,all_timeouts_caps_and_failures_retained=True,original_bounds=plan['bounds'],
        parent_environment='Recreate the original frozen subprocess environment (including PATH and LANG) after the tool-provider environment changed; do not change the model server, clock, timezone or frozen inputs.',
        stopping='Any existing remaining-attempt artifact, prefix/source/dependency/capsule/runtime drift or worker/capture failure stops without retry. Never repeat or replace a completed/partial attempt.',
        review='No factual efficacy review has opened. Review all40 under the original policy/gates; retain this infrastructure continuation as an explicit limitation.',
        historical_pools_overwritten=False,release_qualified=False,product_promoted=False)
    save(args.public_record,record)
    save(args.recovery/'prepared.json',dict(public_record_sha256=sha(args.public_record),qualification=qualification))
    print(json.dumps({k:record[k]for k in ('retained_complete_attempts','retained_model_requests','remaining_ordinal','qualification_model_generations','original_prefix_bytes_unchanged')},indent=2),flush=True)


def collect(m,args):
    record,prepared = load(args.public_record),load(args.recovery/'prepared.json')
    assert record['continuation_source_sha256']==sha(__file__)
    assert prepared['public_record_sha256']==sha(args.public_record)
    assert record['prefix_seal_sha256']==sha(args.recovery/'prefix-seal.json')
    for p in (Path(__file__).resolve(),args.public_record.resolve()):
        relative=p.relative_to(MAIN)
        subprocess.run(['git','ls-files','--error-unmatch',str(relative)],cwd=MAIN,check=True,capture_output=True)
        assert not subprocess.check_output(['git','diff','HEAD','--',str(relative)],cwd=MAIN)
    plan,manifest,work,pack,rows,pending,directories = audit_prefix(m,args.out)
    seal=load(args.recovery/'prefix-seal.json');assert rows==seal['rows'] and list(pending)==seal['pending']
    assert_inventory(seal['files'],directories)
    assert record['plan_sha256']==sha(m.PLAN) and record['controls_sha256']==sha(m.CONTROLS)
    with m.shared.lock(args.out):
        m.verify_frozen(args.out);_,slots=m.model_guard()
        save(args.out/'stage-1/slots-before-40.json',slots)
        save(args.recovery/'execution-start.json',dict(started_at=m.shared.now(),source_sha256=sha(__file__),
            continuation_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=MAIN,text=True).strip(),
            public_record_sha256=sha(args.public_record),prefix_seal_sha256=sha(args.recovery/'prefix-seal.json'),
            original_executor_commit=ROOT_COMMIT,remaining_ordinal=40,original_exec_exit_status_available=False))
        task=next(t for t in pack['tasks']if t['id']==pending[0])
        capsule=Path(manifest['capsules']['/'.join(pending)]['path'])
        # Exactly one actual invocation; no retry path or generated-call repair.
        row=m.invoke(work,args.out/'stage-1',task,pending[1],2409,'live',capsule)
        rows.append(row)
        m.verify_frozen(args.out);m.model_guard();assert_inventory(seal['files'],directories)
        # Durable closure precedes nonessential stdout, unlike the lost channel.
        save(args.out/'stage-1.json',dict(schema_version=32,seed=2409,plan_sha256=sha(m.PLAN),manifest_sha256=MANIFEST_SHA,
            preflight_controls_sha256=sha(m.CONTROLS),rows=rows,technical_continuation_sha256=sha(args.public_record),
            continuation_execution_sha256=sha(args.recovery/'execution-start.json'),
            status='Collected only; review and release gates remain unproven. Includes a documented terminal-boundary infrastructure continuation.'))
        m.shared.progress(args.out,stage=1,completed=40,total=40,model_requests=sum(r['model_requests']for r in rows))
    save(args.recovery/'completion.json',dict(stage_sha256=sha(args.out/'stage-1.json'),prefix_preserved=True,completed_attempts=40))
    print('All40 collected; every original completed attempt preserved. Review/gates remain unproven.',flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','collect']);p.add_argument('--source-root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--recovery',type=Path,required=True);p.add_argument('--public-record',type=Path,required=True);p.add_argument('--frozen-parent',action='store_true',help=argparse.SUPPRESS);a=p.parse_args()
    os.umask(0o077)
    a.out=a.out.resolve(strict=True);a.recovery=a.recovery.resolve();a.public_record=a.public_record.resolve()
    if a.recovery.is_relative_to(a.source_root.resolve()) or not a.public_record.is_relative_to(MAIN):
        raise RuntimeError('Keep private continuation evidence outside frozen source and the redacted record in this checkout.')
    m=bootstrap(a)
    prepare(m,a)if a.action=='prepare'else collect(m,a)


if __name__=='__main__':main()
