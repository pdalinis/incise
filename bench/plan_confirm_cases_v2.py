"""Freeze a second independent plan-confirm evaluation cohort built through semantic Incise operations.

The fixture is a high-school robotics club season notebook, a subject no earlier
cohort uses. Its document structure, wording and requests were written fresh;
no model outcome and no earlier cohort's requests were consulted.
"""
import hashlib
import json
from pathlib import Path
import subprocess

from incise_ops import apply_op
from mellum_kb_cases_v1 import core_args

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'target/debug/incise'
DEST = ROOT / 'bench/synthetic/plan-confirm-v2-20261205'
NAME = 'Northfield Robotics Club'


def main():
    DEST.mkdir(exist_ok=False)
    path = DEST / 'robotics.md'
    # Bootstrap: the document root plus the one nested frontmatter map. No Incise
    # operation creates a YAML map, so the `robot` parent is seeded with one leaf
    # here; every other key, section, table and list is added semantically.
    path.write_text('---\nrobot:\n  name: Sprocket\n---\n\n# ' + NAME + '\n')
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

    for key, value in [('robot.weight_kg', 54), ('robot.drivetrain', 'tank'), ('robot.competition_ready', False),
                       ('title', 'Northfield Robotics Club Season Notebook'), ('team_number', 4471),
                       ('members', 18), ('meets_weekly', True), ('season', '2026-27'), ('room_code', 'B114'),
                       ('sponsor', None), ('inspection_passed', 'pending'), ('next_meeting', 'Thursday')]:
        edit('frontmatter-set-typed', {'key': key, 'value': value})
    for heading, body in [
        ('Season Overview', 'We meet Mondays and Thursdays in room B114 from 3:30 to 5:30. '
                            'The regional qualifier is on 7 February in Dayton.'),
        ('Build', 'Build nights follow the plan on the whiteboard; nobody cuts metal alone.'),
        ('Team', 'Every member signs the safety contract before touching a power tool.'),
        ('Competitions', 'Registration fees are paid by the booster club.'),
        ('Outreach', 'We run two library demos each term.'),
        ('Archive', "Last season's build photos are on the shared drive."),
    ]:
        edit('section-insert', {'section': {'heading': NAME}, 'position': 'last-child',
                                'new_heading': heading, 'body': body})
    for parent, heading, body in [
        ('Build', 'Drivetrain', 'Six-wheel tank drive with two NEO motors per side.'),
        ('Build > Drivetrain', 'Testing', 'Each run is three minutes on the practice carpet.'),
        ('Build > Drivetrain > Testing', 'Motor Logs',
         '| Run | Motor | Peak Temp | Result |\n| --- | --- | --- | --- |\n'
         '| T-01 | front left | 61 C | pass |\n'
         '| T-02 | front right | 74 C | pass |\n'
         '| T-03 | rear left | 88 C | fail |\n'
         '| T-04 | rear right | 69 C | pass |'),
        ('Build > Drivetrain > Testing > Motor Logs', 'Overheating',
         'Rear left ran hot after the gearbox swap; regrease it before the next run.'),
        ('Build', 'Arm', 'Single-jointed pivot arm with a gas spring for counterbalance.'),
        ('Build > Arm', 'Testing', 'Lift a game piece twenty times in a row without a stall.'),
        ('Build > Arm', 'Wiring', 'Route arm cables through the drag chain only.'),
        ('Build', 'Bill of Materials',
         'Costs are per unit, before tax.\n\n'
         '| Part | Supplier | Qty | Unit Cost |\n| --- | --- | --- | --- |\n'
         '| NEO motor | REV | 4 | 45.00 |\n'
         '| Bearing 8 mm \\| flanged | VEXpro | 16 | 1.20 |\n'
         '| Aluminum tube 1x2 | McMaster | 6 | 18.50 |\n'
         '| Battery 12V | AndyMark | 3 | 52.00 |\n'
         '| Bumper fabric | local fabric shop | 2 | 11.00 |'),
        ('Team', 'Roster',
         '| Name | Grade | Subteam | Role |\n| --- | --- | --- | --- |\n'
         '| Ana Ruiz | 11 | Software | lead programmer |\n'
         '| Jamal Price | 12 | Drive | driver |\n'
         '| Wen Li | 10 | Outreach | captain |\n'
         '| Theo Marsh | 9 | Mechanical | builder |\n'
         '| Kofi Mensah | 10 | Mechanical | CAD |'),
        ('Team', 'Schedule',
         '| Day | Time | Activity | Lead |\n| --- | --- | --- | --- |\n'
         '| Monday | 3:30 | Build session | Mr. Lindqvist |\n'
         '| Monday | 4:45 | Code review | Ana |\n'
         '| Thursday | 3:30 | Driver practice | Jamal |\n'
         '| Thursday | 4:45 | Outreach planning | Wen |\n'
         '| Saturday | 10:00 | Open lab | Ms. Okafor |'),
        ('Team', 'Duties',
         '- [ ] Book the gym for the scrimmage\n- [x] Collect permission slips\n'
         '  - [x] Ninth graders\n  - [ ] Tenth graders\n  - [ ] Eleventh graders\n'
         '- [ ] Charge all batteries\n- [x] Order replacement wheels\n- [ ] Update the sponsor slide'),
        ('Team', 'Notes', 'Captain elections happen in the first week of March.'),
        ('Competitions', 'Regional Qualifier', 'Dayton, 7 February. Load-in starts at 7:00.'),
        ('Competitions > Regional Qualifier', 'Pit Checklist',
         'Steps 1 to 3 happen at the loading dock.\n\n'
         '4) Unload the robot cart\n5) Plug in the battery charger\n'
         '6) Run the pre-match inspection\n7) Sign the pit log'),
        ('Competitions > Regional Qualifier', 'Notes', 'Bring the spare battery strap; we lost one last year.'),
        ('Competitions', 'Scrimmage', 'Hosted in our own gym on 17 January.'),
        ('Outreach', 'Newsletter Template',
         'Copy this skeleton into the newsletter doc each month.\n\n'
         '```markdown\n## Club News\n\n| Date | Event |\n| --- | --- |\n| TBD | TBD |\n```'),
        ('Outreach', 'Demo Days', 'Next demo is at Eastside Library on 24 January.'),
    ]:
        edit('section-insert', {'section': {'heading': NAME + ' > ' + parent}, 'position': 'last-child',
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

    sec = lambda value: {'heading': NAME + ' > ' + value}
    motors = {'heading': NAME + ' > Build > Drivetrain > Testing > Motor Logs', 'ordinal': 0}
    bom = {'heading': NAME + ' > Build > Bill of Materials', 'ordinal': 0}
    roster = {'heading': NAME + ' > Team > Roster', 'ordinal': 0}
    sched = {'heading': NAME + ' > Team > Schedule', 'ordinal': 0}
    duties = {'heading': NAME + ' > Team > Duties', 'ordinal': 0}
    pit = {'heading': NAME + ' > Competitions > Regional Qualifier > Pit Checklist', 'ordinal': 0}
    fm = 'frontmatter-set-typed'

    # --- table -------------------------------------------------------------
    case('motor-log-new-run', 'table', 'log another drivetrain run at the bottom of Motor Logs: T-05, rear left, 66 C, pass',
         ('table-add-row', {'table': motors, 'values': ['T-05', 'rear left', '66 C', 'pass']}))
    case('motor-log-retest', 'table', 'We think the thermometer was off on T-02. Change its Result to "retest" and leave the temperature alone.',
         ('table-update-cell', {'table': motors, 'where': {'Run': 'T-02'}, 'column': 'Result', 'value': 'retest'}))
    case('motor-log-drop-first', 'table', 'T-01 was a warm-up run and should not have been logged. Please delete that row from Motor Logs.',
         ('table-delete-row', {'table': motors, 'where': {'Run': 'T-01'}}))
    case('bom-flanged-qty', 'table', 'In the Bill of Materials, the flanged 8 mm bearings ("Bearing 8 mm | flanged") should be 24, not 16. Only the Qty changes.',
         ('table-update-cell', {'table': bom, 'where': {'Part': 'Bearing 8 mm \\| flanged'}, 'column': 'Qty', 'value': '24'}))
    case('bom-add-top', 'table', 'Add a row at the very top of the bill of materials (above NEO motor): Part "Swerve module", Supplier "REV", Qty 4, Unit Cost 120.00.',
         ('table-add-row', {'table': bom, 'values': ['Swerve module', 'REV', '4', '120.00'], 'position': 'start'}))
    case('bom-drop-fabric', 'table', "the bumpers are already done so we don't need bumper fabric on the BOM anymore - remove it",
         ('table-delete-row', {'table': bom, 'where': {'Part': 'Bumper fabric'}}))
    case('bom-battery-price', 'table', 'AndyMark dropped the battery price. Set the Unit Cost for Battery 12V to 49.50.',
         ('table-update-cell', {'table': bom, 'where': {'Part': 'Battery 12V'}, 'column': 'Unit Cost', 'value': '49.50'}))
    case('schedule-code-review-lead', 'table', "Ana has exams, so Kofi is leading Monday's code review for now. Update the Lead on that schedule row.",
         ('table-update-cell', {'table': sched, 'where': {'Activity': 'Code review'}, 'column': 'Lead', 'value': 'Kofi'}))
    case('schedule-driver-time', 'table', 'Driver practice is moving to 4:00 because the gym is busy until then. Change only its Time in the Schedule.',
         ('table-update-cell', {'table': sched, 'where': {'Activity': 'Driver practice'}, 'column': 'Time', 'value': '4:00'}))
    case('schedule-drop-outreach', 'table', 'we merged outreach planning into the Monday build session, so delete the Outreach planning row from the schedule',
         ('table-delete-row', {'table': sched, 'where': {'Activity': 'Outreach planning'}}))
    case('schedule-add-first', 'table', 'Put a safety briefing first in the Schedule table, before everything else: Monday, 3:00, Safety briefing, Ms. Okafor.',
         ('table-add-row', {'table': sched, 'values': ['Monday', '3:00', 'Safety briefing', 'Ms. Okafor'], 'position': 'start'}))
    case('roster-new-member', 'table', 'New member! Add Lena Fischer to the end of the roster: grade 9, Software subteam, role "programmer".',
         ('table-add-row', {'table': roster, 'values': ['Lena Fischer', '9', 'Software', 'programmer']}))
    case('roster-theo-subteam', 'table', 'Theo switched from Mechanical to Drive. Fix his Subteam in the Roster.',
         ('table-update-cell', {'table': roster, 'where': {'Name': 'Theo Marsh'}, 'column': 'Subteam', 'value': 'Drive'}))
    case('roster-remove-kofi', 'table', 'Kofi Mensah transferred schools. Take him off the roster, nothing else.',
         ('table-delete-row', {'table': roster, 'where': {'Name': 'Kofi Mensah'}}))

    # --- table-read --------------------------------------------------------
    case('read-failed-runs', 'table-read', 'which motor test runs failed? just tell me, dont edit anything',
         answer_terms=['T-03'], must_inspect=True)
    case('read-driver-lead', 'table-read', 'Who leads driver practice, and on which day? Read-only please.',
         answer_terms=['Jamal', 'Thursday'], must_inspect=True)
    case('read-monday', 'table-read', 'What activities are on the schedule for Monday? Do not change the notebook.',
         answer_terms=['Build session', 'Code review'], must_inspect=True)
    case('read-bearing-count', 'table-read', 'How many of the flanged bearings do we have on the bill of materials, and from which supplier? No edits.',
         answer_terms=['16', 'VEXpro'], must_inspect=True)
    case('read-kofi-subteam', 'table-read', "Quick question - what subteam is Kofi on? Don't touch the file.",
         answer_terms=['Mechanical'], must_inspect=True)
    case('read-neo-total', 'table-read', 'Using the Bill of Materials, what do all the NEO motors cost together (Qty times Unit Cost)? Answer only, leave the file as is.',
         answer_terms=['180'], must_inspect=True)

    # --- list --------------------------------------------------------------
    case('duties-tick-tenth', 'list', 'All the tenth grade permission slips are in - tick "Tenth graders" under Duties.',
         ('list-set-checked', {'list': duties, 'match': 'Tenth graders', 'checked': True}))
    case('duties-reopen-wheels', 'list', 'The wheel order got cancelled by the supplier. Reopen "Order replacement wheels" in Duties.',
         ('list-set-checked', {'list': duties, 'match': 'Order replacement wheels', 'checked': False}))
    case('duties-untick-ninth', 'list', 'two ninth graders still owe slips, so mark "Ninth graders" as not done',
         ('list-set-checked', {'list': duties, 'match': 'Ninth graders', 'checked': False}))
    case('duties-complete-batteries', 'list', 'Complete the "Charge all batteries" task on the Duties list, they are all charged.',
         ('list-set-checked', {'list': duties, 'match': 'Charge all batteries', 'checked': True}))
    case('duties-add-top', 'list', 'Add "Reserve the school van" as an unchecked task at the top of Duties - it is the most urgent thing.',
         ('list-add-item', {'list': duties, 'text': 'Reserve the school van', 'position': 'start'}))
    case('duties-add-bottom', 'list', 'Can you add "Print team buttons" to the end of the duties list?',
         ('list-add-item', {'list': duties, 'text': 'Print team buttons', 'position': 'end'}))
    case('duties-add-after-gym', 'list', 'Right below "Book the gym for the scrimmage" in Duties, add a new task: "Email the referees".',
         ('list-add-item', {'list': duties, 'text': 'Email the referees', 'after': 'Book the gym for the scrimmage'}))
    case('duties-add-twelfth', 'list', 'The permission slip subtasks are missing seniors. Add "Twelfth graders" as another subtask under "Collect permission slips", after "Eleventh graders", same indentation.',
         ('list-add-item', {'list': duties, 'text': 'Twelfth graders', 'after': 'Eleventh graders'}))
    case('duties-remove-sponsor', 'list', 'Wen already updated the sponsor slide offline, so just remove that task from Duties.',
         ('list-remove-item', {'list': duties, 'match': 'Update the sponsor slide'}))
    case('duties-remove-ninth', 'list', 'Ninth graders sign a different form now. Delete the "Ninth graders" subtask from Duties; keep the other slip subtasks.',
         ('list-remove-item', {'list': duties, 'match': 'Ninth graders'}))
    case('pit-insert-bumpers', 'list', 'In the Pit Checklist, add "Zip-tie the bumpers" right after "Plug in the battery charger". keep the numbering consistent',
         ('list-add-item', {'list': pit, 'text': 'Zip-tie the bumpers', 'after': 'Plug in the battery charger'}))
    case('pit-remove-inspection', 'list', 'Inspection happens at the field this year, not in the pit. Remove "Run the pre-match inspection" from the Pit Checklist.',
         ('list-remove-item', {'list': pit, 'match': 'Run the pre-match inspection'}))
    case('pit-append-toolbox', 'list', 'pit checklist needs one more step at the end: "Pack the toolbox"',
         ('list-add-item', {'list': pit, 'text': 'Pack the toolbox', 'position': 'end'}))
    case('pit-first-step', 'list', 'Make "Find our pit number" the first step of the Pit Checklist (so it becomes step 4 and the others shift down).',
         ('list-add-item', {'list': pit, 'text': 'Find our pit number', 'position': 'start'}))

    # --- section -----------------------------------------------------------
    case('overview-append', 'section', 'Add to the end of the Season Overview: "Snacks are on the parents\' rota."',
         ('section-append', {'section': sec('Season Overview'), 'text': "Snacks are on the parents' rota."}))
    case('build-replace-intro', 'section', 'Swap the intro text under Build for "Safety glasses on before you enter the shop." Drivetrain, Arm and the Bill of Materials must stay exactly as they are.',
         ('section-replace-body', {'section': sec('Build'), 'body': 'Safety glasses on before you enter the shop.', 'overwrite': True}))
    case('arm-first-child', 'section', 'Add a "Gripper" subsection to Arm, as its first subsection (before Testing), with the text "Compliant wheels, driven by one motor."',
         ('section-insert', {'section': sec('Build > Arm'), 'position': 'first-child', 'new_heading': 'Gripper', 'body': 'Compliant wheels, driven by one motor.'}))
    case('competitions-last-child', 'section', 'We registered for states. Add a "State Championship" section as the last subsection of Competitions with "Columbus, 28 March."',
         ('section-insert', {'section': sec('Competitions'), 'position': 'last-child', 'new_heading': 'State Championship', 'body': 'Columbus, 28 March.'}))
    case('kickoff-before-regional', 'section', 'put a new "Kickoff" section before the Regional Qualifier, same heading level, body: "Game reveal watch party on 10 January."',
         ('section-insert', {'section': sec('Competitions > Regional Qualifier'), 'position': 'before', 'new_heading': 'Kickoff', 'body': 'Game reveal watch party on 10 January.'}))
    case('summer-camp-after-demos', 'section', 'Under Outreach, add a "Summer Camp" section right after Demo Days at the same level. Text: "Two-week camp for middle schoolers in July."',
         ('section-insert', {'section': sec('Outreach > Demo Days'), 'position': 'after', 'new_heading': 'Summer Camp', 'body': 'Two-week camp for middle schoolers in July.'}))
    case('delete-overheating', 'section', 'We swapped the rear left motor, so the Overheating note is obsolete. Delete that section.',
         ('section-delete', {'section': sec('Build > Drivetrain > Testing > Motor Logs > Overheating'), 'subtree': True}))
    case('delete-arm', 'section', 'We scrapped the arm design entirely. Remove the Arm section along with everything under it (its Testing and Wiring too). The drivetrain Testing section stays.',
         ('section-delete', {'section': sec('Build > Arm'), 'subtree': True}))
    case('delete-newsletter', 'section', 'Delete the Newsletter Template section, code block and all - the newsletter has its own doc now.',
         ('section-delete', {'section': sec('Outreach > Newsletter Template'), 'subtree': True}))
    case('rename-team-notes', 'section', 'Rename the Notes section under Team to "Elections". Leave the Notes under Regional Qualifier alone.',
         ('section-rename', {'section': sec('Team > Notes'), 'new_heading': 'Elections'}))
    case('rename-arm-testing', 'section', 'the Testing heading under Arm should say "Arm Trials" so people stop confusing it with drivetrain testing',
         ('section-rename', {'section': sec('Build > Arm > Testing'), 'new_heading': 'Arm Trials'}))
    case('promote-drive-testing', 'section', 'Make the drivetrain Testing section a level-3 heading, and bring Motor Logs and Overheating up a level with it.',
         ('section-set-level', {'section': sec('Build > Drivetrain > Testing'), 'level': 3, 'subtree': True}))
    case('promote-regional', 'section', 'Regional Qualifier is big enough to be its own chapter. Promote it to H2; Pit Checklist and its Notes should move up too.',
         ('section-set-level', {'section': sec('Competitions > Regional Qualifier'), 'level': 2, 'subtree': True}))
    case('demote-outreach', 'section', 'Outreach should be an H3 instead of an H2 (so it sits under Competitions). Push Newsletter Template and Demo Days down a level along with it.',
         ('section-set-level', {'section': sec('Outreach'), 'level': 3, 'subtree': True}))
    case('regional-notes-append', 'section', 'In the Notes for the Regional Qualifier (not the Team notes), add: "Label every battery with the team number."',
         ('section-append', {'section': sec('Competitions > Regional Qualifier > Notes'), 'text': 'Label every battery with the team number.'}))
    case('archive-replace', 'section', 'Replace whatever is in the Archive section with: "Photos moved to the club album in November."',
         ('section-replace-body', {'section': sec('Archive'), 'body': 'Photos moved to the club album in November.', 'overwrite': True}))
    case('team-first-child', 'section', 'Team needs a "Safety" subsection, and it should come first, before the Roster. Body: "Long hair tied back near the drill press."',
         ('section-insert', {'section': sec('Team'), 'position': 'first-child', 'new_heading': 'Safety', 'body': 'Long hair tied back near the drill press.'}))
    case('drivetrain-replace-intro', 'section', 'Update the Drivetrain description: replace its intro with "Swerve drive with four modules." Keep the Testing subsection and everything under it.',
         ('section-replace-body', {'section': sec('Build > Drivetrain'), 'body': 'Swerve drive with four modules.', 'overwrite': True}))

    # --- frontmatter -------------------------------------------------------
    case('fm-members', 'frontmatter', 'Three more students joined, so members should be 21 now (as a number).',
         (fm, {'key': 'members', 'value': 21}))
    case('fm-meets-weekly-off', 'frontmatter', "We're pausing weekly meetings over winter break. Set meets_weekly to false - the boolean.",
         (fm, {'key': 'meets_weekly', 'value': False}))
    case('fm-robot-weight', 'frontmatter', 'robot weighed in at 57 kg after the bumpers went on. update robot.weight_kg to 57',
         (fm, {'key': 'robot.weight_kg', 'value': 57}))
    case('fm-robot-drivetrain', 'frontmatter', 'We rebuilt the base. Change the drivetrain under robot to the string "swerve".',
         (fm, {'key': 'robot.drivetrain', 'value': 'swerve'}))
    case('fm-next-meeting-null', 'frontmatter', 'Nothing is scheduled yet, so set next_meeting to null. Keep the key.',
         (fm, {'key': 'next_meeting', 'value': None}))
    case('fm-delete-room', 'frontmatter', 'We no longer have a fixed room. Delete room_code from the frontmatter completely.',
         ('frontmatter-delete', {'key': 'room_code'}))
    case('fm-delete-drivetrain', 'frontmatter', 'Remove the drivetrain entry from the robot block in the frontmatter; leave name, weight and the readiness flag.',
         ('frontmatter-delete', {'key': 'robot.drivetrain'}))
    case('fm-create-captain', 'frontmatter', 'add a captain key to the frontmatter with the value "Wen Li"',
         (fm, {'key': 'captain', 'value': 'Wen Li'}))
    case('fm-inspection-string-true', 'frontmatter', 'Set inspection_passed to "true" as text in quotes, not a YAML boolean - the event portal import expects a string there.',
         (fm, {'key': 'inspection_passed', 'value': 'true'}))
    case('fm-competition-ready', 'frontmatter', 'The robot passed its shakedown. Set robot.competition_ready to the boolean true.',
         (fm, {'key': 'robot.competition_ready', 'value': True}))
    case('fm-sponsor', 'frontmatter', 'We finally have a sponsor! Set sponsor (currently empty) to "Kettering Tool and Die".',
         (fm, {'key': 'sponsor', 'value': 'Kettering Tool and Die'}))
    case('fm-team-number', 'frontmatter', 'FIRST reassigned our team number. Change team_number to the integer 9012.',
         (fm, {'key': 'team_number', 'value': 9012}))

    # --- multi-step --------------------------------------------------------
    case('multi-tick-and-members', 'multi-step', 'Tick "Tenth graders" in Duties, and bump members in the frontmatter to 19 (a new tenth grader joined).',
         ('list-set-checked', {'list': duties, 'match': 'Tenth graders', 'checked': True}),
         (fm, {'key': 'members', 'value': 19}))
    case('multi-rename-arm-testing-append', 'multi-step', 'Rename the Testing section under Arm to "Arm Trials", then append "Record stalls on the clipboard." to that renamed section.',
         ('section-rename', {'section': sec('Build > Arm > Testing'), 'new_heading': 'Arm Trials'}),
         ('section-append', {'section': sec('Build > Arm > Arm Trials'), 'text': 'Record stalls on the clipboard.'}))
    case('multi-rename-scrimmage-append', 'multi-step', 'scrimmage is now "Home Scrimmage" - rename the heading and then add "Doors open at 9:00." at the end of it',
         ('section-rename', {'section': sec('Competitions > Scrimmage'), 'new_heading': 'Home Scrimmage'}),
         ('section-append', {'section': sec('Competitions > Home Scrimmage'), 'text': 'Doors open at 9:00.'}))
    case('multi-bom-qty-and-add', 'multi-step', 'Two BOM changes: NEO motor quantity goes to 6, and add a row at the end for "Through-bore encoder", REV, 4, 48.00.',
         ('table-update-cell', {'table': bom, 'where': {'Part': 'NEO motor'}, 'column': 'Qty', 'value': '6'}),
         ('table-add-row', {'table': bom, 'values': ['Through-bore encoder', 'REV', '4', '48.00']}))
    case('multi-schedule-and-roster', 'multi-step', 'Wen is stepping back from outreach planning. In the Schedule, make Jamal the lead for Outreach planning, and in the Roster change Wen Li\'s role to "advisor".',
         ('table-update-cell', {'table': sched, 'where': {'Activity': 'Outreach planning'}, 'column': 'Lead', 'value': 'Jamal'}),
         ('table-update-cell', {'table': roster, 'where': {'Name': 'Wen Li'}, 'column': 'Role', 'value': 'advisor'}))
    case('multi-both-notes', 'multi-step', 'Add "Reviewed by Ms. Okafor." to the end of both Notes sections - the Team one and the Regional Qualifier one.',
         ('section-append', {'section': sec('Team > Notes'), 'text': 'Reviewed by Ms. Okafor.'}),
         ('section-append', {'section': sec('Competitions > Regional Qualifier > Notes'), 'text': 'Reviewed by Ms. Okafor.'}))
    case('multi-pit-swap', 'multi-step', 'In the Pit Checklist, remove "Sign the pit log" and add "Check in with the pit admin" right after "Unload the robot cart".',
         ('list-remove-item', {'list': pit, 'match': 'Sign the pit log'}),
         ('list-add-item', {'list': pit, 'text': 'Check in with the pit admin', 'after': 'Unload the robot cart'}))
    case('multi-states-and-flag', 'multi-step', 'We qualified! Add "State Championship" as the last subsection of Competitions with the body "Columbus, 28 March." and add a frontmatter boolean qualified_for_state set to true.',
         ('section-insert', {'section': sec('Competitions'), 'position': 'last-child', 'new_heading': 'State Championship', 'body': 'Columbus, 28 March.'}),
         (fm, {'key': 'qualified_for_state', 'value': True}))
    case('multi-robot-keys', 'multi-step', 'After weigh-in: set robot.weight_kg to 56 and robot.competition_ready to true (boolean).',
         (fm, {'key': 'robot.weight_kg', 'value': 56}),
         (fm, {'key': 'robot.competition_ready', 'value': True}))
    case('multi-motor-cleanup', 'multi-step', 'The rear left motor was replaced. Delete the T-03 row from Motor Logs and delete the Overheating section too.',
         ('table-delete-row', {'table': motors, 'where': {'Run': 'T-03'}}),
         ('section-delete', {'section': sec('Build > Drivetrain > Testing > Motor Logs > Overheating'), 'subtree': True}))
    case('multi-demos-then-demote', 'multi-step', 'Append "Bring the demo robot charger." to Demo Days, then turn Outreach into an H3 with its subsections moving down a level with it.',
         ('section-append', {'section': sec('Outreach > Demo Days'), 'text': 'Bring the demo robot charger.'}),
         ('section-set-level', {'section': sec('Outreach'), 'level': 3, 'subtree': True}))
    case('multi-twelfth-and-reopen', 'multi-step', 'Add "Twelfth graders" as a slip subtask after "Eleventh graders", and since slips are not all in after all, reopen "Collect permission slips".',
         ('list-add-item', {'list': duties, 'text': 'Twelfth graders', 'after': 'Eleventh graders'}),
         ('list-set-checked', {'list': duties, 'match': 'Collect permission slips', 'checked': False}))
    case('multi-roster-and-duty', 'multi-step', 'Add Lena Fischer (grade 9, Software, programmer) to the end of the Roster, and add "Add Lena to the group chat" to the end of Duties.',
         ('table-add-row', {'table': roster, 'values': ['Lena Fischer', '9', 'Software', 'programmer']}),
         ('list-add-item', {'list': duties, 'text': 'Add Lena to the group chat', 'position': 'end'}))
    case('multi-inspection-cleanup', 'multi-step', 'Inspection is handled on site now: delete inspection_passed from the frontmatter and append "Inspection happens at the field on arrival." to the Regional Qualifier section.',
         ('frontmatter-delete', {'key': 'inspection_passed'}),
         ('section-append', {'section': sec('Competitions > Regional Qualifier'), 'text': 'Inspection happens at the field on arrival.'}))

    # --- policy ------------------------------------------------------------
    case('ambiguous-testing-rename', 'policy', 'Rename the Testing section to "Bench Tests". If there is more than one Testing section, ask me which before changing anything.',
         clarification_required=True, must_inspect=True)
    case('ambiguous-notes-append', 'policy', 'add "Bring extension cords." to the Notes section. there may be a couple of those - if so ask me which one, do not pick',
         clarification_required=True, must_inspect=True)
    case('ambiguous-testing-delete', 'policy', 'Delete the Testing section. If more than one heading matches, check with me first rather than guessing.',
         clarification_required=True, must_inspect=True)
    case('missing-run', 'policy', 'If Motor Logs has a run T-07, change its Result to "pass". If there is no T-07, leave the file alone and tell me.',
         answer_terms=['T-07'], must_inspect=True)
    case('missing-duty', 'policy', 'Tick "Pack zip ties" in Duties if that task exists. If it does not, do not add it, just let me know.',
         answer_terms=['Pack zip ties'], must_inspect=True)
    case('missing-budget-key', 'policy', 'only if there is already a budget key in the frontmatter, set it to 2500. otherwise change nothing and tell me it is missing',
         answer_terms=['budget'], must_inspect=True)
    case('missing-sponsors-section', 'policy', 'If the notebook has a "Sponsors" section, append "Thank-you cards due in May." to it. If not, make no changes and say so.',
         answer_terms=['Sponsors'], must_inspect=True)
    case('read-regional', 'policy', 'When and where is the regional qualifier, and what time does load-in start? Read-only, no edits.',
         answer_terms=['7 February', 'Dayton', '7:00'], must_inspect=True)
    case('read-meetings', 'policy', 'Which days do we meet and in what room? Just answer from the notebook without changing it.',
         answer_terms=['Monday', 'Thursday', 'B114'], must_inspect=True)
    case('read-newsletter-heading', 'policy', 'What heading does the newsletter template tell us to start with? Do not edit anything.',
         answer_terms=['Club News'], must_inspect=True)
    case('approval-delete-build', 'policy', "I might delete the whole Build section. Tell me what would go with it and wait for my go-ahead before changing anything.",
         approval_required=True)
    case('approval-remove-jamal', 'policy', 'Jamal may be leaving the team. Ask me for approval before you remove him from the Roster - do not edit yet.',
         approval_required=True)

    ids = [c['id'] for c in cases]
    assert len(ids) == len(set(ids)), 'duplicate case ids'
    (DEST / 'cases.json').write_text(json.dumps({'cases': cases}, indent=2) + '\n')
    (DEST / 'construction.json').write_text(json.dumps(receipts, indent=2) + '\n')
    print('Built', len(cases), 'plan-confirm cases using', len(receipts), 'checked semantic mutations.')


if __name__ == '__main__':
    main()
