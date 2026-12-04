// Only an explicit, fully bounded typed-assignment clause binds values.
type Kind = "string" | "integer" | "number" | "boolean" | "null";
export type Assignments = Record<string, { kind: Kind; value: unknown }>;
const KEY = '(?:`[A-Za-z_][A-Za-z0-9_.\\[\\]-]*`|[A-Za-z_][A-Za-z0-9_.\\[\\]-]*)';
const SCALAR = '(?:"(?:[^"\\\\\\r\\n]|\\\\.)*"|true|false|null|-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)';
const ITEM = KEY + '\\s+\\((?:string|integer|number|boolean|null)\\s+' + SCALAR + '\\)';
const CLAUSE = new RegExp('^(?:in\\s+(?:`[^`\\n]+`|[^,\\n]+),\\s*)?(?:add|set|update)\\s+(?:the\\s+)?frontmatter\\s+keys?\\s+('
  + ITEM + '(?:\\s*(?:,\\s*(?:and\\s+)?|and\\s+)' + ITEM + ')*)(?=\\s*(?:[.!?](?:\\s|$)|$))', 'i');
const PART = new RegExp('(' + KEY + ')\\s+\\((string|integer|number|boolean|null)\\s+(' + SCALAR + ')\\)', 'gi');

export function conforms(kind: Kind, value: unknown): boolean {
  if (kind === 'string') return typeof value === 'string';
  if (kind === 'boolean') return typeof value === 'boolean';
  if (kind === 'null') return value === null;
  return typeof value === 'number' && Number.isFinite(value) && Math.abs(value) <= Number.MAX_SAFE_INTEGER && (kind === 'number' || Number.isSafeInteger(value));
}

export function typedAssignments(prompt: string): Assignments | undefined {
  prompt = prompt.trim();const match = CLAUSE.exec(prompt);
  if (!match) return;
  const suffix = prompt.slice(match[0].length).replace(/^[.!?\s]+/, '');
  if (suffix && (!suffix.split(/[.!?]\s*/).filter(s => s.trim()).every(s => /^(?:preserve|keep)\s+\S/i.test(s.trim())) || /\b(?:add|set|update|delete|remove|change)\b/i.test(suffix))) return;
  const result: Assignments = Object.create(null);
  for (const part of match[1].matchAll(PART)) {
    const key = part[1].replace(/^`|`$/g, ''), kind = part[2].toLowerCase() as Kind;
    let value: unknown;
    try { value = JSON.parse(part[3]); } catch { return; }
    if (Object.hasOwn(result, key) || !conforms(kind, value)) return;
    result[key] = { kind, value };
  }
  return Object.keys(result).length ? result : undefined;
}

export function mismatch(assignments: Assignments | undefined, args: Record<string, unknown>): string | undefined {
  if (!assignments || args.action !== 'set' || typeof args.key !== 'string') return;
  const expected = assignments[args.key];
  if (!expected || (Object.hasOwn(args, 'value') && conforms(expected.kind, args.value) && args.value === expected.value)) return;
  return 'The current request explicitly assigns ' + args.key + ' the JSON value ' + JSON.stringify(expected.value)
    + '. Send that value directly in frontmatter_edit without adding quote characters or changing its type. No edit was performed.';
}

const ADDITION = /^(?:in\s+(?:`[^`\n]+`|[^,\n]+),\s*)?(?:add|append|insert)\s+(?:an?\s+)?(?:(?:checked|unchecked)\s+)?(?:item|task)\s+("(?:[^"\\\r\n]|\\.)*")(?=\s|[.!?]|$)/i;

export function listText(prompt: string): string | undefined {
  prompt = prompt.trim(); const match = ADDITION.exec(prompt);
  if (!match) return;
  let value: string;
  try { value = JSON.parse(match[1]); } catch { return; }
  if (!value || value !== value.trim() || /[\r\n]/.test(value) || /^(?:[-+*]|[0-9]+[.)])\s/.test(value)) return;
  const rawTail = prompt.slice(match[0].length);
  if (/\b(?:and|or)\s*"/i.test(rawTail)) return;
  const tail = rawTail.replace(/"(?:[^"\\\r\n]|\\.)*"|`[^`\n]*`/g, ' ');
  if (tail.includes('"')) return;
  if (/\b(?:add|append|insert|another|second|both|also|if|unless|provided|item|task)\b/i.test(tail)) return;
  return value;
}

export function listMismatch(expected: string | undefined, args: Record<string, unknown>): string | undefined {
  if (expected === undefined || args.action !== 'add-item' || args.text === expected) return;
  return 'The current request specifies exact item content. Use this JSON argument in list_edit: ' + JSON.stringify({text:expected})
    + '. Preserve its capitalization and do not add list or checkbox markers. No edit was performed.';
}
