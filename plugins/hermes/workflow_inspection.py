"""Read-only structural inspection and a context-local CLI hash guard."""
from contextlib import contextmanager
from contextvars import ContextVar
import json
import os
import re

_ACTIVE=ContextVar('incise_input_inspection',default=None)


class InspectionError(ValueError):
    def __init__(self,message,code=1):
        super().__init__(message);self.code=code


@contextmanager
def input_guard(path, expected_hash):
    if not isinstance(expected_hash,str) or not re.fullmatch('[0-9a-f]{64}',expected_hash):
        raise InspectionError('No valid inspection hash is available; no edit was attempted.')
    token=_ACTIVE.set((os.path.normcase(os.path.realpath(path)),expected_hash))
    try:yield
    finally:_ACTIVE.reset(token)


def current_input_hash(path):
    active=_ACTIVE.get()
    if active is None:return None
    if os.path.normcase(os.path.realpath(path))!=active[0]:
        raise InspectionError('The inspected path changed before editing; inspect it again. No edit was attempted.',3)
    return active[1]


def inspect_before_edit(tool_name,args,invoke,check_read):
    path=args.get('path') or args.get('file')
    if not isinstance(path,str) or not path.strip():return None
    path=os.path.expanduser(path)
    denied=check_read(path)
    if denied:raise InspectionError(denied)
    reader={'table_edit':'tables','list_edit':'lists','section_edit':'outline','frontmatter_edit':'keys'}[tool_name]
    calls=[[reader,path]]
    if tool_name=='table_edit':
        target={'table':args.get('table')}
        if 'where' in args:target['where']=args['where']
        calls.append(['rows',path,'--args',json.dumps(target)])
    reports=[];expected=None
    for call in calls:
        code,payload,_=invoke(call)
        if code!=0 or payload.get('ok') is False:
            raise InspectionError(payload.get('error') or f'Incise inspection exited {code}.',code)
        digest=payload.get('hash')
        if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):raise InspectionError('The structural inspection returned no valid document hash; no edit was attempted.')
        if expected and digest!=expected:
            raise InspectionError('The document changed during structural inspection; inspect it again before editing.',3)
        expected=digest;reports.append(payload)
    return {'schema_version':1,'source':'incise','path':path,'hash':expected,'readers':[call[0] for call in calls],'reports':reports}
