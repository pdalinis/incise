"""Synthetic wrapper orchestration only. No study files, models or network."""
import importlib.util
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

spec=importlib.util.spec_from_file_location('historical_audit',Path(__file__).with_name('constant_catalog_original_historical_audit_v41.py'))
h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
ACTIONS=('verify','packets','seal-facts','seal-policy','analyze')
class Workflow(unittest.TestCase):
 def fixture(self,root,action):
  events=[]
  study=SimpleNamespace(verify_frozen=Mock(side_effect=AssertionError('Live admission must not be replaced or executed')),collect=Mock(side_effect=AssertionError('Collect must not be executed')),PLAN=root/'plan',PUBLIC=root/'public',CONTROLS=root/'controls')
  def called(name):return Mock(side_effect=lambda *args:events.append(('action',name)))
  review=SimpleNamespace(stage_rows=object(),verify=called('verify'),packets=called('packets'))
  decide=SimpleNamespace(seal_facts=called('seal-facts'),seal_policy=called('seal-policy'),analyze=called('analyze'))
  args=SimpleNamespace(action=action,frozen_repo=root/'code',out=root/'out',stage=1,dest=root/('proof'if action=='verify'else'facts'),proof_dir=root/'proof',directory=root/'facts',judgments=root/'judgments.json')
  return args,study,review,decide,events
 def run_fake(self,args,study,review,decide,events,missing_receipt=False,admission_error=False):
  identities={'method':'fixed'};evidence={'raw':'unchanged'}
  def admit(*unused):
   events.append(('admit',None))
   if admission_error:raise AssertionError('No closed cohort')
   return {},None,None
  def require(path,*unused):
   events.append(('require',path.name))
   if missing_receipt:raise FileNotFoundError(path)
  def receipt(path,*unused):events.append(('receipt',path.name))
  with patch.object(h,'modules',return_value=(study,review,decide)),patch.object(h,'method_identity',return_value=identities),patch.object(h,'historical_admission',side_effect=admit),patch.object(h,'immutable_evidence',return_value=evidence),patch.object(h,'require_receipt',side_effect=require)as requirements,patch.object(h,'receipt',side_effect=receipt):
   h.run(args)
   return list(requirements.call_args_list)
 def methods(self,review,decide):return [review.verify,review.packets,decide.seal_facts,decide.seal_policy,decide.analyze]
 def test_each_action_keeps_live_admission_collector_and_scoring_methods_unchanged(self):
  with tempfile.TemporaryDirectory()as raw:
   for action in ACTIONS:
    with self.subTest(action=action):
     args,s,r,d,events=self.fixture(Path(raw),action);live,collect=s.verify_frozen,s.collect;methods=self.methods(r,d)
     required=self.run_fake(args,s,r,d,events)
     self.assertIs(s.verify_frozen,live);self.assertIs(s.collect,collect);live.assert_not_called();collect.assert_not_called()
     for before,after in zip(methods,self.methods(r,d)):self.assertIs(before,after)
     self.assertEqual(events[0],('admit',None));self.assertEqual([v for kind,v in events if kind=='action'],[action]);self.assertEqual(events[-1][0],'receipt')
     for call in required:
      self.assertEqual(call.args[2],1);self.assertEqual(call.args[4],{'raw':'unchanged'});self.assertIn(args.out/'manifest.json',call.args[3]);self.assertIn(args.out/'stage-1.json',call.args[3])
     if action=='packets':self.assertIn(args.proof_dir/'proof.json',required[0].args[3])
     elif action in ('seal-facts','seal-policy','analyze'):self.assertIn(args.directory/'manifest.json',required[0].args[3])
 def test_missing_prior_receipt_prevents_every_review_action(self):
  with tempfile.TemporaryDirectory()as raw:
   for action in ACTIONS[1:]:
    with self.subTest(action=action):
     args,s,r,d,events=self.fixture(Path(raw),action)
     with self.assertRaises(FileNotFoundError):self.run_fake(args,s,r,d,events,missing_receipt=True)
     for method in self.methods(r,d):method.assert_not_called()
     self.assertFalse(any(kind=='receipt'for kind,value in events))
 def test_no_output_is_allowed_inside_original_pool(self):
  with tempfile.TemporaryDirectory()as raw:
   for action in ACTIONS:
    with self.subTest(action=action):
     args,s,r,d,events=self.fixture(Path(raw),action)
     if action in ('verify','packets'):args.dest=args.out/'forbidden'
     else:args.directory=args.out/'forbidden'
     with self.assertRaises(AssertionError):self.run_fake(args,s,r,d,events)
     for method in self.methods(r,d):method.assert_not_called()
 def test_unclosed_cohort_and_collect_action_cannot_reach_any_review_or_model(self):
  with tempfile.TemporaryDirectory()as raw:
   for action,fail in [('verify',True),('collect',False)]:
    args,s,r,d,events=self.fixture(Path(raw),action)
    with self.assertRaises(AssertionError):self.run_fake(args,s,r,d,events,admission_error=fail)
    for method in self.methods(r,d):method.assert_not_called()
    s.collect.assert_not_called();s.verify_frozen.assert_not_called()
if __name__=='__main__':unittest.main()
