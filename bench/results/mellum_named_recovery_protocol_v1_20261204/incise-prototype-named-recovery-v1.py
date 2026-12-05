from pathlib import Path
root=Path('/private/tmp/incise-mellum-named-recovery-candidate-v1/plugins/pi')
p=root/'extension/mellum-grounding.ts';s=p.read_text();start=s.index('\t\tlet messages = request.messages;');end=s.index('\n\t}\n}',start);s=s[:start]+'\t\treturn { ...request,tools };'+s[end:]
needle='\t\t\t\tif (schema.properties.column) schema.properties.column = { ...schema.properties.column, enum: table.columns };'
assert needle in s
s=s.replace(needle,needle+'\n\t\t\t\tif (operation.action === "add-row") schema.properties.values = { ...schema.properties.values,\n\t\t\t\t\tminItems:table.columns.length,maxItems:table.columns.length,\n\t\t\t\t\tdescription:"Bare cell values in the actual table column order: "+JSON.stringify(table.columns)+". Supply values only, without column labels." };')
p.write_text(s)
p=root/'extension/mellum-recovery.ts';s=p.read_text();s='import { MELLUM_ACTION_NAMES } from "./mellum-tools.ts";\n'+s
old='\tif (!Array.isArray(request.tools) || !request.tools.some(tool => tool?.type === "function" && tool.function?.name === name)) return;\n\treturn { ...request, tool_choice: { type: "function", function: { name } } };'
new='''\tif (!Array.isArray(request.tools)) return;
\tif (request.tools.some(tool => tool?.type === "function" && tool.function?.name === name))
\t\treturn { ...request, tool_choice: { type: "function", function: { name } } };
\tconst names = MELLUM_ACTION_NAMES.filter(name => name.startsWith(family+"_"));
\tconst tools = request.tools.filter(tool => tool?.type === "function" && names.includes(tool.function?.name));
\tif (!tools.length) return;
\treturn { ...request, tools, tool_choice: "required" };'''
assert old in s;p.write_text(s.replace(old,new))
p=root/'extension/request-policy.ts';s=p.read_text();needle='\tif (/\\b(?:do\\s+not|don\'t|must\\s+not|never)\\s+(?:edit|modify|change|alter)'
assert needle in s;s=s.replace(needle,'''\tconst leaveUntouched = mellumPolicies &&
\t\t/(?:^|[.!?;])\\s*leave\\s+(?:the\\s+|this\\s+)?(?:file|note|document)\\s+(?:alone|untouched|unchanged)\\s*(?:[.!?;]|$)/i.test(instructions) &&
\t\t!/\\b(?:if|unless|until|provided|assuming|except|only\\s+when)\\b/i.test(instructions);
\tif (leaveUntouched || /\\b(?:do\\s+not|don't|must\\s+not|never)\\s+(?:edit|modify|change|alter)''')
p.write_text(s)
p=root/'test/mellum-grounding.test.ts';s=p.read_text().replace('pre-choice source context is real, hash-consistent and does not mutate request/source','pre-choice schemas use real source without presenting a JSON replacement document')
s=s.replace('\t\tassert.match(after.messages[1].content,/Incise host source snapshot/);\n\t\tassert.match(after.messages[1].content,/Notebook > Projects > Atlas > Record/);\n\t\tassert.match(after.messages[1].content,/Wipe desk/);assert.match(after.messages[1].content,/Dusk/);', '\t\tassert.deepEqual(after.messages,request.messages);\n\t\tassert.match(JSON.stringify(after.tools),/Notebook > Projects > Atlas > Record/);\n\t\tassert.match(JSON.stringify(after.tools),/Wipe desk/);assert.match(JSON.stringify(after.tools),/Dusk/);\n\t\tassert.match(JSON.stringify(after.tools),/actual table column order/);')
p.write_text(s)
print('Private prototype only; measured root source unchanged.')
