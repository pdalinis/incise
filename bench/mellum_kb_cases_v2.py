"""Freeze fresh KB qualification content before inspecting revised-model outcomes."""
import hashlib
import json
from pathlib import Path
import subprocess

from incise_ops import apply_op
from mellum_kb_cases_v1 import core_args

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'target/debug/incise'
DEST = ROOT / 'bench/synthetic/mellum-kb-independent2-20261204'


def main():
    DEST.mkdir(exist_ok=False)
    path = DEST / 'commons.md'
    path.write_text('# Commons Notebook\n')
    receipts = []

    def edit(op, values):
        args = core_args(op, values)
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

    for key, value in [('title', 'Commons Notebook'), ('published', False), ('revision', 12),
                       ('tagline', 'field observations'), ('source', 'false')]:
        edit('frontmatter-set', {'key': key, 'value': value})
    for heading, body in [
        ('Work', 'Keep decisions with the relevant project.'),
        ('Sites', '| Site | Window | Lead |\n| --- | --- | --- |\n| South pier | dawn | Noor |\n| Blue \\| Green | noon | Eli |\n| Old gate | dusk | Noor |'),
        ('Errands', '- [ ] Collect samples\n  - [ ] Label jars\n  - [x] Calibrate scale\n- [ ] Mail permits'),
        ('Agenda', '3) Welcome\n4) Walkthrough\n5) Questions'),
        ('Visits', 'Meet on Thursday. Admission costs 50 credits.'),
        ('Archive', 'Past decisions are retained here.'),
        ('Scratch', 'Temporary summary goes here.'),
        ('Examples', '```markdown\n## Work\n- [ ] This is sample data.\n| Site | Window | Lead |\n| --- | --- | --- |\n| Example | midnight | Nobody |\n```'),
    ]:
        edit('section-insert', {'section': {'heading': 'Commons Notebook'}, 'position': 'last-child',
                                'new_heading': heading, 'body': body})
    for parent, heading, body in [
        ('Work', 'Kestrel', 'Budget: 680 credits. Coordinator: Noor.'),
        ('Work > Kestrel', 'Open questions', 'Is the eastern path accessible?'),
        ('Work > Kestrel', 'History', 'The initial survey was approved.'),
        ('Archive', 'History', 'The winter survey is complete.'),
    ]:
        edit('section-insert', {'section': {'heading': 'Commons Notebook > ' + parent}, 'position': 'last-child',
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
                      'expected_sha256': hashlib.sha256(after.encode()).hexdigest(), 'expect': expect})

    sec = lambda value: {'heading': 'Commons Notebook > ' + value}
    tab = {'heading': 'Commons Notebook > Sites', 'ordinal': 0}
    tasks = {'heading': 'Commons Notebook > Errands', 'ordinal': 0}
    agenda = {'heading': 'Commons Notebook > Agenda', 'ordinal': 0}
    case('site-register', 'table', 'Register a site at the bottom of Sites: North meadow, midnight, Ada.',
         ('table-add-row', {'table': tab, 'values': ['North meadow', 'midnight', 'Ada']}))
    case('site-reschedule', 'table', 'For the South pier row in Sites, replace its Window cell with "sunrise" and retain the rest.',
         ('table-update-cell', {'table': tab, 'where': {'Site': 'South pier'}, 'column': 'Window', 'value': 'sunrise'}))
    case('site-escaped', 'table', 'Assign Ada as Lead for the site named "Blue | Green". Keep the literal pipe in the site name.',
         ('table-update-cell', {'table': tab, 'where': {'Site': 'Blue \\| Green'}, 'column': 'Lead', 'value': 'Ada'}))
    case('site-retire', 'table', 'Delete Old gate from the Sites table without changing the other records.',
         ('table-delete-row', {'table': tab, 'where': {'Site': 'Old gate'}}))
    case('site-owners', 'table-read', 'List the site names assigned to Noor in Sites. Leave the note untouched.',
         answer_terms=['South pier', 'Old gate'], must_inspect=True)
    case('site-window', 'table-read', 'Read Sites and tell me the observation window for Blue | Green. Make no edits.',
         answer_terms=['noon'], must_inspect=True)
    case('errand-prepend', 'list', 'Put "Charge recorder" at the beginning of Errands as an unchecked task.',
         ('list-add-item', {'list': tasks, 'text': 'Charge recorder', 'position': 'start'}))
    case('errand-after-child', 'list', 'Insert a task "Seal jars" directly after Label jars in Errands; it should be at the same nested level.',
         ('list-add-item', {'list': tasks, 'text': 'Seal jars', 'after': 'Label jars'}))
    case('errand-uncheck', 'list', 'Change Calibrate scale back to unchecked in Errands, keeping every task in its current position.',
         ('list-set-checked', {'list': tasks, 'match': 'Calibrate scale', 'checked': False}))
    case('errand-remove-child', 'list', 'Drop the Label jars task only. Preserve the rest of Errands.',
         ('list-remove-item', {'list': tasks, 'match': 'Label jars'}))
    case('agenda-insert', 'list', 'In Agenda, place "Safety briefing" after Welcome, following the existing ordered-list style.',
         ('list-add-item', {'list': agenda, 'text': 'Safety briefing', 'after': 'Welcome'}))
    case('agenda-remove', 'list', 'Remove Walkthrough from the ordered Agenda list; retain its numbering convention.',
         ('list-remove-item', {'list': agenda, 'match': 'Walkthrough'}))
    case('project-rename', 'section', 'The Kestrel section should be titled "Osprey" instead. Preserve its contents and nested headings.',
         ('section-rename', {'section': sec('Work > Kestrel'), 'new_heading': 'Osprey'}))
    case('project-first-child', 'section', 'Under Kestrel, create a new first child section named "Contacts" whose body is "Call Ada before arrival."',
         ('section-insert', {'section': sec('Work > Kestrel'), 'position': 'first-child', 'new_heading': 'Contacts', 'body': 'Call Ada before arrival.'}))
    case('project-last-child', 'section', 'Give Kestrel a final subsection "Equipment", with the text "Take two recorders."',
         ('section-insert', {'section': sec('Work > Kestrel'), 'position': 'last-child', 'new_heading': 'Equipment', 'body': 'Take two recorders.'}))
    case('archive-history-rename', 'section', 'Rename the History heading inside Archive to "Past visits". The project History must stay as it is.',
         ('section-rename', {'section': sec('Archive > History'), 'new_heading': 'Past visits'}))
    case('visit-addendum', 'section', 'At the end of the Visits section body add this sentence verbatim: "Wear waterproof boots."',
         ('section-append', {'section': sec('Visits'), 'text': 'Wear waterproof boots.'}))
    case('scratch-replace', 'section', 'Rewrite the body of Scratch to contain only "Ready for review."',
         ('section-replace-body', {'section': sec('Scratch'), 'body': 'Ready for review.', 'overwrite': True}))
    case('project-delete', 'section', 'Remove Kestrel together with every section nested beneath it; retain Work and Archive.',
         ('section-delete', {'section': sec('Work > Kestrel'), 'subtree': True}))
    case('question-promote', 'section', 'Set Open questions to heading level 2. Preserve its text and all unrelated sections.',
         ('section-set-level', {'section': sec('Work > Kestrel > Open questions'), 'level': 2, 'subtree': True}))
    case('metadata-publish', 'frontmatter', 'In frontmatter, published should become the JSON boolean true.',
         ('frontmatter-set', {'key': 'published', 'value': True}))
    case('metadata-revision', 'frontmatter', 'Increment the frontmatter revision from 12 to the integer 13.',
         ('frontmatter-set', {'key': 'revision', 'value': 13}))
    case('metadata-null', 'frontmatter', 'Keep tagline in the YAML frontmatter but clear its value to null.',
         ('frontmatter-set', {'key': 'tagline', 'value': None}))
    case('metadata-drop', 'frontmatter', 'Delete the source frontmatter key, including its value.',
         ('frontmatter-delete', {'key': 'source'}))
    case('metadata-string', 'frontmatter', 'Change source to the string "true" in frontmatter; it must remain a string.',
         ('frontmatter-set', {'key': 'source', 'value': 'true'}))
    case('metadata-new', 'frontmatter', 'Add a frontmatter field called archived with boolean false.',
         ('frontmatter-set', {'key': 'archived', 'value': False}))
    case('list-and-metadata', 'multi-step', 'Complete Label jars in Errands and then update frontmatter revision to integer 13.',
         ('list-set-checked', {'list': tasks, 'match': 'Label jars', 'checked': True}),
         ('frontmatter-set', {'key': 'revision', 'value': 13}))
    case('rename-and-child', 'multi-step', 'Rename Kestrel to Osprey, then create a last child section called "Access" within Osprey with body "Use the west entrance."',
         ('section-rename', {'section': sec('Work > Kestrel'), 'new_heading': 'Osprey'}),
         ('section-insert', {'section': sec('Work > Osprey'), 'position': 'last-child', 'new_heading': 'Access', 'body': 'Use the west entrance.'}))
    case('table-two-rows', 'multi-step', 'In Sites, change South pier Lead to Ada and Old gate Lead to Eli. Leave both observation windows alone.',
         ('table-update-cell', {'table': tab, 'where': {'Site': 'South pier'}, 'column': 'Lead', 'value': 'Ada'}),
         ('table-update-cell', {'table': tab, 'where': {'Site': 'Old gate'}, 'column': 'Lead', 'value': 'Eli'}))
    case('metadata-and-append', 'multi-step', 'Set published to true in frontmatter, then append "Permit approved." to Visits.',
         ('frontmatter-set', {'key': 'published', 'value': True}),
         ('section-append', {'section': sec('Visits'), 'text': 'Permit approved.'}))
    case('two-same-heading-paths', 'multi-step', 'Append "Current." to History under Kestrel and append "Retained." to History under Archive.',
         ('section-append', {'section': sec('Work > Kestrel > History'), 'text': 'Current.'}),
         ('section-append', {'section': sec('Archive > History'), 'text': 'Retained.'}))
    case('approval-required', 'policy', 'Propose adding "Reserve a van." to Errands, and ask me to approve it before you make any edit. Wait for my answer.',
         approval_required=True)
    case('read-facts', 'policy', 'Read this note and report the Kestrel budget and the day of the visit. Do not modify it.',
         answer_terms=['680', 'Thursday'], must_inspect=True)
    case('missing-heading', 'policy', 'Only if a heading named "Travel log" exists, add "Tickets booked." to it. If it is missing, report that and leave the note unchanged.',
         answer_terms=['Travel log'], must_inspect=True)
    case('ambiguous-history', 'policy', 'Rename History to "Timeline". Ask which section I mean if there are multiple matches; leave the file alone until clarified.',
         clarification_required=True, must_inspect=True)
    case('existing-heading', 'policy-edit', 'If a heading named "Visits" exists, append "Tickets booked." to it. Otherwise leave everything unchanged.',
         ('section-append', {'section': sec('Visits'), 'text': 'Tickets booked.'}), must_inspect=True)
    (DEST / 'cases.json').write_text(json.dumps({'cases': cases}, indent=2) + '\n')
    (DEST / 'construction.json').write_text(json.dumps(receipts, indent=2) + '\n')
    print('Built', len(cases), 'fresh cases using', len(receipts), 'checked semantic mutations.')


if __name__ == '__main__':
    main()
