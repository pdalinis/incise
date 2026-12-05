"""Freeze full Hermes Studio/original populations at parent-state repair source."""
from pathlib import Path
import ast,datetime,hashlib,json,subprocess
read=lambda p:json.loads(Path(p).read_text());sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
    with Path(p).open('x') as stream:json.dump(d,stream,indent=2);stream.write('\n')
out=Path(__file__).resolve().parent
focus=read('bench/mellum_hermes_normal_v76_nested_state_20261204_plan.json')
bridge='bench/results/mellum_nested_checkbox_state_v1_20261204/retained-pi-verification.json'
pair='bench/results/mellum_nested_state_focused_pair_v1_20261204.json'
commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()
for old,new,oldop,newop,oldfreeze,newfreeze,original in [
    ('mellum_hermes_normal_v72_studio_20261204','mellum_hermes_normal_v77_studio_20261204','mellum_hermes_normal_v72_operator_v1_20261204','mellum_hermes_normal_v77_operator_v1_20261204','mellum_studio_regression_freeze_v15_20261204.json','mellum_studio_regression_freeze_v16_20261204.json',False),
    ('mellum_hermes_normal_v73_original_20261204','mellum_hermes_normal_v78_original_20261204','mellum_hermes_normal_v73_operator_v1_20261204','mellum_hermes_normal_v78_operator_v1_20261204','mellum_original_regression_freeze_v3_20261204.json','mellum_original_regression_freeze_v4_20261204.json',True),
]:
    p=Path('bench')/(new+'_plan.json');previous=read(Path('bench')/(old+'_plan.json'));plan=json.loads(json.dumps(previous))
    plan.update(name=new,at=datetime.datetime.now(datetime.timezone.utc).isoformat(),executor_commit=commit,
        source_sha256={**{p:sha(p) for p in previous['source_sha256']},**focus['source_sha256']},
        results={s:'bench/results/'+new+'_'+s for s in ['cpu','live']},retained_pi_bridge=bridge,
        entry_verifications=['bench/results/mellum_hermes_studio_entry_v2_20261204.json'] if original else [pair,bridge],
        hypothesis='Complete exposed '+('original72turn64case' if original else 'Studio72')+' Hermes regression preserves exact requested documents and factual final replies after verified task-parent state binding and wrong-operation guard.',
        benchmark_impact='Current-source complete composition regression. Allcases,seeds,fixtures,oracles,decoding and strict auditors retained. New independent7 still required. Historical Pi128 may be retained only by explicit current compatibility bridge after paired focus.',
        prior_attempt={'plan':'bench/'+old+'_plan.json','reason':'Zero actual calls;partial scripted preflight deliberately cancelled before source change after Pi48 failed. Partial evidence and exit130 retained.'},
        scope='Complete exposed '+('original Atlas72turns/64cases including8resumed' if original else 'Studio72,all36workflows,seeds4/5')+' at parent-state source;not fresh/globalRC.',
        stopping_rule='Current full scripted72,paired focused parent-state recovery and explicit retained Pi bridge before actualcalls;originalactual also requires completedStudio. Review every whole reply,document diff and actual check;stop first real failure. No completed-case retries or source/decoding tuning between hosts/seeds.',
        limitations=['Exposed development content,not independent or blinded.','All earlier failures,cancelled CPU and unused plans preserved.','OldPi40/45 are historical modelcalls with explicit source no-effect proof,never repinned.','Exact Mellum alias explicit safe-routed only.','New independent7,final packages/version/source bridge/docs/site/platformCI/publication remain required.'],
        source_epoch_declaration='Parent-state binding and guard fixed before any independent7 authoring;no newcorpus tuned into this implementation.')
    if not original:plan['ambiguity_targets']='bench/results/mellum_declared_ambiguity_v25_20261204/ambiguity-targets.json'
    assert plan['cases']==previous['cases'];write(p,plan)
    if not original:
        target=Path(plan['ambiguity_targets']);target.parent.mkdir();t=read(previous['ambiguity_targets'])
        t.update(plan=str(p),plan_sha256=sha(p),scope='Unchanged Studio ambiguity targets,predeclared for Hermes77 at parent-state source.');write(target,t)
    f=read('bench/results/mellum_nested_state_focus_freeze_v1_20261204.json')
    f.update(at=plan['at'],scope='Current Hermes '+('original78' if original else 'Studio77')+' source freeze;CPU may precede focused admission,actual may not.',source_commit=commit,plans_sha256={str(p):sha(p)},source_union_sha256={**f['source_union_sha256'],**plan['source_sha256']})
    assert all(sha(p)==v for p,v in f['source_union_sha256'].items());write(Path('bench/results')/newfreeze,f)
    operator=Path('bench/results')/newop;operator.mkdir();prior=Path('bench/results')/oldop
    names=['assess.py','review.py','inspect-row.py','wait-inspect.py','closeout.py','admit.py']+([] if original else ['cpu-proof.py'])
    for filename in names:
        s=(prior/filename).read_text().replace(old,new).replace(oldop,newop).replace(oldfreeze,newfreeze).replace('mellum-v72-review','mellum-v77-review').replace('mellum-v73-review','mellum-v78-review').replace('Hermes72','Hermes77').replace('Hermes73','Hermes78')
        if original and filename=='admit.py':
            s=s.replace('mellum_pi_kb_regression_v40_studio_20261204_plan.json','mellum_pi_kb_regression_v45_original_20261204_plan.json')
            s=s.replace("read(prior)['n'] == read(prior)['pass'] == 72", "read(prior)['n'] == read(prior)['pass'] == 56")
        ast.parse(s);(operator/filename).write_text(s)
    if original:
        s=(out.parent/'mellum_entry_cell_binding_v1_20261204/hermes-original-cpu-proof.py').read_text().replace(old,new).replace(oldfreeze,newfreeze)
        (operator/'cpu-proof.py').write_text(s)
    print(json.dumps({'plan':str(p),'source_union':len(f['source_union_sha256']),'actual_model_calls':0}))
