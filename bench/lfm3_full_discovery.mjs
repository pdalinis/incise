/** Deterministic route/compiler audit; never calls a model. */
import { lfm3RoutingPrompt } from '../plugins/pi/extension/lfm3-routing.ts';
import { installSafeRoutedProfile } from '../plugins/pi/extension/safe-routed.ts';
import { readFileSync, writeFileSync, mkdirSync, copyFileSync, mkdtempSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
const exec = promisify(execFile);
const config = JSON.parse(readFileSync(process.argv[2]));
const rows = [];
for (const task of config.tasks) {
  const cwd = mkdtempSync(join(config.work, 'fixture-'));
  const fixture = join(cwd, task.fixture);
  mkdirSync(dirname(fixture), { recursive: true });
  copyFileSync(join(config.root, task.fixture), fixture);
  const tools = new Map();
  let active = ['read', 'edit', 'write', ...config.standard];
  let handler;
  let route = 'standard';
  const pi = {
    registerTool(tool) { tools.set(tool.name, tool); },
    getActiveTools() { return active; },
    setActiveTools(names) { active = names; },
    on(name, fn) { if (name === 'before_agent_start') handler = fn; },
    async exec(command, args) {
      try { return { ...(await exec(command, args, { cwd })), code: 0, killed: false }; }
      catch (error) { return { stdout: error.stdout ?? '', stderr: error.stderr ?? '', code: error.code, killed: false }; }
    },
  };
  installSafeRoutedProfile(pi, { path: config.binary, source: 'environment' }, {
    standardTools: config.standard, ...(config.mode === 'lfm3-routed' ? { routingPrompt: lfm3RoutingPrompt } : {}), isEnabled() { return true; }, onRoute(value) { route = value; },
  });
  const before = readFileSync(fixture, 'utf8');
  let result, error, required, target = null;
  try {
    await handler({ prompt: task.prompt, systemPrompt: 'Deterministic route audit.' }, { cwd, model: { id: 'lfm3-1.7b-q8' } });
    const selected = active.filter(name => tools.has(name));
    if (selected.length === 1) {
      target = selected[0];
      const tool = tools.get(selected[0]);
      required = tool.parameters.required ?? [];
      if (!required.length) result = await tool.execute('audit', {}, new AbortController().signal);
    }
  } catch (caught) { error = String(caught); }
  rows.push({ task_id: task.id, route, target, active_tools: active, required, result, error,
    before, final_document: readFileSync(fixture, 'utf8') });
}
writeFileSync(join(config.work, 'audit.json'), JSON.stringify(rows, null, 2), { flag: 'wx' });
console.log(JSON.stringify({ tasks: rows.length, routed: rows.filter(r=>r.route!=='standard').length,
  executed: rows.filter(r=>r.result).length, errors: rows.filter(r=>r.error).map(r=>({task:r.task_id,error:r.error})) }));
