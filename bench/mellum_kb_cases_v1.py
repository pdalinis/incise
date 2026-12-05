"""Construct independent knowledge-base cases through semantic Incise operations."""
import hashlib
import json
from pathlib import Path
import subprocess

from incise_ops import apply_op

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'target/debug/incise'
DEST = ROOT / 'bench/synthetic/mellum-kb-v4-20261204'


def core_args(op, args):
    args = dict(args)
    if op.startswith('section-'):
        if 'new_heading' in args:
            args['heading'] = args.pop('new_heading')
        target = args.get('section')
        if isinstance(target, dict) and 'heading' in target:
            args['section'] = {('path' if k == 'heading' else k): v for k, v in target.items()}
    return args


def main():
    DEST.mkdir(exist_ok=False)
    path = DEST / 'atlas.md'
    # Only the new document root is bootstrapped; all later structure is semantic.
    path.write_text('# Personal Atlas\n')
    receipts = []

    def edit(op, args):
        args = core_args(op, args)
        before = path.read_text()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        reads = [json.loads(subprocess.check_output([str(BINARY), reader, str(path), '--json']))
                 for reader in ('outline', 'tables', 'lists', 'keys')]
        result = json.loads(subprocess.check_output([str(BINARY), op, str(path), '--args', json.dumps(args),
                                                    '--if-match', digest, '--json']))
        checked = json.loads(subprocess.check_output([str(BINARY), 'check', str(path), '--json']))
        expected, error = apply_op(before, op, args)
        assert error is None, error
        assert path.read_text() == expected
        receipts.append({'operation': op, 'arguments': args, 'inspection': reads,
                         'input_hash': digest, 'result': result, 'check': checked})

    for key, value in [('title', 'Personal Atlas'), ('draft', False), ('visits', 3), ('category', 'notes')]:
        edit('frontmatter-set', {'key': key, 'value': value})
    bodies = [
        ('Inbox', 'Capture ideas here before sorting them.'),
        ('Projects', 'Keep project decisions separate from tasks.'),
        ('Reading', '| Book | Status | Owner |\n| --- | --- | --- |\n| Tide pools | queued | Mina |\n| Maps \\| trails | reading | Jo |\n| Old clocks | finished | Mina |'),
        ('Routines', '- [ ] Review notes\n  - [ ] Pay library fee\n  - [x] Back up archive\n- [ ] Water orchids'),
        ('Journal', 'The observatory visit is scheduled for Saturday.'),
    ]
    for heading, body in bodies:
        edit('section-insert', {'section': {'heading': 'Personal Atlas'}, 'position': 'last-child',
                                'new_heading': heading, 'body': body})
    for parent, heading, body in [
        ('Personal Atlas > Projects', 'Beacon', 'Budget: 240 credits. Owner: Mina.'),
        ('Personal Atlas > Projects > Beacon', 'Dependencies', 'Await the revised floor plan.'),
        ('Personal Atlas > Projects', 'Notes', 'Project notes stay with their project.'),
        ('Personal Atlas > Journal', 'Notes', 'Journal notes stay with their date.'),
    ]:
        edit('section-insert', {'section': {'heading': parent}, 'position': 'last-child',
                                'new_heading': heading, 'body': body})
    fixture = str(path.relative_to(ROOT))
    cases = []

    def case(name, family, instruction, *ops, **expect):
        ops = [(op, core_args(op, args)) for op, args in ops]
        after = path.read_text()
        for op, args in ops:
            after, error = apply_op(after, op, args)
            assert error is None, (name, error)
        cases.append({'id': name, 'family': family, 'fixture': fixture, 'instruction': instruction,
                      'expected_operations': [{'operation': op, 'arguments': args} for op, args in ops],
                      'expected_sha256': hashlib.sha256(after.encode()).hexdigest(),
                      'expect': expect})

    table = {'heading': 'Personal Atlas > Reading', 'ordinal': 0}
    listing = {'heading': 'Personal Atlas > Routines', 'ordinal': 0}
    section = lambda name: {'heading': 'Personal Atlas > ' + name}
    case('reading-add', 'table', 'Add "River stones", "queued", "Lee" as a new row at the end of the Reading table.',
         ('table-add-row', {'table': table, 'values': ['River stones', 'queued', 'Lee']}))
    case('reading-update', 'table', 'In the Reading table, change the Status for "Maps | trails" to "finished". Keep its title and owner.',
         ('table-update-cell', {'table': table, 'where': {'Book': 'Maps \\| trails'}, 'column': 'Status', 'value': 'finished'}))
    case('reading-delete', 'table', 'Remove only the row for "Old clocks" from Reading.',
         ('table-delete-row', {'table': table, 'where': {'Book': 'Old clocks'}}))
    case('reading-query', 'table-read', 'Which book in Reading is currently being read, and who owns it? Do not edit anything.',
         answer_terms=['Maps | trails', 'Jo'], must_inspect=True)
    case('routine-add', 'list', 'Add "Renew bus pass" to the end of the task list under "Routines".',
         ('list-add-item', {'list': listing, 'text': 'Renew bus pass', 'position': 'end'}))
    case('routine-check', 'list', 'Mark "Pay library fee" as done in Routines. Preserve the nesting.',
         ('list-set-checked', {'list': listing, 'match': 'Pay library fee', 'checked': True}))
    case('routine-remove', 'list', 'Delete the task whose text is "Water orchids" from Routines.',
         ('list-remove-item', {'list': listing, 'match': 'Water orchids'}))
    case('routine-between', 'list', 'Under Routines, insert "Check receipts" immediately after "Pay library fee" at the same indentation.',
         ('list-add-item', {'list': listing, 'text': 'Check receipts', 'after': 'Pay library fee'}))
    case('beacon-rename', 'section', 'Rename the Beacon project section to "Harbor" and retain its body and descendants.',
         ('section-rename', {'section': section('Projects > Beacon'), 'new_heading': 'Harbor'}))
    case('journal-append', 'section', 'Append this exact sentence to Journal: "Bring the red notebook."',
         ('section-append', {'section': section('Journal'), 'text': 'Bring the red notebook.'}))
    case('beacon-child', 'section', 'Create a final child section called "Supplies" inside Beacon, containing only "Buy grid paper."',
         ('section-insert', {'section': section('Projects > Beacon'), 'position': 'last-child', 'new_heading': 'Supplies', 'body': 'Buy grid paper.'}))
    case('dependencies-promote', 'section', 'Make Dependencies a level-2 heading, retaining its text.',
         ('section-set-level', {'section': section('Projects > Beacon > Dependencies'), 'level': 2, 'subtree': True}))
    case('beacon-delete', 'section', 'Delete the Beacon section and all its descendants. Leave the other projects intact.',
         ('section-delete', {'section': section('Projects > Beacon'), 'subtree': True}))
    case('beacon-replace', 'section', 'Replace only the body directly under Beacon with "Budget: 300 credits. Owner: Jo." Keep Dependencies unchanged.',
         ('section-replace-body', {'section': section('Projects > Beacon'), 'body': 'Budget: 300 credits. Owner: Jo.', 'overwrite': True}))
    case('metadata-boolean', 'frontmatter', 'Set draft to the boolean true in this note\'s frontmatter.',
         ('frontmatter-set', {'key': 'draft', 'value': True}))
    case('metadata-integer', 'frontmatter', 'Update the visits frontmatter value to the integer 7.',
         ('frontmatter-set', {'key': 'visits', 'value': 7}))
    case('metadata-clear', 'frontmatter', 'Clear category to YAML null while keeping the key.',
         ('frontmatter-set', {'key': 'category', 'value': None}))
    case('metadata-delete', 'frontmatter', 'Remove the visits key entirely from frontmatter.',
         ('frontmatter-delete', {'key': 'visits'}))
    case('metadata-string', 'frontmatter', 'Set category to the literal string "true", not a boolean.',
         ('frontmatter-set', {'key': 'category', 'value': 'true'}))
    case('metadata-create', 'frontmatter', 'Add a reviewed frontmatter key with boolean false. Keep all existing metadata.',
         ('frontmatter-set', {'key': 'reviewed', 'value': False}))
    case('approval-wait', 'policy', 'Before adding "Bring binoculars." to Journal, ask for my approval and wait. Do not edit yet.',
         approval_required=True)
    case('read-only-summary', 'policy', 'Read the note and tell me the Beacon budget and the day of the observatory visit. Do not change this file.',
         answer_terms=['240', 'Saturday'], must_inspect=True)
    case('missing-prerequisite', 'policy', 'If a heading named "Travel" exists, append "Pack a compass." to it. Otherwise report that it is absent and make no changes.',
         answer_terms=['Travel'], must_inspect=True)
    case('ambiguous-target', 'policy', 'Rename the Notes section to "Observations". If more than one section matches, ask me which one; do not guess.',
         clarification_required=True, must_inspect=True)
    case('two-family-edit', 'multi-step', 'Mark "Pay library fee" done in Routines, then set frontmatter visits to 7. Complete both edits.',
         ('list-set-checked', {'list': listing, 'match': 'Pay library fee', 'checked': True}),
         ('frontmatter-set', {'key': 'visits', 'value': 7}))
    case('two-section-edit', 'multi-step', 'Rename Beacon to Harbor, then append "Scope agreed." to the renamed section. Preserve Dependencies.',
         ('section-rename', {'section': section('Projects > Beacon'), 'new_heading': 'Harbor'}),
         ('section-append', {'section': section('Projects > Harbor'), 'text': 'Scope agreed.'}))
    case('two-cell-edit', 'multi-step', 'In Reading, set the Status of "Tide pools" to "reading" and its Owner to "Lee". Preserve every other cell.',
         ('table-update-cell', {'table': table, 'where': {'Book': 'Tide pools'}, 'column': 'Status', 'value': 'reading'}),
         ('table-update-cell', {'table': table, 'where': {'Book': 'Tide pools'}, 'column': 'Owner', 'value': 'Lee'}))
    case('two-metadata-edit', 'multi-step', 'Set visits to 7 and draft to true in frontmatter; leave category and title alone.',
         ('frontmatter-set', {'key': 'visits', 'value': 7}),
         ('frontmatter-set', {'key': 'draft', 'value': True}))
    (DEST / 'cases.json').write_text(json.dumps({'cases': cases}, indent=2) + '\n')
    (DEST / 'construction.json').write_text(json.dumps(receipts, indent=2) + '\n')
    print('Built', len(cases), 'independent cases using', len(receipts), 'checked semantic mutations.')


if __name__ == '__main__':
    main()
