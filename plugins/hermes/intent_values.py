"""Conservative current-request typed assignments; no inference or value rewriting."""
import json
import math
import re

KEY=r'(?:`[A-Za-z_][A-Za-z0-9_.\[\]-]*`|[A-Za-z_][A-Za-z0-9_.\[\]-]*)'
SCALAR=r'(?:"(?:[^"\\\r\n]|\\.)*"|true|false|null|-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)'
ITEM=KEY+r'\s+\((?:string|integer|number|boolean|null)\s+'+SCALAR+r'\)'
CLAUSE=re.compile(r'^(?:in\s+(?:`[^`\n]+`|[^,\n]+),\s*)?(?:add|set|update)\s+(?:the\s+)?frontmatter\s+keys?\s+('
    +ITEM+r'(?:\s*(?:,\s*(?:and\s+)?|and\s+)'+ITEM+r')*)(?=\s*(?:[.!?](?:\s|$)|$))',re.I)
PART=re.compile('('+KEY+r')\s+\((string|integer|number|boolean|null)\s+('+SCALAR+r')\)',re.I)


def conforms(kind,value):
    if kind=='string':return isinstance(value,str)
    if kind=='boolean':return isinstance(value,bool)
    if kind=='null':return value is None
    if isinstance(value,bool) or not isinstance(value,(int,float)) or abs(value)>2**53-1 or not math.isfinite(value):return False
    return kind=='number' or (float(value).is_integer() and abs(value)<=2**53-1)


def typed_assignments(prompt):
    prompt=prompt.strip();match=CLAUSE.match(prompt)
    if not match:return None
    suffix=prompt[match.end():].lstrip('.!? \t\r\n')
    if suffix and (not all(re.match(r'^(?:preserve|keep)\s+\S',s.strip(),re.I) for s in re.split(r'[.!?]\s*',suffix) if s.strip())
            or re.search(r'\b(?:add|set|update|delete|remove|change)\b',suffix,re.I)):
        return None
    result={}
    for part in PART.finditer(match.group(1)):
        key,kind,encoded=part.groups();key=key.strip('`');kind=kind.lower()
        try:value=json.loads(encoded)
        except ValueError:return None
        if key in result or not conforms(kind,value):return None
        result[key]={'kind':kind,'value':value}
    return result or None


def mismatch(assignments,args):
    if not assignments or not isinstance(args,dict) or args.get('action')!='set' or not isinstance(args.get('key'),str):return None
    expected=assignments.get(args.get('key'))
    if not expected:return None
    if 'value' in args and conforms(expected['kind'],args['value']) and args['value']==expected['value']:return None
    value=json.dumps(expected['value'],ensure_ascii=False,separators=(',',':'))
    return ('The current request explicitly assigns '+str(args['key'])+' the JSON value '+value+
        '. Send that value directly in frontmatter_edit without adding quote characters or changing its type. No edit was performed.')


ADDITION=re.compile(r'^(?:in\s+(?:`[^`\n]+`|[^,\n]+),\s*)?(?:add|append|insert)\s+(?:an?\s+)?(?:(?:checked|unchecked)\s+)?(?:item|task)\s+("(?:[^"\\\r\n]|\\.)*")(?=\s|[.!?]|$)',re.I)


def list_text(prompt):
    match=ADDITION.match(prompt.strip())
    if not match:return None
    try:value=json.loads(match.group(1))
    except ValueError:return None
    if not value or value!=value.strip() or '\n' in value or '\r' in value or re.match(r'^(?:[-+*]|[0-9]+[.)])\s',value):return None
    raw_tail=prompt.strip()[match.end():]
    if re.search(r'\b(?:and|or)\s*"',raw_tail,re.I):return None
    tail=re.sub(r'"(?:[^"\\\r\n]|\\.)*"|`[^`\n]*`',' ',raw_tail)
    if '"' in tail:return None
    if re.search(r'\b(?:add|append|insert|another|second|both|also|if|unless|provided|item|task)\b',tail,re.I):return None
    return value


def list_mismatch(expected,args):
    if expected is None or not isinstance(args,dict) or args.get('action')!='add-item':return None
    if isinstance(args.get('text'),str) and args['text']==expected:return None
    return ('The current request specifies exact item content. Use this JSON argument in list_edit: '+
        json.dumps({'text':expected},ensure_ascii=False,separators=(',',':'))+
        '. Preserve its capitalization and do not add list or checkbox markers. No edit was performed.')
