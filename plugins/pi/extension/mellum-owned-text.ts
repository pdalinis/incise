import type { LiteralRequest } from './literal-requests.ts';
import type { LiteralBody } from './mellum-literal-plan.ts';

const unowned=/\b(?:if|unless|until|provided|assuming|then|and|or|also|before|after|when|wait|ask|except|only)\b/i;
function requestText(prompt:string):string|undefined {
 const text=prompt.trim();if(text.length>16_384 || /[\r\n]/.test(text))return;
 return text.replace(/^in\s+(?:`[^`\r\n]+\.md`|@?[A-Za-z0-9_./-]+\.md)\s*[:,]\s*/i,'');
}
function literal(raw:string):string|undefined {
 const text=raw.trim();let value:unknown;
 if(text.startsWith('"')){try{value=JSON.parse(text);}catch{return;}}
 else {if(/["“”`\r\n.!?;:,]/.test(text)||unowned.test(text))return;value=text;}
 if(typeof value!=='string'||!value||value!==value.trim()||value.length>4000||/[\r\n]/.test(value))return;
 return value;
}
function label(raw:string):string|undefined {
 const text=literal(raw);return text && text.length<=240 && text.split('>').every(p=>p.trim()) ? text:undefined;
}
function barePipe(text:string):boolean {
 for(let i=0;i<text.length;i++)if(text[i]==='\\')i++;else if(text[i]==='|')return true;
 return false;
}
/** Split only field commas outside JSON strings; reject unbalanced input. */
function fields(text:string):string[]|undefined {
 const parts:string[]=[];let quoted=false,escaped=false,start=0;
 for(let i=0;i<text.length;i++){
  const c=text[i];if(quoted){if(escaped)escaped=false;else if(c==='\\')escaped=true;else if(c==='"')quoted=false;}
  else if(c==='"')quoted=true;else if(c===','){parts.push(text.slice(start,i).trim());start=i+1;}
 }
 if(quoted)return;parts.push(text.slice(start).trim());
 if(parts.length<1||parts.length>31||parts.some(p=>!p))return;
 if(parts.length>1)parts[parts.length-1]=parts.at(-1)!.replace(/^and\s+/i,'');
 return parts;
}
export interface LabelledRow { heading:string; first:string; fields:string[] }
/** All cells are literal; actual headers are required before a row can be bound. */
export function labelledRowAdd(prompt:string):LabelledRow|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^(?:put|add|append|insert)\s+(?:a|the|one)\s+new\s+row\s+(?:last\s+in|at\s+the\s+end\s+of)\s+(.+?):\s*(.+?)\s+(?:has|with)\s+(.+?)\s*[.!]?$/i.exec(text);
 if(!m)return;const heading=label(m[1]),first=literal(m[2]),parts=fields(m[3]);
 if(!heading||!first||first.length>240||barePipe(first)||!parts)return;
 return {heading,first,fields:parts};
}
export function labelledRowValues(request:LabelledRow,columns:readonly string[]):string[]|undefined {
 if(columns.length!==request.fields.length+1||columns.length>32||
  columns.some(c=>!c)||new Set(columns.map(c=>c.toLowerCase())).size!==columns.length)return;
 const values=new Map<number,string>();values.set(0,request.first);
 for(const field of request.fields){
  if(/^(?:then|also|if|unless|provided|assuming|wait|ask|append|add|insert|delete|remove|change|update|set|mark|rename|replace|rewrite|create|read|inspect|check|verify|report|show)\b/i.test(field))return;
  const candidates=columns.flatMap((column,index)=>{
   if(index===0||field.slice(0,column.length).toLowerCase()!==column.toLowerCase()||!/^\s/.test(field.slice(column.length)))return [];
   const value=literal(field.slice(column.length));return value===undefined||value.length>240||barePipe(value)?[]:[{index,value}];
  });
  if(candidates.length!==1||values.has(candidates[0].index))return;
  values.set(candidates[0].index,candidates[0].value);
 }
 return values.size===columns.length?columns.map((_,i)=>values.get(i)!):undefined;
}
/** Section-end additions use Incise's paragraph-append semantics. */
export function ownedSectionAppend(prompt:string):Extract<LiteralRequest,{kind:'append'}>|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^(?:add|append)\s+(?:(?:another|a|one|the\s+following)\s+)?(?:sentence|paragraph)\s+(?:at|to)\s+(?:the\s+)?end\s+of\s+(.+?):\s*("(?:[^"\\\r\n]|\\.)*")\s*[.!]?$/i.exec(text);
 if(!m)return;const section=label(m[1]),value=literal(m[2]);
 return section&&value?{kind:'append',section,text:value}:undefined;
}
/** Own the complete body assignment and its explicit preservation clause. */
export function ownedSectionBody(prompt:string):LiteralBody|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^(?:replace|rewrite)\s+(?:only\s+)?(?:the\s+)?(?:opening\s+|own\s+)?body\s+of\s+(.+?)\s+(?:to|with)\s+("(?:[^"\\\r\n]|\\.)*")\s*[.!]?\s+(?:leave|keep|preserve)\s+(?:the\s+|its\s+)?child\s+(?:headings|sections)\s+and\s+(?:their\s+|the\s+)?content\s+(?:as-is|unchanged)\s*[.!]?$/i.exec(text);
 if(!m)return;const section=label(m[1]),body=literal(m[2]);
 if(!section||!body||/^ {0,3}#{1,6}(?:\s|$)/.test(body))return;
 return {section,body};
}

/** Own the complete name assignment and its optional preservation clause. */
export function ownedSectionRename(prompt:string):Extract<LiteralRequest,{kind:'rename'}>|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^(?:rename|retitle)\s+(?:the\s+(?:section|heading)\s+)?(.+?)\s+(?:to|as)\s+(.+?)(?:,\s*(?:preserving|keeping)\s+(?:its|the)\s+(?:existing\s+)?body\s+and\s+(?:(?:its|the)\s+)?(?:complete|entire|whole)\s+child\s+hierarchy)\s*[.!]?$/i.exec(text)
  ?? /^(?:rename|retitle)\s+(?:the\s+(?:section|heading)\s+)?(.+?)\s+(?:to|as)\s+(.+?)\s*[.!]?$/i.exec(text);
 if(!m)return;const section=label(m[1]),raw=m[2].trim(),heading=literal(raw);
 if(!section||!heading||heading.length>240||raw.includes('>')&&!raw.startsWith('"'))return;
 return {kind:'rename',section,heading};
}

export interface OwnedLevel { request:Extract<LiteralRequest,{kind:'set-level'}>;delta:-1|1 }
export function ownedSectionLevel(prompt:string):OwnedLevel|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^change\s+(.+?)\s+and\s+its\s+(.+?)\s+subtree\s+(upward|downward)\s+by\s+one\s+heading\s+level,\s*making\s+(.+?)\s+level\s+([1-6])\.\s+keep\s+all\s+text\s*[.!]?$/i.exec(text);
 if(!m)return;const section=label(m[1]),child=label(m[2]),repeated=label(m[4]);
 if(!section||!child||!repeated||section.toLowerCase()!==repeated.toLowerCase())return;
 return {request:{kind:'set-level',section,requiredDescendant:child,level:Number(m[5]),...(m[3].toLowerCase()==='upward'?{direction:'up' as const}:{})},delta:m[3].toLowerCase()==='upward'?-1:1};
}
/** The named direct-child branch must account for every descendant affected. */
export function ownsLevelSnapshot(owned:OwnedLevel,entries:readonly {path:string;level?:number}[]):boolean {
 const matches=(path:string,wanted:string)=>{const p=path.split('>').map(s=>s.trim().toLowerCase()),w=wanted.split('>').map(s=>s.trim().toLowerCase());return w.every(Boolean)&&p.length>=w.length&&w.every((s,i)=>s===p[p.length-w.length+i]);};
 const roots=entries.filter(e=>matches(e.path,owned.request.section));if(roots.length!==1)return false;
 const target=roots[0],descendants=entries.filter(e=>e.path.startsWith(target.path+' > '));
 const children=descendants.filter(e=>matches(e.path,owned.request.requiredDescendant!));if(children.length!==1)return false;
 const child=children[0];
 return typeof target.level==='number'&&target.level+owned.delta===owned.request.level&&
  child.path.split(' > ').length===target.path.split(' > ').length+1&&
  descendants.every(e=>(e.path===child.path||e.path.startsWith(child.path+' > '))&&typeof e.level==='number'&&e.level+owned.delta>=1&&e.level+owned.delta<=6);
}

/** A veto hint only: a single leading deletion of an explicit heading path. */
export function leadingSectionDeletion(prompt:string):string|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^(?:delete|remove)\s+("(?:[^"\\\r\n]|\\.)*"|[^.!?\r\n]+?)(?:[.!?](?=\s|$)|$)/i.exec(text);
 if(!m)return;const target=label(m[1]);if(!target||!target.includes('>'))return;
 const rest=text.slice(m[0].length).replace(/"(?:[^"\\]|\\.)*"/g,' ');
 return /\b(?:delete|remove|drop|erase|discard)\b/i.test(rest)?undefined:target;
}
export function ownedLeafDelete(prompt:string):{section:string;parent:string}|undefined {
 const text=requestText(prompt);if(!text)return;
 const m=/^(?:delete|remove)\s+(.+?)\.\s+retain\s+(?:the\s+)?(.+?)\s+heading\s+and\s+its\s+introductory\s+paragraph\s*[.!]?$/i.exec(text);
 if(!m)return;const section=label(m[1]),parent=label(m[2]);return section&&parent&&section!==parent?{section,parent}:undefined;
}

export function ownedListInsertion(prompt:string):Extract<LiteralRequest,{kind:'add-item'}>|undefined {
 const text=requestText(prompt);if(!text)return;
 const relative=/^(?:insert|add|place|put)\s+(.+?)\s+(?:immediately\s+)?after\s+(.+?)\s+in\s+(.+?)\s+and\s+renumber\s+(?:the\s+)?following\s+(?:entries|items)\s+consecutively\.\s+(?:preserve|keep)\s+(?:the\s+)?starting\s+number\s+and\s+marker\s+style\s*[.!]?$/i.exec(text);
 if(relative){
  // The complete insertion grammar owns this object slot. A single word is
  // literal item data even when it is also an instruction verb (e.g. Wait).
  const item=relative[1].trim();
  const value=literal(item)??(/^[\p{L}\p{N}][\p{L}\p{N}_-]*$/u.test(item)?item:undefined),after=label(relative[2]),list=label(relative[3]);
  if(!value||value.length>240||!after||!list||value===after)return;
  return {kind:'add-item',list,text:value,after};
 }
 const m=/^(?:place|insert|put)\s+(.+?)\s+between\s+(.+?)\s+and\s+(.+?)\s+in\s+(.+?),\s*with\s+consecutive\s+numbers\s+afterwards?\s*[.!]?$/i.exec(text);
 if(!m)return;const value=literal(m[1]),after=label(m[2]),before=label(m[3]),list=label(m[4]);
 if(!value||value.length>240||!after||!before||!list||after===before||value===after||value===before)return;
 return {kind:'add-item',list,text:value,after,before};
}
/** This predicate consumes the actual version-matched list summary. */
export function isRootOrderedList(summary:string,entry:{heading:string;ordinal:number}):boolean {
 const lines=summary.split(/\r?\n/),matches:number[]=[];
 for(let i=0;i<lines.length;i++){
  const m=/^  heading "(.*)"  ordinal ([0-9]+)$/.exec(lines[i]);
  if(m&&m[1]===entry.heading&&Number(m[2])===entry.ordinal)matches.push(i);
 }
 return matches.length===1&&/^    ordered list, marker "[0-9]+[.)]"/.test(lines[matches[0]+1]??'');
}
