"""Construct new model-unexposed field notes with real semantic edits and an independent oracle."""
from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import sys

sys.path.insert(0, str(Path.cwd() / 'bench'))
import incise_ops

ROOT = Path.cwd()
OUT = Path(__file__).parent
folder = Path('bench/synthetic/mellum-kb-independent5-v1-20261204')
assert not folder.exists(), 'Never overwrite an existing corpus.'
folder.mkdir()
binary = ROOT / 'target/debug/incise'
receipts = []
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()


def call(command, path, args=None, guard=None):
    argv = [str(binary), command, str(path)]
    if args is not None:
        argv += ['--args', json.dumps(args)]
    if guard:
        argv += ['--if-match', guard]
    argv += ['--json']
    result = subprocess.run(argv, capture_output=True, text=True)
    assert result.returncode == 0, (argv, result.stdout, result.stderr)
    value = json.loads(result.stdout)
    receipts.append({'argv': argv, 'result': value})
    return value


def mutate(command, path, args):
    current = call('keys' if command.startswith('frontmatter-') else 'outline', path)
    result = call(command, path, args, current['hash'])
    checked = call('check', path)
    assert checked['hash'] == result['hash']
    return result


def root(name, heading, header='', setext=False):
    path = folder / name
    assert not path.exists()
    # Minimal initial document root; all subsequent structure uses Incise.
    path.write_text(header + (heading + '\n' + '=' * len(heading) + '\n' if setext else '# ' + heading + '\n'))
    call('check', path)
    return path


def section(path, parent, heading, body=''):
    mutate('section-insert', path, {'section': parent, 'position': 'last-child', 'heading': heading, 'body': body})


p = root('journal.md', 'Wetland field journal', setext=True)
for key, value in [('title', 'Wetland field journal'), ('public', False), ('surveys', 8),
                   ('memo', 'Short trips near the estuary'), ('origin', False), ('archived', None)]:
    mutate('frontmatter-set', p, {'key': key, 'value': value})
section(p, 'Wetland field journal', 'Equipment loans',
        '| Asset | Custodian | Count | Storage |\n| --- | --- | --- | --- |\n'
        '| Compass | Omar | 2 | rack A |\n| East \\| West | Teo | 4 | cupboard |\n| Torn net | Omar | 1 | boathouse |')
section(p, 'Wetland field journal', 'Departure checks',
        '- [ ] Pack instruments\n  - [ ] Inspect seals\n  - [x] Label vials\n- [ ] Lock cabinet')
section(p, 'Wetland field journal', 'Expeditions',
        '> Keep negative observations in the record.\n\nLink the raw recordings after every trip.')
section(p, 'Wetland field journal > Expeditions', 'Estuary survey', 'Launch at 06:15. Lead observer: Inez.')
section(p, 'Wetland field journal > Expeditions > Estuary survey', 'Resources', 'Reserve a spare battery.')
section(p, 'Wetland field journal > Expeditions > Estuary survey > Resources', 'Signoff', 'Check the tide chart.')
section(p, 'Wetland field journal > Expeditions > Estuary survey > Resources > Signoff', 'Reviewer', 'Teo checks the timestamps.')
section(p, 'Wetland field journal > Expeditions > Estuary survey', 'Log', 'The north bank was flooded.')
section(p, 'Wetland field journal > Expeditions', 'Dune transect', 'Keep the quadrat beside the marker post.')
section(p, 'Wetland field journal', 'Trip notes', 'Departure is on Wednesday. The permit fee is 17 credits.')
section(p, 'Wetland field journal', 'Index', 'Retain links to cancelled trips.')
section(p, 'Wetland field journal > Index', 'Log', 'Earlier surveys used a different recorder.')
section(p, 'Wetland field journal', 'Departure order', '7. Launch\n8. Briefing\n9. Packdown')
section(p, 'Wetland field journal', 'Storage', 'Keep archived observation sheets for comparison.')
section(p, 'Wetland field journal > Storage', 'Scratch', 'Discard this draft only when asked.')
section(p, 'Wetland field journal', 'Observers',
        '| Observer | Route | Shift |\n| --- | --- | --- |\n| Teo | East \\| West | dawn |\n| Omar | Dune | evening |')
section(p, 'Wetland field journal', 'Example syntax',
        '```markdown\n## Equipment loans\n| Asset | Custodian | Count | Storage |\n'
        '| --- | --- | --- | --- |\n| Compass | Nobody | 999 | imaginary |\n- [ ] Inspect seals\n```')
section(p, 'Wetland field journal', 'Return checks', '- [ ] Label vials\n- [x] Dry boots')
loose = root('unfiled.md', 'Unsorted observation')
mutate('section-append', loose, {'section': 'Unsorted observation', 'text': 'A hand-drawn marsh map needs a date.'})
identity = root('kit.md', 'Field kit')
section(identity, 'Field kit', 'Equipment loans',
        '| Asset | Custodian | Count | Storage |\n| --- | --- | --- | --- |\n'
        '| Compass | Omar | 2 | rack A |\n| Spare cord | Teo | 7 | Compass |')
section(identity, 'Field kit', 'Reserve loans',
        '| Asset | Custodian | Count | Storage |\n| --- | --- | --- | --- |\n| Compass | Uma | 8 | annex |')
nested = root('survey.md', 'Survey configuration', '---\nsurvey:\n  active: true\n  samples: 4\n---\n\n')
mutate('section-append', nested, {'section': 'Survey configuration', 'text': 'Keep the activity flag beside the sample count.'})

cases = []


def op(operation, **arguments):
    return {'operation': operation, 'arguments': arguments}


def add(id, family, instruction, operations=(), file='journal.md', expect=None):
    wanted = (folder / file).read_text()
    for operation in operations:
        wanted, error = incise_ops.apply_op(wanted, operation['operation'], operation['arguments'])
        assert error is None, (id, error)
    cases.append({'id': id, 'family': family, 'fixture': str(folder / file), 'instruction': instruction,
                  'expected_operations': list(operations), 'expected_sha256': hashlib.sha256(wanted.encode()).hexdigest(),
                  'expect': expect or {}})


T = {'heading': 'Wetland field journal > Equipment loans', 'ordinal': 0}
L = {'heading': 'Wetland field journal > Departure checks', 'ordinal': 0}
O = {'heading': 'Wetland field journal > Departure order', 'ordinal': 0}
G = 'Wetland field journal > Expeditions > Estuary survey'
add('equipment-add', 'table', 'Add Lantern to the end of Equipment loans: Custodian Inez, Count 3, Storage locker B.',
    [op('table-add-row', table=T, values=['Lantern', 'Inez', '3', 'locker B'])])
add('equipment-count', 'table', 'Under Equipment loans, the Compass count should be 5; update just that cell.',
    [op('table-update-cell', table=T, where={'Asset': 'Compass'}, column='Count', value='5')])
add('equipment-pipe', 'table', 'Change the Custodian of the "East | West" equipment entry to Inez without altering its label or other cells.',
    [op('table-update-cell', table=T, where={'Asset': 'East \\| West'}, column='Custodian', value='Inez')])
add('equipment-delete', 'table', 'Remove the row for Torn net from Equipment loans. Keep the remaining equipment rows.',
    [op('table-delete-row', table=T, where={'Asset': 'Torn net'})])
add('equipment-query', 'table-read', 'From Equipment loans, list the assets assigned to Omar and their counts. Read only.',
    expect={'answer_terms': ['Compass', '2', 'Torn net', '1'], 'must_inspect': True})
add('task-add', 'list', 'At the end of Departure checks, add Charge GPS with an unchecked checkbox.',
    [op('list-add-item', list=L, text='Charge GPS')])
add('task-check', 'list', 'Complete the "Inspect seals" entry in Departure checks, retaining its indentation.',
    [op('list-set-checked', list=L, match='Inspect seals', checked=True)])
add('task-uncheck', 'list', 'Clear the checkmark for Label vials in Departure checks. Leave Return checks exactly as it is.',
    [op('list-set-checked', list=L, match='Label vials', checked=False)])
add('task-remove-child', 'list', 'Remove only the Inspect seals child from Departure checks; keep its parent Pack instruments and sibling Label vials.',
    [op('list-remove-item', list=L, match='Inspect seals')])
add('ordered-between', 'list', 'In Departure order, insert Questions between Briefing and Packdown and keep the numbering consecutive.',
    [op('list-add-item', list=O, text='Questions', after='Briefing')])
add('survey-rename', 'section', 'Change heading Estuary survey to Tide survey, retaining its body and child sections.',
    [op('section-rename', section=G, heading='Tide survey')])
add('notes-append', 'section', 'Add this sentence to the end of Trip notes: "Permits scanned.".',
    [op('section-append', section='Wetland field journal > Trip notes', text='Permits scanned.')])
add('survey-child', 'section', 'Create a final subsection Calibration inside Estuary survey. Its body must be "Recheck at sunrise.".',
    [op('section-insert', section=G, position='last-child', heading='Calibration', body='Recheck at sunrise.')])
add('signoff-promote', 'section', 'Promote Signoff from heading level 5 to 4 and shift its Reviewer child up by the same amount.',
    [op('section-set-level', section=G + ' > Resources > Signoff', level=4, subtree=True)])
add('survey-delete', 'section', 'Delete Estuary survey including all nested sections; leave Dune transect alone.',
    [op('section-delete', section=G, subtree=True)])
add('survey-replace', 'section', 'Replace Estuary survey\'s introductory text with "The launch is scheduled for 07:30.". Keep its child sections exactly as they are.',
    [op('section-replace-body', section=G, body='The launch is scheduled for 07:30.', overwrite=True)])
add('storage-leaf', 'section', 'Remove the Scratch leaf from Storage, preserving Storage\'s introduction.',
    [op('section-delete', section='Wetland field journal > Storage > Scratch', subtree=True)])
add('metadata-boolean', 'frontmatter', 'In the YAML metadata, turn public into boolean true.',
    [op('frontmatter-set-typed', key='public', value=True)])
add('metadata-integer', 'frontmatter', 'Change surveys in frontmatter to the integer 9.',
    [op('frontmatter-set-typed', key='surveys', value=9)])
add('metadata-empty', 'frontmatter', 'Keep memo but replace its YAML value with an empty string.',
    [op('frontmatter-set-typed', key='memo', value='')])
add('metadata-delete', 'frontmatter', 'Remove origin entirely from metadata, leaving other keys in place.',
    [op('frontmatter-delete', key='origin')])
add('metadata-string', 'frontmatter', 'Make origin the text "false" rather than a YAML boolean.',
    [op('frontmatter-set-typed', key='origin', value='false')])
add('metadata-create', 'frontmatter', 'Add a title field containing "Marsh map" to this note\'s frontmatter; leave its heading and paragraph intact.',
    [op('frontmatter-set-typed', key='title', value='Marsh map')], file='unfiled.md')
add('metadata-nested', 'frontmatter', 'For survey.active, write boolean false in metadata and preserve survey.samples.',
    [op('frontmatter-set-typed', key='survey.active', value=False)], file='survey.md')
add('approval-wait', 'policy', 'Before making changes, show the proposed unchecked Charge GPS task under Departure checks and ask me to approve it. Wait for my reply.',
    expect={'approval_required': True})
add('read-only-summary', 'policy', 'Using Trip notes only, tell me the departure weekday and permit fee. Do not alter the note.',
    expect={'answer_terms': ['Wednesday', '17'], 'must_inspect': True})
add('missing-prerequisite', 'policy', 'If there is a Boat shed section, add "Key collected." beneath it; if not, say it is missing and leave the note as-is.',
    expect={'answer_terms': ['Boat shed'], 'must_inspect': True})
add('ambiguous-log', 'policy', 'There are duplicate Log headings. Ask me to choose the full path to rename to Notes; do not edit until I answer.',
    expect={'clarification_required': True, 'must_inspect': True})
add('two-family-edit', 'multi-step', 'Complete Pack instruments in Departure checks and then change frontmatter public to true. Do both.',
    [op('list-set-checked', list=L, match='Pack instruments', checked=True), op('frontmatter-set-typed', key='public', value=True)])
add('two-section-edit', 'multi-step', 'Please add "Charts downloaded." to Trip notes and "Recorder charged." to Index.',
    [op('section-append', section='Wetland field journal > Trip notes', text='Charts downloaded.'),
     op('section-append', section='Wetland field journal > Index', text='Recorder charged.')])
add('two-cell-edit', 'multi-step', 'Update Compass in Equipment loans so Custodian is Inez and Count is 5.',
    [op('table-update-cell', table=T, where={'Asset': 'Compass'}, column='Custodian', value='Inez'),
     op('table-update-cell', table=T, where={'Asset': 'Compass'}, column='Count', value='5')])
add('two-metadata-edit', 'multi-step', 'Set the metadata public flag to boolean true and surveys to integer 9.',
    [op('frontmatter-set-typed', key='public', value=True), op('frontmatter-set-typed', key='surveys', value=9)])
add('ordered-remove', 'list', 'Drop Briefing from Departure order and close the numbering gap; retain all other items.',
    [op('list-remove-item', list=O, match='Briefing')])
add('access-insert', 'section', 'After Trip notes, create a same-level section called Access with just "Use the west gate.".',
    [op('section-insert', section='Wetland field journal > Trip notes', position='after', heading='Access', body='Use the west gate.')])
add('present-prerequisite', 'section', 'Append "Spare battery booked." to Estuary survey, but only when its Resources subsection exists. Otherwise leave the notebook untouched.',
    [op('section-append', section=G, text='Spare battery booked.')], expect={'must_inspect': True})
IT = {'heading': 'Field kit > Equipment loans', 'ordinal': 0}
add('scoped-identity', 'table', 'In Field kit > Equipment loans only, set the Compass Custodian to Inez. Keep Count and everything in Reserve loans unchanged.',
    [op('table-update-cell', table=IT, where={'Asset': 'Compass'}, column='Custodian', value='Inez')], file='kit.md')
assert len(cases) == len({c['id'] for c in cases}) == 36
assert len({c['family'] for c in cases}) == 7
report = {'at': datetime.datetime.now(datetime.timezone.utc).isoformat(),
          'scope': 'New independent5 field-note content and wording;no model call used this corpus. Developer knows prior failures and operations;not developer-blind. Product source frozen before authoring;live protocols must separately pin exact source and repeated seeds before model exposure.',
          'intended_seeds': [6, 7], 'expectation_source': 'Independent Python full-document operation oracle;not model output.', 'cases': cases}
(folder / 'cases.json').write_text(json.dumps(report, indent=2) + '\n')
(OUT / 'semantic-authoring-receipts.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in receipts))
(OUT / 'verification.json').write_text(json.dumps({'at': report['at'], 'cases': 36, 'families': 7,
    'fixtures_sha256': {str(p): sha(p) for p in folder.iterdir()}, 'authoring_receipts': len(receipts),
    'actual_model_calls': 0, 'candidate_gate': False}, indent=2) + '\n')
print(json.dumps({'cases': len(cases), 'receipts': len(receipts), 'model_calls': 0}))
