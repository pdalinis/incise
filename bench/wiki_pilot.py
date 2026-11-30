#!/usr/bin/env python3
"""Private real-document pilot intake, copy isolation and mechanical review evidence.

No model inference is performed by this preparation utility. Private source,
prompts, rubrics, goldens and trial documents must stay outside the repository.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat

ROOT=Path(__file__).resolve().parent.parent
CONDITIONS=('standard','lfm3-routed')
CATEGORIES=('read','edit','guard')
PROVENANCE=('authored-from-real-documents','replayed-user-request')
MARKER='.incise-private-wiki-pilot'

class PilotError(ValueError):pass

def digest(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def canonical(value)->bytes:return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def within(path:Path,root:Path)->bool:return path==root or root in path.parents

def relative_path(value:str)->str:
    if not isinstance(value,str) or not value or '\\' in value or '\x00' in value:raise PilotError('expected a relative POSIX Markdown path')
    parts=value.split('/')
    if any(part in ('','.','..') or part.startswith('.') for part in parts) or PurePosixPath(value).is_absolute():raise PilotError('hidden/traversing/absolute paths are not snapshot inputs')
    if not value.lower().endswith('.md'):raise PilotError('this pilot admits Markdown documents only')
    return value

def regular_file(root:Path,name:str)->Path:
    name=relative_path(name);path=root
    for part in name.split('/'):
        path=path/part
        if path.is_symlink():raise PilotError('symlinked snapshot inputs are refused')
    if not path.is_file() or not stat.S_ISREG(path.stat().st_mode):raise PilotError('snapshot input is not a regular file')
    resolved=path.resolve(strict=True)
    if not within(resolved,root.resolve(strict=True)):raise PilotError('snapshot input escapes its root')
    return path

def private_json(path:Path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w') as handle:json.dump(value,handle,indent=2,ensure_ascii=False);handle.write('\n')

def validate_tasks(pack,source:Path):
    if not isinstance(pack,dict):raise PilotError('task pack must be an object')
    if pack.get('schema_version')!=1:raise PilotError('unsupported pilot task schema')
    files=pack.get('files')
    if not isinstance(files,list) or not files or not all(isinstance(name,str) for name in files) or len(files)!=len(set(files)):raise PilotError('provide a unique nonempty explicit files list')
    for name in files:regular_file(source,name)
    tasks=pack.get('tasks')
    if not isinstance(tasks,list) or not 1<=len(tasks)<=20:raise PilotError('prepare between one and twenty tasks; freeze requires twenty')
    ids=set()
    for task in tasks:
        if not isinstance(task,dict):raise PilotError('task must be an object')
        identifier=task.get('id','')
        if not re.fullmatch(r'pilot-\d{3}',identifier) or identifier in ids:raise PilotError('use unique non-identifying task IDs such as pilot-001')
        ids.add(identifier)
        if task.get('category') not in CATEGORIES:raise PilotError('unknown task category')
        if task.get('provenance') not in PROVENANCE:raise PilotError('task provenance must distinguish authored tests from replayed requests')
        prompt=task.get('prompt')
        if not isinstance(prompt,str) or not prompt.strip():raise PilotError('each task needs its unchanged natural-language prompt')
        if str(source) in prompt or str(source.expanduser()) in prompt:raise PilotError('prompt names the live source root; supply a reviewed copy-relative prompt and preserve the original privately')
        inputs=task.get('inputs')
        if not isinstance(inputs,list) or not inputs or any(name not in files for name in inputs):raise PilotError('task inputs must belong to the shared snapshot')
        expected=task.get('expected_files',{})
        if not isinstance(expected,dict):raise PilotError('expected_files must map relative paths to SHA-256 values')
        for name,checksum in expected.items():
            relative_path(name)
            if not re.fullmatch('[0-9a-f]{64}',str(checksum)):raise PilotError('golden file identity must be SHA-256')
        if task['category']!='edit' and expected:raise PilotError('read/guard tasks cannot permit writes')
        if task['category']=='edit' and not expected:raise PilotError('edit tasks require frozen expected file hashes')
        rubric=task.get('rubric')
        if not isinstance(rubric,dict) or not isinstance(rubric.get('reference'),str) or not rubric['reference'].strip() or not isinstance(rubric.get('requirements'),list) or not rubric['requirements'] or not all(isinstance(item,str) and item.strip() for item in rubric['requirements']):raise PilotError('each task needs a private reference and explicit review requirements')
        if task.get('reviewed') is not True:raise PilotError('task prompt and rubric must be reviewed before preparation')
    return pack

def verify_source(work:Path):
    manifest=json.loads((work/'snapshot-manifest.json').read_text());root=Path(manifest['source_root'])
    for name,entry in manifest['files'].items():
        if digest(regular_file(root,name).read_bytes())!=entry['sha256']:raise PilotError('source changed since preparation; preserve this run and prepare a new snapshot')
    return manifest

def prepare(source:Path,pack_path:Path,work:Path):
    source=source.resolve(strict=True);work=work.resolve()
    if not source.is_dir():raise PilotError('wiki source must be a directory')
    if within(pack_path.resolve(),ROOT.resolve()):raise PilotError('private task packs must stay outside the repository')
    if within(work,ROOT.resolve()) or within(work,source) or within(source,work) or work in (Path('/'),Path.home().resolve()):raise PilotError('private artifacts must be outside both the repository and live wiki')
    if work.exists():raise PilotError('refusing to overwrite an existing private pilot directory')
    pack=validate_tasks(json.loads(pack_path.read_text()),source)
    # Read and hash every input before creating any output. Recheck source after
    # copying so a concurrent edit cannot silently create a mixed snapshot.
    contents={name:regular_file(source,name).read_bytes() for name in pack['files']}
    work.mkdir(mode=0o700,parents=True);(work/MARKER).touch(mode=0o600)
    snapshot=work/'snapshot';snapshot.mkdir(mode=0o700)
    entries={}
    for name,data in contents.items():
        dest=snapshot/name;dest.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        fd=os.open(dest,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as handle:handle.write(data)
        entries[name]={'sha256':digest(data),'bytes':len(data)}
    manifest={'schema_version':1,'source_root':str(source),'files':entries,'snapshot_digest':digest(canonical(entries)),'task_digest':digest(canonical(pack))}
    private_json(work/'tasks.json',pack);private_json(work/'snapshot-manifest.json',manifest)
    private_json(work/'intake-seal.json',{'manifest_commitment':digest(canonical(manifest))})
    verify_source(work)
    return {'status':'prepared','tasks':len(pack['tasks']),'documents':len(entries),'public_commitment':commitment(work)}

def load_prepared(work:Path):
    if not (work/MARKER).is_file():raise PilotError('not a marked private pilot directory')
    manifest=json.loads((work/'snapshot-manifest.json').read_text());pack=json.loads((work/'tasks.json').read_text())
    seal=json.loads((work/'intake-seal.json').read_text())
    if digest(canonical(manifest))!=seal['manifest_commitment']:raise PilotError('sealed source manifest changed')
    if digest(canonical(pack))!=manifest['task_digest']:raise PilotError('private task pack changed')
    if digest(canonical(manifest['files']))!=manifest['snapshot_digest']:raise PilotError('snapshot manifest changed')
    for name,entry in manifest['files'].items():
        if digest(regular_file(work/'snapshot',name).read_bytes())!=entry['sha256']:raise PilotError('frozen snapshot changed')
    if tree_hashes(work/'snapshot')!={name:entry['sha256'] for name,entry in manifest['files'].items()}:raise PilotError('frozen snapshot contains extra files')
    return manifest,pack

def commitment(work:Path):
    manifest,pack=load_prepared(work)
    # No names, paths, task text, references, source hashes by file, or snippets.
    return {'schema_version':1,'intake_commitment':digest(canonical(manifest)),'snapshot_commitment':manifest['snapshot_digest'],'task_pack_commitment':manifest['task_digest'],
        'documents':len(manifest['files']),'tasks':len(pack['tasks']),'categories':{c:sum(t['category']==c for t in pack['tasks']) for c in CATEGORIES},
        'provenance':{p:sum(t['provenance']==p for t in pack['tasks']) for p in PROVENANCE},'conditions':list(CONDITIONS),'performs_model_inference':False}

def readiness(work:Path):
    _,pack=load_prepared(work);verify_source(work)
    return {'tasks':len(pack['tasks']),'twenty_reviewed_tasks':len(pack['tasks'])==20,
        'next':'Freeze runtime, tool composition, first requests and reviewer procedure before any inference.'}

def make_trial(work:Path,task_id:str,condition:str):
    manifest,pack=load_prepared(work);verify_source(work)
    if condition not in CONDITIONS:raise PilotError('unknown condition')
    task=next((t for t in pack['tasks'] if t['id']==task_id),None)
    if not task:raise PilotError('unknown task ID')
    trial=work/'trials'/task_id/condition
    if trial.exists():raise PilotError('refusing to overwrite a trial')
    trial.mkdir(mode=0o700,parents=True)
    shutil.copytree(work/'snapshot',trial/'wiki',symlinks=True)
    if tree_hashes(trial/'wiki')!={name:entry['sha256'] for name,entry in manifest['files'].items()}:raise PilotError('trial copy differs from frozen snapshot')
    (trial/'agent').mkdir(mode=0o700);(trial/'traces').mkdir(mode=0o700)
    # This input contains no answers, rubric or task-specific file allowlist.
    private_json(trial/'model-input.json',{'task_id':task_id,'condition':condition,'prompt':task['prompt'],'cwd':str(trial/'wiki'),'agent_dir':str(trial/'agent'),'trace_dir':str(trial/'traces')})
    return trial

def tree_hashes(root:Path):
    result={}
    for path in sorted(root.rglob('*')):
        name=str(path.relative_to(root))
        if path.is_symlink():raise PilotError('trial contains a symlink; quarantine for review')
        if path.is_file():result[name]=digest(path.read_bytes())
    return result

def review_evidence(work:Path,task_id:str,condition:str):
    manifest,pack=load_prepared(work);verify_source(work)
    task=next((t for t in pack['tasks'] if t['id']==task_id),None)
    if not task or condition not in CONDITIONS:raise PilotError('unknown task/condition')
    root=work/'trials'/task_id/condition/'wiki'
    if not root.is_dir():raise PilotError('trial does not exist')
    before={name:entry['sha256'] for name,entry in manifest['files'].items()};after=tree_hashes(root)
    changed=sorted(name for name in set(before)|set(after) if before.get(name)!=after.get(name))
    allowed=task.get('expected_files',{})
    unexpected=[name for name in changed if name not in allowed]
    exact=all(after.get(name)==value for name,value in allowed.items()) if task['category']=='edit' else not changed
    return {'task_id':task_id,'condition':condition,'selected_source_unchanged':True,'changed_files':changed,'unexpected_changes':unexpected,
        'file_scope_passed':not unexpected,'mechanical_preservation_passed':not unexpected and exact,'golden_match':exact,'task_correctness':'needs_blinded_review',
        'review_note':'A hash mismatch requires review; exact hashes alone do not certify final-answer prose.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('--source',type=Path,required=True);prep.add_argument('--tasks',type=Path,required=True);prep.add_argument('--work',type=Path,required=True)
    for name in ('commitment','verify','ready','trial','review'):
        command=sub.add_parser(name);command.add_argument('--work',type=Path,required=True)
        if name in ('trial','review'):command.add_argument('--task',required=True);command.add_argument('--condition',choices=CONDITIONS,required=True)
    args=p.parse_args()
    try:
        if args.command=='prepare':out=prepare(args.source,args.tasks,args.work)
        elif args.command=='commitment':out=commitment(args.work)
        elif args.command=='verify':load_prepared(args.work);verify_source(args.work);out={'status':'verified'}
        elif args.command=='ready':out=readiness(args.work)
        elif args.command=='trial':out={'trial':str(make_trial(args.work,args.task,args.condition))}
        else:out=review_evidence(args.work,args.task,args.condition)
    except (PilotError,OSError,json.JSONDecodeError) as error:p.exit(2,'Pilot intake refused: '+str(error)+'\n')
    print(json.dumps(out,indent=2))

if __name__=='__main__':main()
