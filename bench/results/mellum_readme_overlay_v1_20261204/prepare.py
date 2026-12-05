"""Prepare reviewable README additions on copies using actual semantic edits."""
from pathlib import Path
import datetime
import difflib
import hashlib
import json
import shutil
import subprocess

root = Path.cwd()
out = Path(__file__).resolve().parent
overlay = root / 'target/release-prep/mellum/source-overlay'
overlay.mkdir(exist_ok=True)
binary = root / 'target/debug/incise'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
readmes = ['README.md', 'plugins/pi/README.md', 'plugins/hermes/README.md']
baseline = {name: sha(root / name) for name in readmes}
receipts = []
def invoke(operation, file, *args):
    result = subprocess.run([str(binary), operation, str(file), *args, '--json'],
        capture_output=True, text=True, check=True)
    value = json.loads(result.stdout)
    assert value.get('ok', True), value
    receipts.append({'operation': operation, 'path': str(file.relative_to(overlay)), 'result': value})
    return value

sections = [
    ('README.md', 'SenseNova Loop 9B in Pi and Hermes', 'Mellum 2.1 Instruct Q8 (development)',
     '''Mellum support is under qualification for the exact local `mellum21-instruct-q8` alias in Pi and Hermes with explicit `INCISE_PROFILE=safe-routed`. No Mellum release candidate has shipped; published `0.10.0-preview.1` packages predate this work.

The complete Pi Studio regression passes 72/72 reviewed workflows with zero incorrect changed documents or false completion claims. Two approval requests required the predeclared wording review. Hermes passes both focused scoped-table recovery seeds; its complete regression and independent-content model qualification remain pending. Earlier failures are retained rather than counted as passes.

Use matching candidate CLI and integration source and the [Mellum setup guide](MELLUM.md). The [Pi setup](plugins/pi/README.md#mellum-21-instruct-q8) and [Hermes setup](plugins/hermes/README.md#mellum-21-instruct-q8) describe host-specific controls. Mellum is not enabled through `auto`. See the [development report](bench/MELLUM_20261204.md) and [qualification issue](https://github.com/pdalinis/incise/issues/78) for current evidence and remaining release gates.'''),
    ('plugins/pi/README.md', 'SenseNova Loop 9B Q8', 'Mellum 2.1 Instruct Q8',
     '''Development candidate only: select exact model ID `mellum21-instruct-q8` and explicit `INCISE_PROFILE=safe-routed`. Mellum is not selected by `auto`; other aliases and harnesses do not inherit its measurements. Published `0.10.0-preview.1` packages predate this support, so use matching candidate source until a qualified release is available.

Merge [the provider example](examples/mellum-models.json) into your existing configuration. The recorded local llama.cpp recipe uses a 65,536-token context, thinking off, 2,048-token output cap, temperature 0.6, top-p 0.95, top-k 20, min-p 0, presence penalty 0 and repeat penalty 1. Keep Incise enabled alongside the measured read/edit/write tools. Pi's `--tools` allowlist also applies to extensions, so a builtin-only allowlist can disable Incise. See the [source launch and complete setup](../../MELLUM.md#pi-provider-and-launch).

The complete Studio regression passes 72/72 reviewed workflows, including two predeclared approval-wording adjudications, with zero incorrect changed documents or false completion claims. Thirty completions use authentic SDK receipts and 42 are model-written. Later Hermes-only repairs leave all 138 Pi source inputs unchanged. Original-workload and independent-content qualification remain required; this development result is not a release-candidate claim. See the [development report](../../bench/MELLUM_20261204.md).

A final-hash `incise-check` receipt verifies structural findings against the edited bytes. Status `info` does not mean clean, and a structural check alone does not prove that the requested content changed correctly. Inspect actual operation results and diffs.'''),
    ('plugins/hermes/README.md', 'SenseNova Loop 9B Q8 qualification', 'Mellum 2.1 Instruct Q8',
     '''Development candidate only: use the exact `mellum21-instruct-q8` model ID and explicit `INCISE_PROFILE=safe-routed` with matching candidate CLI and plugin source. Mellum is not selected through `auto`. Published `0.10.0-preview.1` packages predate this work; other aliases, quantizations and harnesses remain unqualified.

Merge [the Mellum provider example](examples/mellum-models.json) into your existing configuration. The measured launch requires `INCISE_HERMES_MAX_TOKENS=2048` and `INCISE_HERMES_PARALLEL_TOOL_CALLS=false` in addition to the profile. It uses the ordinary `incise,file,terminal,skills,todo` toolsets. A provider output setting alone does not establish the actual wire cap. The [setup guide](../../MELLUM.md#hermes-provider-and-launch) records the local llama.cpp runtime and complete sampling recipe.

Both focused scoped-table recovery seeds pass with one prepared semantic edit, exact protected content and factual final replies. The complete current-source regression and independent-content qualification remain pending. Earlier model failures include a fuzzy native patch that corrupted a table and a separate unchanged-file false completion. Both failures remain recorded. Current guards refuse unmatched or ambiguous raw Markdown locators before fuzzy fallback; opaque non-replace patch mode is blocked, including for code. Exact code replacement remains available, and Markdown structure uses Incise.

The model evaluation uses operating-system confinement around disposable projects; this is not a universal terminal-write interceptor shipped by the plugin. Actual final-hash checker status is reported literally: `info` may retain alignment findings and does not mean clean. Structural checking does not establish requested content or factual narration. See the [development evidence](../../bench/MELLUM_20261204.md) for retained failures, source-specific results and release gates.'''),
]
for relative, anchor, heading, body in sections:
    file = overlay / relative
    file.parent.mkdir(parents=True, exist_ok=True)
    if file.exists():
        assert sha(file) == baseline[relative], 'Resume only an unchanged initial copy'
    else:
        shutil.copyfile(root / relative, file)
    discovery = invoke('outline', file)
    arguments = {'section': {'heading': anchor}, 'position': 'before',
                 'heading': heading, 'text': body}
    argsfile = out / (relative.replace('/', '-') + '-section.json')
    argsfile.write_text(json.dumps(arguments, indent=2) + '\n')
    invoke('section-insert', file, '--args-file', str(argsfile), '--if-match', discovery['hash'])
    checked = invoke('check', file)
    assert checked['status'] != 'error'
    differences = list(difflib.ndiff((root / relative).read_text().splitlines(), file.read_text().splitlines()))
    assert not any(line.startswith('- ') and line[2:].strip() for line in differences), relative
    assert sha(root / relative) == baseline[relative]
assert all(sha(root / name) == digest for name, digest in baseline.items())
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
    'scope': 'Private review overlay only;root READMEs and measured product source unchanged. Development status explicit,not qualification or publication.',
    'overlay_root': str(overlay), 'baseline_sha256': baseline,
    'overlay_sha256': {name: sha(overlay / name) for name in readmes},
    'guide_destination_if_promoted': 'MELLUM.md',
    'guide_source': 'target/release-prep/mellum/SETUP.md',
    'remaining': 'Copy/adjust guide relative links,validate staged link anchors,refresh qualification claims only after complete model gates,and repackage documentation before promotion.',
    'actual_semantic_receipts': receipts, 'original_nonblank_lines_preserved': True,
    'root_documents_unchanged': True, 'candidate_gate': False,
    'operator_correction': 'Initial private README insertion used new_heading instead of the CLI heading field and was refused without mutation. Retained refusal and original arguments;retried the corrected semantic operation on unchanged copies. No raw Markdown patch or model call.',
    'producer_sha256': sha(__file__)}
with (out / 'verification.json').open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'private_readmes': 3, 'actual_incise_receipts': len(receipts),
                  'root_documents_unchanged': True, 'candidate_gate': False}))
