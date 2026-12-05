"""Pure workflow guard for generic Markdown file edits; not a shell/security sandbox."""
import re
from pathlib import PurePath


def structure(text):
    lines=text.replace('\r\n','\n').splitlines()
    if lines:lines[0]=lines[0].lstrip('\ufeff')
    result={'frontmatter':[],'table':[],'list':[],'section':[]}
    skip=set();start=0;ordered={}
    if lines and lines[0].lstrip('\ufeff') in ('---','+++'):
        marker=lines[0].lstrip('\ufeff')
        end=next((i for i in range(1,len(lines)) if lines[i]==marker),len(lines)-1)
        result['frontmatter']=lines[:end+1];skip.update(range(end+1));start=end+1
        for i in range(end+1):ordered[i]=('frontmatter',lines[i])
    fence=None
    for i in range(start,len(lines)):
        line=lines[i]
        match=re.match(r'^ {0,3}(`{3,}|~{3,})',line)
        if fence:
            result['section'].append(('fence',line));ordered[i]=('fence',line);skip.add(i)
            if match and match[1][0]==fence[0] and len(match[1])>=len(fence):fence=None
        elif match:
            fence=match[1];result['section'].append(('fence',line));ordered[i]=('fence',line);skip.add(i)
    def cells(line):
        parts=re.split(r'(?<!\\)\|',line.strip())
        if parts and not parts[0].strip():parts=parts[1:]
        if parts and not parts[-1].strip():parts=parts[:-1]
        return parts
    for i in range(start,len(lines)-1):
        if i in skip or i+1 in skip or '|' not in lines[i]+lines[i+1]:continue
        parts=cells(lines[i+1])
        if parts and all(re.fullmatch(r'\s*:?-{3,}:?\s*',p) for p in parts):
            j=i
            while j<len(lines) and lines[j].strip() and (j<=i+1 or '|' in lines[j]):
                result['table'].append(lines[j]);ordered[j]=('table',lines[j]);skip.add(j);j+=1
    for i in range(start,len(lines)):
        if i in skip:continue
        line=lines[i]
        if re.match(r'^ {0,3}#{1,6}(?:\s|$)',line):
            result['section'].append(('heading',line));ordered[i]=('heading',line)
        elif re.match(r'^\s*(?:[-+*]|\d+[.)])\s+',line):
            result['list'].append(line);ordered[i]=('list',line)
        elif re.fullmatch(r' {0,3}(?:={3,}|-{3,})\s*',line):
            previous=lines[i-1] if i and lines[i-1].strip() else ''
            result['section'].append(('setext-or-rule',previous,line));ordered[i]=('setext-or-rule',previous,line)
    if ordered:result['section'].append(('structure-order',tuple(ordered[i] for i in sorted(ordered))))
    return result


def changed_family(before,after):
    left,right=structure(before),structure(after)
    for family in ('frontmatter','table','list','section'):
        if left[family]!=right[family]:return family
    blocks=lambda value: [b for b in re.split(r'\n[ \t]*\n',value.replace('\r\n','\n').strip()) if b.strip()]
    if len(blocks(before))!=len(blocks(after)):return 'section'
    # A paragraph insertion/removal belongs to a section operation. A narrow
    # replacement inside one existing paragraph is allowed to stay generic.
    first=0
    while first<min(len(before),len(after)) and before[first]==after[first]:first+=1
    tail=0
    while tail<min(len(before)-first,len(after)-first) and before[-tail-1]==after[-tail-1]:tail+=1
    old=before[first:len(before)-tail if tail else len(before)]
    new=after[first:len(after)-tail if tail else len(after)]
    if '\n\n' in old.replace('\r\n','\n') or '\n\n' in new.replace('\r\n','\n'):return 'section'
    return None


def generic_change(tool,args,before,exists=True,structured_request=None):
    """Return the operation family to use, None for ordinary/native refusals.

    before is an observed file snapshot supplied by the harness. This function
    never edits a file, guesses a locator, grants permission, or executes code.
    """
    path=args.get('path') or args.get('file_path')
    if not isinstance(path,str) or PurePath(path).suffix.lower() not in {'.md','.markdown'}:return None
    if tool in {'write','write_file'}:
        after=args.get('content')
        if not isinstance(after,str):return None
        if before==after:return None
        if structured_request:return structured_request
        if not exists:
            nonblank=[line for line in after.splitlines() if line.strip()]
            if len(nonblank)<=1 and not re.match(r'^\s*(?:[-+*]|\d+[.)])\s+',after) and not after.startswith(('---','+++')):return None
        signature=structure(before)
        if any(signature.values()):return 'section'
        return changed_family(before,after)
    if tool not in {'patch','edit'}:return None
    edits=args.get('edits') if tool=='edit' else [{'oldText':args.get('old_string'),'newText':args.get('new_string')}]
    if not isinstance(edits,list):return None
    normalized=before.replace('\r\n','\n');spans=[]
    for edit in edits:
        if not isinstance(edit,dict):return None
        old,new=edit.get('oldText'),edit.get('newText')
        if not isinstance(old,str) or not isinstance(new,str) or not old:return None
        old,new=old.replace('\r\n','\n'),new.replace('\r\n','\n')
        count=normalized.count(old)
        if not count:return None
        if count!=1 and not (tool=='patch' and args.get('replace_all')):return None
        position=0
        for _ in range(count):
            at=normalized.index(old,position);spans.append((at,at+len(old),new));position=at+len(old)
    spans.sort()
    if any(a[1]>b[0] for a,b in zip(spans,spans[1:])):return None
    after=normalized
    for start,end,value in reversed(spans):after=after[:start]+value+after[end:]
    if normalized!=after and structured_request:return structured_request
    return changed_family(normalized,after)


def mellum_patch_refusal(args,before):
    """Require the native patch backend to take its exact-match branch.

    A missed locator is not a native refusal: Hermes may fuzzily replace a
    different span. Do not normalize here; that would predict another backend
    strategy rather than prove the exact branch. The caller scopes this check
    to observed Markdown bytes and the explicitly selected Mellum profile.
    """
    old,new=args.get('old_string'),args.get('new_string')
    replace_all=args.get('replace_all',False)
    if (args.get('mode','replace')!='replace' or not isinstance(old,str)
            or not old.strip() or not isinstance(new,str) or type(replace_all) is not bool):
        return ('Cannot verify this Markdown patch as an exact replacement. '
                'Use the Incise structural readers and edit tools for structural changes. '
                'For a narrow prose correction, read the file and supply nonempty exact '
                'old_string and new_string in replace mode.')
    # The backend strips a leading BOM before matching. An exact match must
    # therefore be established in those same bytes, not against the raw BOM.
    content=before[1:] if before.startswith('\ufeff') else before
    count=content.count(old)
    if not count or (count!=1 and not replace_all):
        return ('This Markdown patch has no unique exact locator; fuzzy replacement '
                'is not permitted. Use the Incise structural readers and edit tools '
                'for structural changes. For a narrow prose correction, read the file '
                'and copy the exact text without display line numbers or separators; '
                'use replace_all=true only when every exact occurrence should change.')
    if any(literal in new and control in old
           for literal,control in (('\\t','\t'),('\\r','\r'))):
        return ('This Markdown patch would invoke native escape conversion. '
                'Use literal replacement text or the Incise structural edit tools.')
    return None


def remedy(family):
    reader={'frontmatter':'frontmatter_edit','table':'md_tables then table_edit','list':'md_lists then list_edit','section':'md_outline then section_edit'}[family]
    return 'This change edits Markdown structure. Use '+reader+' for the requested change. Generic patch/edit remains available for a narrow prose-only change inside one existing paragraph; code files are unaffected.'
