interface Section { heading: string; ordinal: number }

/** Veto evidence only: explicit append destinations in the actual outline. */
export function requestedAppendScopes(prompt: string, sections: readonly Section[]): Set<string> | undefined {
	if (/\b(?:parent|ancestor|sibling|child|children)\s+of\b/i.test(prompt)) return;
	const quotes = [...prompt.matchAll(/"(?:[^"\\]|\\.)*"|“[^”]*”|`[^`]*`/g)]
		.map(match => [match.index!, match.index! + match[0].length]);
	const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
	const mentions = new Map<number, { width: number; paths: Set<string> }>();
	for (const section of sections) {
		for (const label of new Set([section.heading, section.heading.split(" > ").at(-1)!])) {
			const pattern = new RegExp('\\b(?:to|end\\s+of)\\s+(?:the\\s+)?(?:section\\s+)?["“`]?'+escape(label)+'["”`]?(?=$|[\\s.,;:!?])', 'gi');
			for (const match of prompt.matchAll(pattern)) {
				const index = match.index!;
				if (quotes.some(([start,end]) => index > start && index < end)) continue;
				const width = match[0].length, previous = mentions.get(index);
				if (!previous || width > previous.width) mentions.set(index,{width,paths:new Set([section.heading])});
				else if (width === previous.width) previous.paths.add(section.heading);
			}
		}
	}
	if (!mentions.size || [...mentions.values()].some(m => m.paths.size !== 1)) return;
	const scopes = new Set([...mentions.values()].flatMap(m => [...m.paths]));
	if ([...scopes].some(path => sections.filter(section => section.heading === path).length !== 1)) return;
	return scopes;
}
