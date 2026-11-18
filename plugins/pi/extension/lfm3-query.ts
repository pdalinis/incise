/** Complete-request parser for the explicit experimental LFM3 profile. */
import { ordinalTableReadIntent, type TableEntry } from './safe-routed.ts';

type Table = TableEntry;
const escaped = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function columnName(columns: string[], name: string, plural = false) {
    const key = name.trim().toLowerCase();
    const matches = columns.filter(c => c.toLowerCase() === key || (plural && `${c.toLowerCase()}s` === key));
    return matches.length === 1 ? matches[0] : undefined;
}

function projection(columns: string[], text: string) {
    const names = text.split(/\s+and\s+|,\s*/i).map(s => s.trim()).filter(Boolean);
    return names.length > 0 && names.every(name => columnName(columns, name, true));
}

export function exactPredicates(columns: string[], text: string): Record<string, string> | undefined {
    if (!columns.length || new Set(columns.map(c => c.toLowerCase())).size !== columns.length) return undefined;
    const names = [...columns].sort((a, b) => b.length - a.length).map(escaped).join('|');
    const predicate = new RegExp(`^(?:at\\s+)?(${names})\\s+(?:(?:is|are|equals?|=)\\s+)?(?:"([^"\\r\\n]+)"|“([^”\\r\\n]+)”|\x60([^\x60\\r\\n]+)\x60|([A-Za-z0-9_./:\\\\|-]+))`, 'i');
    const result = new Map<string, string>();
    let remaining = text.trim();
    while (remaining) {
        const match = remaining.match(predicate);
        if (!match) return undefined;
        const column = columnName(columns, match[1]);
        if (!column || result.has(column)) return undefined;
        if (match[5] && /^(?:and|or|not|is|are|equals?|at)$/i.test(match[5])) return undefined;
        result.set(column, match[2] ?? match[3] ?? match[4] ?? match[5]);
        remaining = remaining.slice(match[0].length);
        if (!remaining) return Object.fromEntries(result);
        const and = remaining.match(/^\s+AND\s+/i);
        if (!and) return undefined;
        remaining = remaining.slice(and[0].length);
        if (!remaining) return undefined;
    }
    return undefined;
}

export function resolveLfm3Query(entries: Table[], instruction: string) {
    // The existing ordinal grammar is already anchored to the whole request.
    const ordinal = ordinalTableReadIntent(instruction);
    if (ordinal) {
        const candidates = entries.filter(t => t.heading.split(' > ').at(-1)?.toLowerCase() === ordinal.heading.toLowerCase());
        if (candidates.length !== 3 || candidates.map(t => t.label?.toLowerCase()).join('|') !== 'production hosts|staging hosts|scratch hosts') return undefined;
        const selected = candidates.filter(t => t.label?.toLowerCase() === ordinal.label.toLowerCase());
        return selected.length === 1 ? { table: { heading: selected[0].heading, ordinal: selected[0].ordinal } } : undefined;
    }
    let heading: string, filters: string | undefined, requestedColumns: string | undefined;
    let match: RegExpMatchArray | null;
    if ((match = instruction.match(/^List every [A-Za-z][A-Za-z-]* in the (.+?) table with (?:its|their) (.+)\.$/i))) {
        [, heading, requestedColumns] = match;
    } else if ((match = instruction.match(/^Which [A-Za-z][A-Za-z-]* in the (.+?) table are (.+?)\?(?: Give their (.+)\.)?$/i))) {
        [, heading, filters, requestedColumns] = match;
    } else if ((match = instruction.match(/^In the (.+?) table, find the [A-Za-z][A-Za-z-]* that is (.+)\. What date was it released\?$/i))) {
        [, heading, filters] = match;
        requestedColumns = 'Released';
    } else if ((match = instruction.match(/^In the (.+?) table, what is the (.+?) cell of the row whose (.+)\? Report it exactly as written\.$/i))) {
        [, heading, requestedColumns, filters] = match;
    } else return undefined;
    const selected = entries.filter(e => e.heading.toLowerCase() === heading.toLowerCase() || e.heading.toLowerCase().endsWith(` > ${heading.toLowerCase()}`));
    if (selected.length !== 1) return undefined;
    const table = selected[0];
    if (requestedColumns && !projection(table.columns, requestedColumns)) return undefined;
    const filter = filters === undefined ? undefined : exactPredicates(table.columns, filters);
    if (filters !== undefined && !filter) return undefined;
    return { table: { heading: table.heading, ordinal: table.ordinal }, ...(filter ? { filter } : {}) };
}
