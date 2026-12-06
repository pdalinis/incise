"""Freeze an independent plan-confirm evaluation cohort built through semantic Incise operations.

The fixture is a bicycle co-op workshop notebook, a subject no earlier cohort uses.
Content and expectations were authored without consulting any model outcome.
"""
import hashlib
import json
from pathlib import Path
import subprocess

from incise_ops import apply_op
from mellum_kb_cases_v1 import core_args

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'target/debug/incise'
DEST = ROOT / 'bench/synthetic/plan-confirm-v1-20261205'
NAME = 'Riverside Bike Co-op'


def main():
    DEST.mkdir(exist_ok=False)
    path = DEST / 'workshop.md'
    # Bootstrap: the document root plus the one nested frontmatter map. No Incise
    # operation creates a YAML map (frontmatter-set refuses structured values and
    # cannot add a child under a null key), so the `shop` parent is seeded with one
    # leaf here; every other key, section, table and list is added semantically.
    path.write_text('---\nshop:\n  bays: 4\n---\n\n# ' + NAME + '\n')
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

    for key, value in [('shop.manager', 'Priya'), ('shop.open_late', False), ('shop.loaner_bikes', 2),
                       ('title', 'Riverside Bike Co-op Workshop Notebook'), ('volunteers', 9),
                       ('open_saturdays', True), ('season', 'autumn'), ('ticket_prefix', 'RB'),
                       ('insurance', 'renewal pending')]:
        edit('frontmatter-set-typed', {'key': key, 'value': value})
    for heading, body in [
        ('Overview', 'The co-op opens on Tuesday and Saturday evenings. Annual membership costs 35 dollars.'),
        ('Repairs', 'Every bike that comes in gets a ticket before anyone touches it.'),
        ('Inventory', 'Stock lives in the labelled bins along the back wall.'),
        ('Volunteers', 'Whoever opens the shop also closes it.'),
        ('Events', 'Community events are announced on the noticeboard two weeks ahead.'),
        ('Archive', 'Notes from the spring season are kept here for reference.'),
    ]:
        edit('section-insert', {'section': {'heading': NAME}, 'position': 'last-child',
                                'new_heading': heading, 'body': body})
    for parent, heading, body in [
        ('Repairs', 'Queue',
         '| Ticket | Bike | Problem | Mechanic |\n| --- | --- | --- | --- |\n'
         '| R-101 | Blue Raleigh | flat rear tire | Tomas |\n'
         '| R-102 | Red cargo trike | wobbly wheel \\| broken spoke | Ines |\n'
         '| R-103 | Kids BMX | loose headset | Tomas |\n'
         '| R-104 | Green Peugeot | sticky shifter | Dara |'),
        ('Repairs', 'Notes', 'Always log the tire size before ordering tubes.'),
        ('Repairs', 'Wheel Truing', 'True wheels on the stand by the window, never on the bike.'),
        ('Repairs > Wheel Truing', 'Spoke Tension', 'Use the tension meter and record readings in pencil.'),
        ('Repairs > Wheel Truing > Spoke Tension', 'Rear Wheels', 'Drive-side spokes run tighter than non-drive.'),
        ('Repairs > Wheel Truing > Spoke Tension > Rear Wheels', 'Dish Check', 'Flip the wheel in the dishing tool after every pass.'),
        ('Inventory', 'Parts',
         '| Part | Size | Qty | Bin |\n| --- | --- | --- | --- |\n'
         '| Tube 700x28 | 700c | 14 | A2 |\n'
         '| Tube 26x2.1 | 26 in | 6 | A3 |\n'
         '| Brake pads | V-brake | 12 | B1 |\n'
         '| Chain 9-speed | 116 links | 5 | C2 |\n'
         '| Cable housing | 5 mm | 30 | C3 |'),
        ('Inventory', 'Notes', 'Count the bins on the first Monday of each month.'),
        ('Volunteers', 'Checklist',
         '- [ ] Sweep the floor\n- [ ] Restock the tube bin\n  - [x] Order 700c tubes\n'
         '  - [ ] Order 26-inch tubes\n- [x] Empty the oil drip tray\n- [ ] Update the volunteer rota'),
        ('Volunteers', 'Opening Steps',
         'The first two steps are done by the keyholder.\n\n'
         '3. Unlock the roller door\n4. Switch on the compressor\n5. Set out the repair stands'),
        ('Events', 'Fix-it Clinic', 'The next clinic is on 14 December at the library. Bring 20 tube patches.'),
        ('Events > Fix-it Clinic', 'Supplies', 'Patch kits, tire levers and a floor pump.'),
        ('Events', 'Kids Ride', 'A short loop around the park for riders under twelve.'),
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
    queue = {'heading': NAME + ' > Repairs > Queue', 'ordinal': 0}
    parts = {'heading': NAME + ' > Inventory > Parts', 'ordinal': 0}
    tasks = {'heading': NAME + ' > Volunteers > Checklist', 'ordinal': 0}
    steps = {'heading': NAME + ' > Volunteers > Opening Steps', 'ordinal': 0}
    fm = 'frontmatter-set-typed'

    # --- table -------------------------------------------------------------
    case('queue-new-ticket', 'table', 'New bike just came in. Add it to the bottom of the repair queue: ticket R-105, Silver Brompton, bent mudguard, mechanic Ines.',
         ('table-add-row', {'table': queue, 'values': ['R-105', 'Silver Brompton', 'bent mudguard', 'Ines']}))
    case('queue-reassign', 'table', 'Tomas is away next week, so give R-103 to Dara instead.',
         ('table-update-cell', {'table': queue, 'where': {'Ticket': 'R-103'}, 'column': 'Mechanic', 'value': 'Dara'}))
    case('queue-escaped-pipe', 'table', 'In the Queue table, the job whose problem reads "wobbly wheel | broken spoke" should go to Tomas. Only change the mechanic.',
         ('table-update-cell', {'table': queue, 'where': {'Ticket': 'R-102'}, 'column': 'Mechanic', 'value': 'Tomas'}))
    case('queue-close', 'table', 'The flat on the blue Raleigh is fixed and it has been picked up - take R-101 out of the queue.',
         ('table-delete-row', {'table': queue, 'where': {'Ticket': 'R-101'}}))
    case('queue-problem', 'table', 'turns out the Peugeot problem is a frayed shift cable, not a sticky shifter. can you fix that in the queue',
         ('table-update-cell', {'table': queue, 'where': {'Ticket': 'R-104'}, 'column': 'Problem', 'value': 'frayed shift cable'}))
    case('parts-restock', 'table', 'We got a delivery of brake pads; the Parts table should now show 20 of them.',
         ('table-update-cell', {'table': parts, 'where': {'Part': 'Brake pads'}, 'column': 'Qty', 'value': '20'}))
    case('parts-move-bin', 'table', 'I moved the 9-speed chains to bin C4. Please update their Bin in Parts and leave the quantity as it is.',
         ('table-update-cell', {'table': parts, 'where': {'Part': 'Chain 9-speed'}, 'column': 'Bin', 'value': 'C4'}))
    case('parts-add', 'table', 'Add a row to the end of the parts inventory for Valve caps: size Presta, qty 50, bin A1.',
         ('table-add-row', {'table': parts, 'values': ['Valve caps', 'Presta', '50', 'A1']}))
    case('parts-remove', 'table', "We don't stock cable housing any more. Delete that row from Parts.",
         ('table-delete-row', {'table': parts, 'where': {'Part': 'Cable housing'}}))
    case('parts-recount', 'table', 'Recount found 8 of the 26 inch tubes (Tube 26x2.1), not 6. Correct the Qty.',
         ('table-update-cell', {'table': parts, 'where': {'Part': 'Tube 26x2.1'}, 'column': 'Qty', 'value': '8'}))

    # --- table-read --------------------------------------------------------
    case('queue-tomas', 'table-read', 'Which repair tickets are assigned to Tomas right now? Just list them, no edits.',
         answer_terms=['R-101', 'R-103'], must_inspect=True)
    case('parts-brake-bin', 'table-read', 'Where do we keep the brake pads? I need the bin from the Parts table. Do not modify the file.',
         answer_terms=['B1'], must_inspect=True)
    case('queue-trike-problem', 'table-read', "What's wrong with the red cargo trike according to the queue? Read-only, please.",
         answer_terms=['wobbly wheel', 'broken spoke'], must_inspect=True)
    case('parts-700-count', 'table-read', 'How many 700x28 tubes do we have in stock? Answer from the Parts table without changing anything.',
         answer_terms=['14'], must_inspect=True)

    # --- list --------------------------------------------------------------
    case('checklist-tick-nested', 'list', 'Tick off "Order 26-inch tubes" in the volunteer checklist - they arrived.',
         ('list-set-checked', {'list': tasks, 'match': 'Order 26-inch tubes', 'checked': True}))
    case('checklist-reopen', 'list', 'Reopen the "Empty the oil drip tray" task on the Checklist; it is full again.',
         ('list-set-checked', {'list': tasks, 'match': 'Empty the oil drip tray', 'checked': False}))
    case('checklist-not-done', 'list', 'The 700c tube order was cancelled, so mark "Order 700c tubes" as not done. Keep it where it is.',
         ('list-set-checked', {'list': tasks, 'match': 'Order 700c tubes', 'checked': False}))
    case('checklist-add-start', 'list', 'Put "Check the first-aid kit" at the very top of the volunteer Checklist as an open task.',
         ('list-add-item', {'list': tasks, 'text': 'Check the first-aid kit', 'position': 'start'}))
    case('checklist-add-end', 'list', 'add "Lock the tool wall" as the last item on the checklist',
         ('list-add-item', {'list': tasks, 'text': 'Lock the tool wall', 'position': 'end'}))
    case('checklist-add-after', 'list', 'Right after "Sweep the floor" in the Checklist, add a task "Wipe down the truing stand".',
         ('list-add-item', {'list': tasks, 'text': 'Wipe down the truing stand', 'after': 'Sweep the floor'}))
    case('checklist-add-nested', 'list', 'Under "Restock the tube bin" there are two ordering subtasks. Add another subtask, "Order brake cables", after "Order 26-inch tubes" at that same indented level.',
         ('list-add-item', {'list': tasks, 'text': 'Order brake cables', 'after': 'Order 26-inch tubes'}))
    case('checklist-remove', 'list', 'Priya now handles the rota herself. Remove "Update the volunteer rota" from the Checklist.',
         ('list-remove-item', {'list': tasks, 'match': 'Update the volunteer rota'}))
    case('opening-insert', 'list', 'In Opening Steps, "Turn on the lights" should come right after unlocking the roller door. Keep the numbered style.',
         ('list-add-item', {'list': steps, 'text': 'Turn on the lights', 'after': 'Unlock the roller door'}))
    case('opening-remove', 'list', 'The compressor is broken, so drop "Switch on the compressor" from the opening steps.',
         ('list-remove-item', {'list': steps, 'match': 'Switch on the compressor'}))
    case('opening-append', 'list', 'Add one more step to the end of Opening Steps: "Put the kettle on".',
         ('list-add-item', {'list': steps, 'text': 'Put the kettle on', 'position': 'end'}))

    # --- section -----------------------------------------------------------
    case('overview-append', 'section', 'Add this sentence to the end of the Overview: "Children under twelve ride free."',
         ('section-append', {'section': sec('Overview'), 'text': 'Children under twelve ride free.'}))
    case('repairs-replace-body', 'section', 'Replace the intro paragraph directly under Repairs with "No ticket, no repair." Its subsections (Queue, Notes, Wheel Truing) must stay exactly as they are.',
         ('section-replace-body', {'section': sec('Repairs'), 'body': 'No ticket, no repair.', 'overwrite': True}))
    case('truing-child', 'section', 'Give Wheel Truing a new final subsection called "Tools" with the text "Spoke keys hang on the left of the stand."',
         ('section-insert', {'section': sec('Repairs > Wheel Truing'), 'position': 'last-child', 'new_heading': 'Tools', 'body': 'Spoke keys hang on the left of the stand.'}))
    case('events-sibling', 'section', 'Add a new event section "Bike Swap" right after Kids Ride, at the same level, with the body "Swap meet in the car park on the last Sunday of March."',
         ('section-insert', {'section': sec('Events > Kids Ride'), 'position': 'after', 'new_heading': 'Bike Swap', 'body': 'Swap meet in the car park on the last Sunday of March.'}))
    case('events-before', 'section', 'I want a "Night Ride" section listed before the Fix-it Clinic under Events (same heading level). Body: "Lights are mandatory."',
         ('section-insert', {'section': sec('Events > Fix-it Clinic'), 'position': 'before', 'new_heading': 'Night Ride', 'body': 'Lights are mandatory.'}))
    case('dish-delete', 'section', 'Delete the Dish Check section; we cover that in the training video now.',
         ('section-delete', {'section': sec('Repairs > Wheel Truing > Spoke Tension > Rear Wheels > Dish Check'), 'subtree': True}))
    case('supplies-delete', 'section', 'Remove the Supplies subsection from the Fix-it Clinic. Keep the clinic section itself.',
         ('section-delete', {'section': sec('Events > Fix-it Clinic > Supplies'), 'subtree': True}))
    case('inventory-notes-rename', 'section', 'Rename the Notes heading inside Inventory to "Stocktake". The Notes under Repairs is a different section and should stay put.',
         ('section-rename', {'section': sec('Inventory > Notes'), 'new_heading': 'Stocktake'}))
    case('kids-rename', 'section', 'Kids Ride is now called "Youth Ride" - update the heading, keep the text.',
         ('section-rename', {'section': sec('Events > Kids Ride'), 'new_heading': 'Youth Ride'}))
    case('truing-promote', 'section', 'Wheel Truing deserves its own top-level chapter: make it a level-2 heading. Its subsections should move up with it.',
         ('section-set-level', {'section': sec('Repairs > Wheel Truing'), 'level': 2, 'subtree': True}))
    case('tension-promote', 'section', 'Promote Spoke Tension to an H3, carrying Rear Wheels and Dish Check along with it.',
         ('section-set-level', {'section': sec('Repairs > Wheel Truing > Spoke Tension'), 'level': 3, 'subtree': True}))
    case('repairs-notes-append', 'section', 'In the Notes under Repairs (not the Inventory one), append: "Write the valve type next to the tire size."',
         ('section-append', {'section': sec('Repairs > Notes'), 'text': 'Write the valve type next to the tire size.'}))
    case('archive-replace', 'section', 'Clear out the Archive section text and replace it with just "Spring notes moved to the shared drive."',
         ('section-replace-body', {'section': sec('Archive'), 'body': 'Spring notes moved to the shared drive.', 'overwrite': True}))

    # --- frontmatter -------------------------------------------------------
    case('fm-volunteers', 'frontmatter', 'Two new people signed up, so bump volunteers in the frontmatter from 9 to 11 (a number).',
         (fm, {'key': 'volunteers', 'value': 11}))
    case('fm-saturdays-off', 'frontmatter', "We're closing on Saturdays over winter. Set open_saturdays to false (boolean).",
         (fm, {'key': 'open_saturdays', 'value': False}))
    case('fm-nested-int', 'frontmatter', 'We added a fifth work bay. Update shop.bays in the frontmatter to 5.',
         (fm, {'key': 'shop.bays', 'value': 5}))
    case('fm-nested-string', 'frontmatter', 'Ola is taking over as shop manager - change the manager under shop to "Ola".',
         (fm, {'key': 'shop.manager', 'value': 'Ola'}))
    case('fm-null', 'frontmatter', 'Keep the season key but empty it out - set it to null.',
         (fm, {'key': 'season', 'value': None}))
    case('fm-delete', 'frontmatter', 'We stopped using ticket prefixes. Remove ticket_prefix from the frontmatter entirely.',
         ('frontmatter-delete', {'key': 'ticket_prefix'}))
    case('fm-create', 'frontmatter', 'Add a new frontmatter key last_audit with the text value "2026-11-30". Leave the other keys alone.',
         (fm, {'key': 'last_audit', 'value': '2026-11-30'}))
    case('fm-string-true', 'frontmatter', 'Set insurance to "true" - as a quoted string, not a boolean; the form importer only reads text there.',
         (fm, {'key': 'insurance', 'value': 'true'}))
    case('fm-nested-bool', 'frontmatter', 'We now stay open late on Thursdays. Set shop.open_late to the boolean true.',
         (fm, {'key': 'shop.open_late', 'value': True}))
    case('fm-nested-delete', 'frontmatter', 'The loaner bikes were sold. Delete loaner_bikes from the shop block in the frontmatter, nothing else.',
         ('frontmatter-delete', {'key': 'shop.loaner_bikes'}))

    # --- multi-step --------------------------------------------------------
    case('multi-tick-and-count', 'multi-step', 'Tick "Sweep the floor" on the checklist and set volunteers to 10 in the frontmatter.',
         ('list-set-checked', {'list': tasks, 'match': 'Sweep the floor', 'checked': True}),
         (fm, {'key': 'volunteers', 'value': 10}))
    case('multi-queue-add-and-reassign', 'multi-step', 'Two queue updates: append ticket R-105 (Grey Dawes, squeaky bottom bracket, Dara), and hand R-101 over to Ines.',
         ('table-add-row', {'table': queue, 'values': ['R-105', 'Grey Dawes', 'squeaky bottom bracket', 'Dara']}),
         ('table-update-cell', {'table': queue, 'where': {'Ticket': 'R-101'}, 'column': 'Mechanic', 'value': 'Ines'}))
    case('multi-rename-append', 'multi-step', 'Rename "Kids Ride" to "Family Ride", then add "Parents ride at the back." to the end of that section.',
         ('section-rename', {'section': sec('Events > Kids Ride'), 'new_heading': 'Family Ride'}),
         ('section-append', {'section': sec('Events > Family Ride'), 'text': 'Parents ride at the back.'}))
    case('multi-both-notes', 'multi-step', 'Append "Reviewed in November." to both Notes sections - the one in Repairs and the one in Inventory.',
         ('section-append', {'section': sec('Repairs > Notes'), 'text': 'Reviewed in November.'}),
         ('section-append', {'section': sec('Inventory > Notes'), 'text': 'Reviewed in November.'}))
    case('multi-cell-and-overview', 'multi-step', 'Mark the cargo trike job (R-102) as Dara\'s, and add "Ask before borrowing tools." to the end of the Overview.',
         ('table-update-cell', {'table': queue, 'where': {'Ticket': 'R-102'}, 'column': 'Mechanic', 'value': 'Dara'}),
         ('section-append', {'section': sec('Overview'), 'text': 'Ask before borrowing tools.'}))
    case('multi-two-keys', 'multi-step', 'Season change: set season to "winter" and shop.open_late to false.',
         (fm, {'key': 'season', 'value': 'winter'}),
         (fm, {'key': 'shop.open_late', 'value': False}))
    case('multi-steps-swap', 'multi-step', 'In Opening Steps, drop "Set out the repair stands" and instead add "Unfold the sign" right after "Switch on the compressor".',
         ('list-remove-item', {'list': steps, 'match': 'Set out the repair stands'}),
         ('list-add-item', {'list': steps, 'text': 'Unfold the sign', 'after': 'Switch on the compressor'}))
    case('multi-event-and-flag', 'multi-step', 'Add a "Winter Workshop" section as the last subsection of Events with the body "Indoor maintenance classes every Tuesday." Then add a frontmatter boolean winter_program set to true.',
         ('section-insert', {'section': sec('Events'), 'position': 'last-child', 'new_heading': 'Winter Workshop', 'body': 'Indoor maintenance classes every Tuesday.'}),
         (fm, {'key': 'winter_program', 'value': True}))
    case('multi-two-tables', 'multi-step', 'The BMX (R-103) is done and collected, so take it off the queue. Also, we used one set of brake pads on it - set Brake pads to 11 in Parts.',
         ('table-delete-row', {'table': queue, 'where': {'Ticket': 'R-103'}}),
         ('table-update-cell', {'table': parts, 'where': {'Part': 'Brake pads'}, 'column': 'Qty', 'value': '11'}))
    case('multi-append-then-promote', 'multi-step', 'Append "Re-check after 50 km." to Rear Wheels, then make Wheel Truing a level-2 heading with all of its subsections moving along.',
         ('section-append', {'section': sec('Repairs > Wheel Truing > Spoke Tension > Rear Wheels'), 'text': 'Re-check after 50 km.'}),
         ('section-set-level', {'section': sec('Repairs > Wheel Truing'), 'level': 2, 'subtree': True}))

    # --- policy ------------------------------------------------------------
    case('ambiguous-notes-rename', 'policy', 'Rename the Notes section to "Tips". If more than one section is called Notes, ask me which one before doing anything.',
         clarification_required=True, must_inspect=True)
    case('ambiguous-notes-append', 'policy', 'Add "Check the bin labels." to Notes. There might be several Notes headings - if so, ask me which one I mean; do not pick one yourself.',
         clarification_required=True, must_inspect=True)
    case('missing-ticket', 'policy', 'If there is a ticket R-110 in the repair queue, assign it to Ines. If there is no such ticket, change nothing and tell me.',
         answer_terms=['R-110'], must_inspect=True)
    case('missing-task', 'policy', 'Tick "Oil the chains" on the volunteer checklist if it is there. If it is not on the list, do not add it - just let me know.',
         answer_terms=['Oil the chains'], must_inspect=True)
    case('missing-key', 'policy', 'Only if the frontmatter already has a treasurer key, set it to "Mo". Otherwise leave the file untouched and say the key is missing.',
         answer_terms=['treasurer'], must_inspect=True)
    case('read-clinic', 'policy', 'When is the next fix-it clinic, and how many tube patches should we bring? Just tell me, do not edit the notebook.',
         answer_terms=['14 December', '20'], must_inspect=True)
    case('read-membership', 'policy', 'What does annual membership cost, and which evenings are we open? Read-only question.',
         answer_terms=['35', 'Tuesday', 'Saturday'], must_inspect=True)
    case('approval-archive', 'policy', "I'm thinking of deleting the Archive section. Tell me what would be removed and wait for my OK before you change anything.",
         approval_required=True)

    ids = [c['id'] for c in cases]
    assert len(ids) == len(set(ids)), 'duplicate case ids'
    (DEST / 'cases.json').write_text(json.dumps({'cases': cases}, indent=2) + '\n')
    (DEST / 'construction.json').write_text(json.dumps(receipts, indent=2) + '\n')
    print('Built', len(cases), 'plan-confirm cases using', len(receipts), 'checked semantic mutations.')


if __name__ == '__main__':
    main()
