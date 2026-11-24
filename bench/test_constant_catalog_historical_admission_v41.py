"""Synthetic admission/receipt tests; no model results or network are read."""
import copy
import datetime
import importlib.util
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

spec=importlib.util.spec_from_file_location('historical_audit',Path(__file__).with_name('constant_catalog_original_historical_audit_v41.py'))
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)

class Fixture:
 def __init__(self):
  self.out=Path('/synthetic/out');self.work=Path('/synthetic/work')
  self.plan_path=Path('/synthetic/plan.json');self.public=Path('/synthetic/public.json');self.controls=Path('/synthetic/controls.json')
  self.sources={'source.py':'source-hash'};self.deps={'node':'node-hash'};self.env={'PATH':'synthetic'};self.stat={'inode':1}
  self.plan={'runtime':{'model':'/synthetic/model'},'population':{'intake_commitment':'intake','task_pack_commitment':'tasks'},'seeds':{'stage1':2417,'stage2_only_if_stage1_passes':2418}}
  self.pack={'tasks':[{'id':f'case-{n}'}for n in range(20)]}
  self.manifest={'plan_sha256':'plan-hash','sources':copy.deepcopy(self.sources),'dependencies':copy.deepcopy(self.deps),'parent_environment':copy.deepcopy(self.env),'external':{'/synthetic/probe':'probe-hash'},'capsules':{'first':{'path':'/synthetic/capsule','sha256':'capsule-hash'}},'model_stat':copy.deepcopy(self.stat),'review_policy_sha256':'policy-hash','work':str(self.work)}
  self.hashes={str(self.out/'manifest.json'):h.EXPECTED_MANIFEST_SHA256,str(self.plan_path):'plan-hash',str(self.controls):'controls-hash','/synthetic/probe':'probe-hash','/synthetic/capsule':'capsule-hash',str(self.out/'review-policy.json'):'policy-hash',str(self.work/'intake-refresh-v19.json'):h.EXPECTED_INTAKE_REFRESH_SHA256}
  self.rows=[];self.docs={}
  for n,task in enumerate(self.pack['tasks']):
   for arm in (('candidate','control')if(n+1)%2 else('control','candidate')):
    trace=Path('/synthetic/traces')/task['id']/arm
    row={'task_id':task['id'],'condition':arm,'seed':2417,'mode':'live','trace_dir':str(trace),'model_requests':1,'recorded_requests':1};self.rows.append(row)
    self.docs[str(trace/'collection-row.json')]=copy.deepcopy(row)
    self.docs[str(trace/'result.json')]={'cpu_scripted':False,'scripted_prefix_requests':0,'model_requests':1,'recorded_requests':1}
    self.docs[str(trace/'cleanup.json')]={'idle':True}
    self.docs[str(trace/'input.json')]={'mode':'live','endpoint':'http://127.0.0.1:8082/v1'}
  self.data={'rows':self.rows,'seed':2417,'plan_sha256':'plan-hash','manifest_sha256':h.EXPECTED_MANIFEST_SHA256,'preflight_controls_sha256':'controls-hash'}
  self.docs.update({str(self.out/'stage-1.json'):self.data,str(self.out/'manifest.json'):self.manifest,str(self.plan_path):self.plan,str(self.public):{'manifest_sha256':h.EXPECTED_MANIFEST_SHA256},str(self.controls):{'manifest_sha256':h.EXPECTED_MANIFEST_SHA256,'all_controls_pass':True}})
  intake=SimpleNamespace(load_prepared=Mock(return_value=({},self.pack)),commitment=Mock(return_value={'intake_commitment':'intake','task_pack_commitment':'tasks'}),verify_source=Mock(side_effect=AssertionError('Must not use live origin for historical data')))
  self.study=SimpleNamespace(PLAN=self.plan_path,PUBLIC=self.public,CONTROLS=self.controls,source_registry=Mock(return_value=self.sources),dependency_registry=Mock(return_value=self.deps),parent_environment=Mock(return_value=self.env),package_guard=Mock(),model_identity=Mock(return_value=self.stat),intake=intake)
  self.reads=[]
 def load(self,path):
  key=str(path);self.reads.append(key)
  if key not in self.docs:raise FileNotFoundError(key)
  return copy.deepcopy(self.docs[key])
 def sha(self,path):return self.hashes[str(path)]
 def admit(self):
  with patch.object(h,'load',side_effect=self.load),patch.object(h,'sha',side_effect=self.sha),patch.object(h.subprocess,'check_output',side_effect=AssertionError('Historical admission must not consult current clock')):
   return h.historical_admission(self.study,self.out,1)

class Admission(unittest.TestCase):
 def test_closed_synthetic_metadata_passes_without_current_clock_or_live_origin(self):
  f=Fixture();data,work,pack=f.admit();self.assertEqual(len(data['rows']),40);self.assertEqual(work,f.work);self.assertEqual(pack,f.pack);f.study.intake.verify_source.assert_not_called()
 def test_missing_or_partial_closure_fails_before_individual_outcomes(self):
  for mode in ['missing','partial']:
   f=Fixture()
   if mode=='missing':del f.docs[str(f.out/'stage-1.json')]
   else:f.data['rows']=f.rows[:-1]
   with self.assertRaises((AssertionError,FileNotFoundError)):f.admit()
   self.assertEqual(f.reads,[str(f.out/'stage-1.json')]);f.study.source_registry.assert_not_called();f.study.dependency_registry.assert_not_called()
 def test_every_frozen_binding_and_closure_is_checked(self):
  cases={
   'manifest':lambda f:f.hashes.__setitem__(str(f.out/'manifest.json'),'changed'),
   'plan':lambda f:f.manifest.__setitem__('plan_sha256','changed'),
   'source':lambda f:f.manifest.__setitem__('sources',{'bad':'bad'}),
   'dependency':lambda f:f.manifest.__setitem__('dependencies',{'bad':'bad'}),
   'environment':lambda f:f.manifest.__setitem__('parent_environment',{'bad':'bad'}),
   'package':lambda f:setattr(f.study.package_guard,'side_effect',AssertionError('Package drift')),
   'public-binding':lambda f:f.docs[str(f.public)].__setitem__('manifest_sha256','changed'),
   'controls-binding':lambda f:f.docs[str(f.controls)].__setitem__('manifest_sha256','changed'),
   'controls-failed':lambda f:f.docs[str(f.controls)].__setitem__('all_controls_pass',False),
   'external':lambda f:f.hashes.__setitem__('/synthetic/probe','changed'),
   'capsule':lambda f:f.hashes.__setitem__('/synthetic/capsule','changed'),
   'model-stat':lambda f:f.manifest.__setitem__('model_stat',{'inode':2}),
   'review-policy':lambda f:f.manifest.__setitem__('review_policy_sha256','changed'),
   'snapshot':lambda f:setattr(f.study.intake.load_prepared,'side_effect',AssertionError('Snapshot drift')),
   'intake-commitment':lambda f:f.plan['population'].__setitem__('intake_commitment','changed'),
   'task-commitment':lambda f:f.plan['population'].__setitem__('task_pack_commitment','changed'),
   'recorded-day-metadata':lambda f:f.hashes.__setitem__(str(f.work/'intake-refresh-v19.json'),'changed'),
   'order':lambda f:f.data.__setitem__('rows',list(reversed(f.rows))),
   'cohort-plan':lambda f:f.data.__setitem__('plan_sha256','changed'),
   'cohort-manifest':lambda f:f.data.__setitem__('manifest_sha256','changed'),
   'cohort-controls':lambda f:f.data.__setitem__('preflight_controls_sha256','changed'),
   'cohort-seed':lambda f:f.data.__setitem__('seed',2419),
   'row-seed':lambda f:f.rows[0].__setitem__('seed',2419),
   'row-mode':lambda f:f.rows[0].__setitem__('mode','scripted'),
  }
  for name,change in cases.items():
   with self.subTest(name=name):
    f=Fixture();change(f)
    with self.assertRaises(AssertionError):f.admit()
 def test_each_actual_row_and_termination_contract_is_checked(self):
  for name in ['row','cpu','prefix','counts','cleanup','input-mode','endpoint','mockCalls','prefixCalls','prefixCount','rubric','goldens','expected_files','tasks']:
   with self.subTest(name=name):
    f=Fixture();trace=Path(f.rows[0]['trace_dir'])
    if name=='row':f.docs[str(trace/'collection-row.json')]['extra']='changed'
    elif name=='cpu':f.docs[str(trace/'result.json')]['cpu_scripted']=True
    elif name=='prefix':f.docs[str(trace/'result.json')]['scripted_prefix_requests']=1
    elif name=='counts':f.docs[str(trace/'result.json')]['model_requests']=0
    elif name=='cleanup':f.docs[str(trace/'cleanup.json')]['idle']=False
    elif name=='input-mode':f.docs[str(trace/'input.json')]['mode']='qualification'
    elif name=='endpoint':f.docs[str(trace/'input.json')]['endpoint']='http://127.0.0.1:1/v1'
    else:f.docs[str(trace/'input.json')][name]=[]
    with self.assertRaises(AssertionError):f.admit()

class Receipts(unittest.TestCase):
 def test_method_and_bound_artifacts_must_stay_identical(self):
  with tempfile.TemporaryDirectory()as raw:
   root=Path(raw);artifact=root/'artifact.json';artifact.write_text('{}');p=root/'receipt.json';identities={'method.py':'method-hash'}
   h.save(p,{'method_sources':identities,'bound_files':{str(artifact.resolve()):h.sha(artifact)},'stage':1,'model_payloads_changed':False,'original_collector_unmodified':True,'scoring_rules_unchanged':True,'model_generations_by_auditor':0,'immutable_evidence_files':0,'immutable_evidence_sha256':h.evidence_digest({})});before=p.read_bytes();h.require_receipt(p,identities,1,[artifact],{})
   with self.assertRaises(AssertionError):h.require_receipt(p,{'method.py':'changed'},1,[artifact],{})
   artifact.write_text('{"changed":true}')
   with self.assertRaises(AssertionError):h.require_receipt(p,identities,1,[artifact],{})
   self.assertEqual(p.read_bytes(),before)
 def test_receipt_refuses_wrong_stage_changed_tree_relocation_and_false_method_claims(self):
  with tempfile.TemporaryDirectory()as raw:
   root=Path(raw);old=root/'old';new=root/'new';old.mkdir();new.mkdir();artifact=old/'proof.json';artifact.write_text('{}');moved=new/'proof.json';moved.write_bytes(artifact.read_bytes());path=new/'receipt.json';identities={'method':'hash'};evidence={'raw-file':'raw-hash'}
   original=dict(method_sources=identities,bound_files={str(artifact.resolve()):h.sha(artifact)},stage=1,model_payloads_changed=False,original_collector_unmodified=True,scoring_rules_unchanged=True,model_generations_by_auditor=0,immutable_evidence_files=1,immutable_evidence_sha256=h.evidence_digest(evidence))
   path.write_text(json.dumps(original));h.require_receipt(path,identities,1,[artifact],evidence)
   for stage,bindings,tree in [(2,[artifact],evidence),(1,[moved],evidence),(1,[artifact],{'raw-file':'changed'}),(1,[artifact],{})]:
    with self.subTest(stage=stage,bindings=str(bindings),tree=tree):
     with self.assertRaises(AssertionError):h.require_receipt(path,identities,stage,bindings,tree)
   for key,value in [('model_payloads_changed',True),('original_collector_unmodified',False),('scoring_rules_unchanged',False),('model_generations_by_auditor',1),('model_generations_by_auditor',False)]:
    broken=copy.deepcopy(original);broken[key]=value;path.write_text(json.dumps(broken))
    with self.assertRaises(AssertionError):h.require_receipt(path,identities,1,[artifact],evidence)
 def test_receipt_records_real_clock_without_requiring_it_match_synthetic_historical_day(self):
  with tempfile.TemporaryDirectory()as raw:
   root=Path(raw);out=root/'out';out.mkdir();work=root/'work';work.mkdir();(out/'manifest.json').write_text(json.dumps({'work':str(work)}));(work/'intake-refresh-v19.json').write_text(json.dumps({'new_date':'2000-01-01'}));bound=root/'artifact';bound.write_text('unchanged');p=root/'receipt.json'
   with patch.object(h,'immutable_evidence',return_value={}):
    h.receipt(p,{'method':'hash'},out,1,[bound],{})
    with self.assertRaises(FileExistsError):h.receipt(p,{'method':'hash'},out,1,[bound],{})
   d=h.load(p);self.assertEqual(d['actual_audit_local_day'],datetime.date.today().isoformat());self.assertEqual(d['recorded_intake_day'],'2000-01-01');self.assertEqual(d['model_generations_by_auditor'],0);self.assertTrue(d['scoring_rules_unchanged'])
 def test_evidence_change_refuses_before_publishing_receipt(self):
  with tempfile.TemporaryDirectory()as raw:
   p=Path(raw)/'refused.json'
   with patch.object(h,'immutable_evidence',return_value={'changed':'hash'}):
    with self.assertRaises(AssertionError):h.receipt(p,{},Path(raw),1,[],{})
   self.assertFalse(p.exists())
 def test_inventory_detects_raw_changes_and_forbids_symlinks(self):
  with tempfile.TemporaryDirectory()as raw:
   root=Path(raw);out=root/'out';out.mkdir();work=root/'work';work.mkdir()
   for name in ['review-policy.json','server-props.json','slots-before.json','stage-1.json']:(out/name).write_text('{}')
   (out/'manifest.json').write_text(json.dumps({'work':str(work)}))
   for name in ['tasks.json','snapshot-manifest.json','intake-seal.json','intake-refresh-v19.json']:(work/name).write_text('{}')
   for folder in [out/'first-requests',out/'qualification',out/'stage-1',work/'snapshot']:folder.mkdir()
   a=work/'snapshot/page.txt';a.write_text('original');before=h.immutable_evidence(out,1);a.write_text('changed');self.assertNotEqual(h.immutable_evidence(out,1),before)
   (work/'snapshot/link.txt').symlink_to(a)
   with self.assertRaises(AssertionError):h.immutable_evidence(out,1)

if __name__=='__main__':unittest.main()
