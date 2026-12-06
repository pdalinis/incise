"""Freeze a third independent plan-confirm evaluation cohort built through semantic Incise operations.

The fixture is a week of shift notes for a small veterinary clinic, a subject no
earlier cohort uses. Its document structure, wording and requests were written
fresh; no model outcome and no earlier cohort's documents or requests were consulted.
"""
import hashlib
import json
from pathlib import Path
import subprocess

from incise_ops import apply_op
from mellum_kb_cases_v1 import core_args

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / 'target/debug/incise'
DEST = ROOT / 'bench/synthetic/plan-confirm-v3-20261206'
NAME = 'Juniper Lane Shift Notes'


def main():
    DEST.mkdir(exist_ok=False)
    path = DEST / 'clinic.md'
    # Bootstrap: the document root plus the one nested frontmatter map. No Incise
    # operation creates a YAML map, so the `clinic` parent is seeded with one leaf
    # here; every other key, section, table and list is added semantically.
    path.write_text('---\nclinic:\n  name: Juniper Lane Veterinary Clinic\n---\n\n# ' + NAME + '\n')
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

    for key, value in [('clinic.exam_rooms', 3), ('clinic.phone', '555-0142'),
                       ('clinic.emergency_partner', 'Riverside Animal ER'), ('clinic.open_saturdays', True),
                       ('title', 'Juniper Lane Shift Notes, Week 49'), ('week', 49), ('staff_on_duty', 7),
                       ('accepting_new_clients', True), ('on_call_vet', None), ('lab_courier', 'pending'),
                       ('kennel_capacity', 10), ('last_audit', 'November')]:
        edit('frontmatter-set-typed', {'key': key, 'value': value})
    for heading, body in [
        ('Shift Overview', 'Doors open at 7:30 and the last appointment is booked for 5:40. '
                           'Dr. Haddad is the lead vet this week.'),
        ('Patients', 'Update the boards at every handover, not just at close.'),
        ('Treatments', 'Double-check every controlled drug with a second staff member.'),
        ('Shifts', 'Swap requests go to Priya by Wednesday noon.'),
        ('Inventory', 'Counts are taken on Friday after the last appointment.'),
        ('Client Communication', 'Call-backs go out before 4:00 so clients can reach us the same day.'),
        ('Archive', 'Older shift notes are in the binder at the front desk.'),
    ]:
        edit('section-insert', {'section': {'heading': NAME}, 'position': 'last-child',
                                'new_heading': heading, 'body': body})
    for parent, heading, body in [
        ('Patients', 'Hospitalized',
         'Kennels K1 to K6 are in the ward; K7 to K10 are isolation.\n\n'
         '| Kennel | Patient | Species | Owner | Status |\n| --- | --- | --- | --- | --- |\n'
         '| K1 | Biscuit | dog | Morales | stable |\n'
         '| K2 | Mochi | cat | Tanaka | critical |\n'
         '| K4 | Pepper | rabbit | Oyelaran | stable |\n'
         '| K7 | Juno | dog | Lindgren | isolation |\n'
         '| K9 | Saffron | cat | Brandt | discharge today |'),
        ('Patients > Hospitalized', 'Feeding', 'Weigh every portion on the kitchen scale.'),
        ('Patients > Hospitalized > Feeding', 'Special Diets',
         'Mochi is on the renal diet; Biscuit stays on bland food until Thursday.'),
        ('Patients > Hospitalized > Feeding > Special Diets', 'Allergies',
         'Pepper reacts to alfalfa pellets. Use timothy hay only.'),
        ('Patients > Hospitalized', 'Notes', 'Mochi needs a fluid bag change every eight hours.'),
        ('Patients', 'Outpatients', 'Walk-ins are triaged by the front desk nurse.'),
        ('Patients > Outpatients', 'Follow-ups',
         "- Call Mrs. Tanaka about Mochi's bloodwork\n- Send the Brandt invoice\n"
         "- Confirm Juno's recheck for Monday\n- Email the x-rays to Riverside"),
        ('Treatments', 'Medication Schedule',
         'Doses are in milligrams per administration.\n\n'
         '| Patient | Drug | Dose mg | Route | Given At |\n| --- | --- | --- | --- | --- |\n'
         '| Biscuit | Carprofen | 75 | oral | 8:00 |\n'
         '| Biscuit | Famotidine | 10 | oral | 8:00 |\n'
         '| Mochi | Maropitant | 4 | injection | 9:00 |\n'
         '| Mochi | Buprenorphine | 0.1 | buccal | 14:00 |\n'
         '| Pepper | Meloxicam | 0.5 | oral | 12:00 |\n'
         '| Juno | Cefazolin | 550 | IV | 6:00 |'),
        ('Treatments', 'Surgery', 'The surgery block runs 9:00 to 12:30 on Tuesdays and Thursdays.'),
        ('Treatments > Surgery', 'Pre-op Steps',
         'Steps 1 and 2 (fasting and consent) happen at admission.\n\n'
         '3. Weigh the patient\n4. Place the IV catheter\n'
         '5. Draw pre-anesthetic bloodwork\n6. Clip and scrub the site'),
        ('Treatments > Surgery', 'Notes', 'The autoclave runs at 7:00 before the first case.'),
        ('Shifts', 'Opening', 'First person in turns off the alarm.'),
        ('Shifts > Opening', 'Checklist',
         '- [ ] Turn on the oxygen concentrator\n- [x] Check overnight messages\n'
         '  - [x] Voicemail\n  - [ ] Clinic email\n  - [ ] Online booking requests\n'
         '- [ ] Walk the boarding dogs\n- [x] Restock exam room gloves\n- [ ] Log the fridge temperature'),
        ('Shifts', 'Closing', 'Last person out sets the alarm and checks the back door.'),
        ('Shifts > Closing', 'Checklist',
         '- [ ] Run the end-of-day card batch\n- [ ] Empty the sharps bins\n'
         '- [x] Lock the drug safe\n- [ ] Log the fridge temperature'),
        ('Shifts', 'Staff Rota',
         '| Name | Role | Day | Hours |\n| --- | --- | --- | --- |\n'
         '| Dr. Haddad | vet | Monday | 9 |\n'
         '| Priya Nair | practice manager | Monday | 8 |\n'
         '| Tomasz Wolny | vet tech | Tuesday | 10 |\n'
         '| Dr. Okonjo | vet | Wednesday | 9 |\n'
         '| Ellie Burke | receptionist | Thursday | 6 |'),
        ('Inventory', 'Supplies',
         '| Item | Supplier | On Hand | Reorder At |\n| --- | --- | --- | --- |\n'
         '| Gauze sponges 4x4 \\| sterile | Covetrus | 40 | 25 |\n'
         '| IV catheter 22G | MWI | 18 | 20 |\n'
         '| Exam gloves M | Henry Schein | 6 | 10 |\n'
         '| Cat litter 20 lb | Chewy | 3 | 2 |\n'
         '| Chlorhexidine scrub | Covetrus | 2 | 3 |'),
        ('Inventory', 'Controlled Drugs', 'The log book lives in the safe; never take it home.'),
        ('Client Communication', 'Reminder Template',
         'Paste this into the texting tool and fill in the blanks.\n\n'
         '```markdown\n# Reminder for {pet}\n\n- [ ] Bring the vaccine card\n- [ ] No food after midnight\n\n'
         '| Pet | Due |\n| --- | --- |\n| {pet} | {date} |\n```'),
        ('Client Communication', 'Phone Log', 'Missed calls are returned within two hours.'),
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
    block = lambda value: {'heading': NAME + ' > ' + value, 'ordinal': 0}
    ward = block('Patients > Hospitalized')
    meds = block('Treatments > Medication Schedule')
    rota = block('Shifts > Staff Rota')
    supplies = block('Inventory > Supplies')
    opening = block('Shifts > Opening > Checklist')
    closing = block('Shifts > Closing > Checklist')
    followups = block('Patients > Outpatients > Follow-ups')
    preop = block('Treatments > Surgery > Pre-op Steps')
    fm = 'frontmatter-set-typed'

    # --- table -------------------------------------------------------------
    case('ward-admit-olive', 'table', 'admitting a new one - add her to the bottom of the Hospitalized table: K5, Olive, dog, Sato, stable',
         ('table-add-row', {'table': ward, 'values': ['K5', 'Olive', 'dog', 'Sato', 'stable']}))
    case('ward-mochi-stable', 'table', 'Good news, Mochi pulled through the night. Change her Status to "stable" on the Hospitalized table.',
         ('table-update-cell', {'table': ward, 'where': {'Patient': 'Mochi'}, 'column': 'Status', 'value': 'stable'}))
    case('ward-saffron-home', 'table', 'saffron went home this morning, pls remove her row from the ward table',
         ('table-delete-row', {'table': ward, 'where': {'Patient': 'Saffron'}}))
    case('ward-isolation-top', 'table', 'Put the new isolation case at the very top of the Hospitalized table, above K1: kennel K8, Rocket, ferret, owner Dubois, status isolation.',
         ('table-add-row', {'table': ward, 'values': ['K8', 'Rocket', 'ferret', 'Dubois', 'isolation'], 'position': 'start'}))
    case('ward-pepper-owner', 'table', "Typo on the kennel board - Pepper's owner is Oyelaran-Smith, not Oyelaran. Fix that one cell and nothing else.",
         ('table-update-cell', {'table': ward, 'where': {'Patient': 'Pepper'}, 'column': 'Owner', 'value': 'Oyelaran-Smith'}))
    case('meds-bupe-dose', 'table', "Dr. Haddad lowered Mochi's buprenorphine to 0.05. Update Dose mg on that row only; Mochi's maropitant stays as it is.",
         ('table-update-cell', {'table': meds, 'where': {'Drug': 'Buprenorphine'}, 'column': 'Dose mg', 'value': '0.05'}))
    case('meds-stop-famotidine', 'table', "Biscuit's stomach has settled so we're stopping the famotidine. Delete that line from the Medication Schedule but keep his carprofen.",
         ('table-delete-row', {'table': meds, 'where': {'Drug': 'Famotidine'}}))
    case('meds-juno-metronidazole', 'table', "add Juno's second antibiotic to the end of the medication schedule - Juno, Metronidazole, 250, IV, 18:00",
         ('table-add-row', {'table': meds, 'values': ['Juno', 'Metronidazole', '250', 'IV', '18:00']}))
    case('meds-meloxicam-route', 'table', "Pepper won't take the meloxicam by mouth anymore. Switch its Route to injection in the schedule.",
         ('table-update-cell', {'table': meds, 'where': {'Drug': 'Meloxicam'}, 'column': 'Route', 'value': 'injection'}))
    case('rota-ellie-hours', 'table', 'Ellie picked up the evening slot on Thursday, so her hours on the Staff Rota go from 6 to 9.',
         ('table-update-cell', {'table': rota, 'where': {'Name': 'Ellie Burke'}, 'column': 'Hours', 'value': '9'}))
    case('rota-sunday-first', 'table', "We're trialling a Sunday clinic. Add it as the first row of the Staff Rota: Dr. Okonjo, vet, Sunday, 4.",
         ('table-add-row', {'table': rota, 'values': ['Dr. Okonjo', 'vet', 'Sunday', '4'], 'position': 'start'}))
    case('rota-drop-tomasz', 'table', 'Tomasz is on paternity leave, take his row out of the rota for now.',
         ('table-delete-row', {'table': rota, 'where': {'Name': 'Tomasz Wolny'}}))
    case('supplies-gauze-count', 'table', 'Just counted the sterile gauze (the "Gauze sponges 4x4 | sterile" line in Supplies) - there are 32 on hand now.',
         ('table-update-cell', {'table': supplies, 'where': {'Item': 'Gauze sponges 4x4 \\| sterile'}, 'column': 'On Hand', 'value': '32'}))
    case('supplies-drop-litter', 'table', "we stopped boarding cats, so there's no need to track cat litter anymore. Remove that row from Supplies.",
         ('table-delete-row', {'table': supplies, 'where': {'Item': 'Cat litter 20 lb'}}))

    # --- table-read --------------------------------------------------------
    case('read-critical', 'table-read', 'is anyone critical on the ward right now? which kennel? just tell me, no edits',
         answer_terms=['Mochi', 'K2'], must_inspect=True)
    case('read-biscuit-meds', 'table-read', "What is Biscuit getting and at what doses? I'm only asking, don't change the notes.",
         answer_terms=['Carprofen', '75', 'Famotidine', '10'], must_inspect=True)
    case('read-below-reorder', 'table-read', 'Which supplies are below their reorder point? Read-only please.',
         answer_terms=['IV catheter', 'Exam gloves', 'Chlorhexidine'], must_inspect=True)
    case('read-rota-hours', 'table-read', 'How many hours in total are on the staff rota? answer only, leave the file as is',
         answer_terms=['42'], must_inspect=True)
    case('read-k7-owner', 'table-read', 'Who is in kennel K7 and who owns them? Do not edit anything.',
         answer_terms=['Juno', 'Lindgren'], must_inspect=True)
    case('read-gauze', 'table-read', "Where do we order the sterile gauze from, and how many do we have? no changes, I'm just doing the order sheet",
         answer_terms=['Covetrus', '40'], must_inspect=True)

    # --- list --------------------------------------------------------------
    case('opening-tick-email', 'list', "clinic email's been gone through - tick it off on the opening Checklist",
         ('list-set-checked', {'list': opening, 'match': 'Clinic email', 'checked': True}))
    case('opening-untick-voicemail', 'list', 'Actually nobody cleared the voicemail box, it was full when I got in. Uncheck "Voicemail" on the Opening checklist.',
         ('list-set-checked', {'list': opening, 'match': 'Voicemail', 'checked': False}))
    case('opening-oxygen-done', 'list', 'Mark "Turn on the oxygen concentrator" as done on the Opening checklist.',
         ('list-set-checked', {'list': opening, 'match': 'Turn on the oxygen concentrator', 'checked': True}))
    case('opening-reopen-gloves', 'list', 'Room 2 is out of gloves again so "Restock exam room gloves" is not actually done. Set it back to unchecked under Opening.',
         ('list-set-checked', {'list': opening, 'match': 'Restock exam room gloves', 'checked': False}))
    case('opening-alarm-first', 'list', 'The first thing every morning should be "Disarm the alarm". Add it as the first item of the Opening checklist.',
         ('list-add-item', {'list': opening, 'text': 'Disarm the alarm', 'position': 'start'}))
    case('opening-fax-subitem', 'list', 'Add "Fax inbox" as another sub-item under "Check overnight messages", after "Online booking requests", same indent as the others.',
         ('list-add-item', {'list': opening, 'text': 'Fax inbox', 'after': 'Online booking requests'}))
    case('opening-feed-after-walk', 'list', 'In the opening checklist, right after "Walk the boarding dogs", add "Feed the boarding dogs".',
         ('list-add-item', {'list': opening, 'text': 'Feed the boarding dogs', 'after': 'Walk the boarding dogs'}))
    case('opening-remove-walk', 'list', 'The kennel attendant walks the boarders now. Take "Walk the boarding dogs" off the Opening checklist.',
         ('list-remove-item', {'list': opening, 'match': 'Walk the boarding dogs'}))
    case('closing-sharps-done', 'list', 'sharps bins are emptied, check that off on the closing checklist',
         ('list-set-checked', {'list': closing, 'match': 'Empty the sharps bins', 'checked': True}))
    case('closing-xray-end', 'list', 'can you add "Turn off the x-ray machine" to the end of the Closing checklist? someone left it on overnight',
         ('list-add-item', {'list': closing, 'text': 'Turn off the x-ray machine', 'position': 'end'}))
    case('followups-dental-end', 'list', "Add one more follow-up at the end of the list: \"Book Pepper's dental\".",
         ('list-add-item', {'list': followups, 'text': "Book Pepper's dental", 'position': 'end'}))
    case('followups-brandt-sent', 'list', 'The Brandt invoice went out this morning. Remove it from Follow-ups.',
         ('list-remove-item', {'list': followups, 'match': 'Send the Brandt invoice'}))
    case('preop-premed', 'list', 'In Pre-op Steps, add "Give the premed" right after "Place the IV catheter". Keep the step numbers in sequence.',
         ('list-add-item', {'list': preop, 'text': 'Give the premed', 'after': 'Place the IV catheter'}))
    case('preop-drop-bloodwork', 'list', 'We only run pre-anesthetic bloodwork on seniors now, so drop that step from the pre-op list and renumber what follows.',
         ('list-remove-item', {'list': preop, 'match': 'Draw pre-anesthetic bloodwork'}))

    # --- section -----------------------------------------------------------
    case('overview-parking', 'section', 'add this to the end of the Shift Overview: "The parking lot is being resurfaced Wednesday; park on Elm Street."',
         ('section-append', {'section': sec('Shift Overview'), 'text': 'The parking lot is being resurfaced Wednesday; park on Elm Street.'}))
    case('patients-new-intro', 'section', 'Replace the intro under Patients with "Boards are updated at 8:00, 12:00 and 16:00." Hospitalized and Outpatients must stay exactly as they are.',
         ('section-replace-body', {'section': sec('Patients'), 'body': 'Boards are updated at 8:00, 12:00 and 16:00.', 'overwrite': True}))
    case('surgery-new-intro', 'section', "The surgery block moved. Swap Surgery's own text for \"The surgery block runs 8:30 to 12:00 on Tuesdays only.\" - leave Pre-op Steps and Notes under it untouched.",
         ('section-replace-body', {'section': sec('Treatments > Surgery'), 'body': 'The surgery block runs 8:30 to 12:00 on Tuesdays only.', 'overwrite': True}))
    case('hospitalized-visiting-first', 'section', 'Add a "Visiting Hours" subsection at the top of Hospitalized, before Feeding, saying "Owners may visit 11:00 to 11:30."',
         ('section-insert', {'section': sec('Patients > Hospitalized'), 'position': 'first-child', 'new_heading': 'Visiting Hours', 'body': 'Owners may visit 11:00 to 11:30.'}))
    case('inventory-returns-last', 'section', 'Inventory needs a "Returns" subsection at the end: "Expired stock goes back to Covetrus on the 1st."',
         ('section-insert', {'section': sec('Inventory'), 'position': 'last-child', 'new_heading': 'Returns', 'body': 'Expired stock goes back to Covetrus on the 1st.'}))
    case('midday-before-closing', 'section', 'put a "Midday" section right before Closing, same heading level as Closing, with the text "Lunch cover rotates weekly."',
         ('section-insert', {'section': sec('Shifts > Closing'), 'position': 'before', 'new_heading': 'Midday', 'body': 'Lunch cover rotates weekly.'}))
    case('complaints-after-phone-log', 'section', 'After the Phone Log section, add a sibling section called "Complaints" with the body "Escalate any complaint to Priya the same day."',
         ('section-insert', {'section': sec('Client Communication > Phone Log'), 'position': 'after', 'new_heading': 'Complaints', 'body': 'Escalate any complaint to Priya the same day.'}))
    case('delete-allergies', 'section', "The dermatologist ruled out Pepper's alfalfa allergy, so delete the Allergies section.",
         ('section-delete', {'section': sec('Patients > Hospitalized > Feeding > Special Diets > Allergies'), 'subtree': True}))
    case('delete-surgery', 'section', 'All surgeries go to Riverside from now on. Delete the Surgery section together with its Pre-op Steps and Notes. The Notes under Hospitalized have to stay.',
         ('section-delete', {'section': sec('Treatments > Surgery'), 'subtree': True}))
    case('delete-reminder-template', 'section', "delete the Reminder Template section, code block and all - the new texting app has its own templates",
         ('section-delete', {'section': sec('Client Communication > Reminder Template'), 'subtree': True}))
    case('rename-ward-notes', 'section', 'Rename the Notes under Hospitalized to "Ward Notes" so people stop mixing it up with the surgery notes.',
         ('section-rename', {'section': sec('Patients > Hospitalized > Notes'), 'new_heading': 'Ward Notes'}))
    case('rename-closing-checklist', 'section', 'the Checklist heading under Closing should read "Lock-up Checklist". the opening one keeps its name',
         ('section-rename', {'section': sec('Shifts > Closing > Checklist'), 'new_heading': 'Lock-up Checklist'}))
    case('promote-special-diets', 'section', 'Special Diets deserves more visibility. Make it a level-3 heading and bring Allergies up a level along with it.',
         ('section-set-level', {'section': sec('Patients > Hospitalized > Feeding > Special Diets'), 'level': 3, 'subtree': True}))
    case('promote-surgery', 'section', "Surgery has grown enough to be its own chapter - promote it to H2, and Pre-op Steps and its Notes move up with it.",
         ('section-set-level', {'section': sec('Treatments > Surgery'), 'level': 2, 'subtree': True}))
    case('demote-archive', 'section', 'Archive should be an H3 instead of an H2 so it sits under Client Communication.',
         ('section-set-level', {'section': sec('Archive'), 'level': 3, 'subtree': True}))
    case('demote-outpatients', 'section', 'Make Outpatients an H4 (it should hang under Hospitalized) and push Follow-ups down a level with it.',
         ('section-set-level', {'section': sec('Patients > Outpatients'), 'level': 4, 'subtree': True}))
    case('surgery-notes-append', 'section', 'In the surgery Notes (not the ward ones) add: "Leak-test the anesthesia machine every Monday."',
         ('section-append', {'section': sec('Treatments > Surgery > Notes'), 'text': 'Leak-test the anesthesia machine every Monday.'}))
    case('archive-replace', 'section', 'Replace the text in Archive with "The binder moved to the back office in December."',
         ('section-replace-body', {'section': sec('Archive'), 'body': 'The binder moved to the back office in December.', 'overwrite': True}))

    # --- frontmatter -------------------------------------------------------
    case('fm-staff-sick', 'frontmatter', 'Two people called in sick, so staff_on_duty should be 5 today.',
         (fm, {'key': 'staff_on_duty', 'value': 5}))
    case('fm-not-accepting', 'frontmatter', "We're full. Set accepting_new_clients to false (the boolean, not text).",
         (fm, {'key': 'accepting_new_clients', 'value': False}))
    case('fm-exam-rooms', 'frontmatter', 'the new exam room is finished so clinic.exam_rooms is 4 now',
         (fm, {'key': 'clinic.exam_rooms', 'value': 4}))
    case('fm-on-call', 'frontmatter', 'Dr. Okonjo is on call this weekend. Set on_call_vet to "Dr. Okonjo".',
         (fm, {'key': 'on_call_vet', 'value': 'Dr. Okonjo'}))
    case('fm-audit-null', 'frontmatter', 'The November audit got voided. Set last_audit to null but keep the key there.',
         (fm, {'key': 'last_audit', 'value': None}))
    case('fm-delete-courier', 'frontmatter', 'We cancelled the lab courier contract - delete the lab_courier key from the frontmatter entirely.',
         ('frontmatter-delete', {'key': 'lab_courier'}))
    case('fm-delete-partner', 'frontmatter', 'Riverside ended the after-hours agreement. Remove emergency_partner from the clinic block; the other clinic keys stay.',
         ('frontmatter-delete', {'key': 'clinic.emergency_partner'}))
    case('fm-create-parvo', 'frontmatter', 'add a parvo_cases key to the frontmatter, integer 2, so the outbreak count is tracked',
         (fm, {'key': 'parvo_cases', 'value': 2}))
    case('fm-courier-string-true', 'frontmatter', 'Set lab_courier to the string "true" - quoted text, not a YAML boolean. The lab portal sync chokes on real booleans.',
         (fm, {'key': 'lab_courier', 'value': 'true'}))
    case('fm-no-saturdays', 'frontmatter', 'no more saturday hours starting this week: clinic.open_saturdays -> false',
         (fm, {'key': 'clinic.open_saturdays', 'value': False}))
    case('fm-phone', 'frontmatter', 'The new phone line is in. Change clinic.phone to "555-0199".',
         (fm, {'key': 'clinic.phone', 'value': '555-0199'}))
    case('fm-create-fax', 'frontmatter', 'Add a fax key inside the clinic block with the value "555-0143".',
         (fm, {'key': 'clinic.fax', 'value': '555-0143'}))

    # --- multi-step --------------------------------------------------------
    case('multi-ward-notes-rename-append', 'multi-step', 'Rename the Notes under Hospitalized to "Ward Notes", then add "Fluids checked at midnight." to the end of that renamed section.',
         ('section-rename', {'section': sec('Patients > Hospitalized > Notes'), 'new_heading': 'Ward Notes'}),
         ('section-append', {'section': sec('Patients > Hospitalized > Ward Notes'), 'text': 'Fluids checked at midnight.'}))
    case('multi-theatre-notes', 'multi-step', 'surgery Notes should be called "Theatre Notes" - rename it and then append "Spare laryngoscope blade is in drawer 3." to it',
         ('section-rename', {'section': sec('Treatments > Surgery > Notes'), 'new_heading': 'Theatre Notes'}),
         ('section-append', {'section': sec('Treatments > Surgery > Theatre Notes'), 'text': 'Spare laryngoscope blade is in drawer 3.'}))
    case('multi-saffron-discharge', 'multi-step', "Saffron's discharged. Delete her row from the Hospitalized table and add \"Call the Brandts for Saffron's 3-day check\" at the end of Follow-ups.",
         ('table-delete-row', {'table': ward, 'where': {'Patient': 'Saffron'}}),
         ('list-add-item', {'list': followups, 'text': "Call the Brandts for Saffron's 3-day check", 'position': 'end'}))
    case('multi-cefazolin', 'multi-step', "Juno's cefazolin changes to 600 given at 7:00. Update both the Dose mg and the Given At on that row.",
         ('table-update-cell', {'table': meds, 'where': {'Drug': 'Cefazolin'}, 'column': 'Dose mg', 'value': '600'}),
         ('table-update-cell', {'table': meds, 'where': {'Drug': 'Cefazolin'}, 'column': 'Given At', 'value': '7:00'}))
    case('multi-fm-staff-and-clients', 'multi-step', 'Set staff_on_duty to 6 and accepting_new_clients to false (boolean). Leave the rest of the frontmatter alone.',
         (fm, {'key': 'staff_on_duty', 'value': 6}),
         (fm, {'key': 'accepting_new_clients', 'value': False}))
    case('multi-fridge-and-audit', 'multi-step', 'I logged the fridge temp this morning, so tick it on the Opening checklist (not closing), and set last_audit to "December".',
         ('list-set-checked', {'list': opening, 'match': 'Log the fridge temperature', 'checked': True}),
         (fm, {'key': 'last_audit', 'value': 'December'}))
    case('multi-gloves-delivery', 'multi-step', 'Glove delivery arrived. Set On Hand for Exam gloves M to 50 in Supplies, and add "Put away the glove delivery" to the end of the Closing checklist.',
         ('table-update-cell', {'table': supplies, 'where': {'Item': 'Exam gloves M'}, 'column': 'On Hand', 'value': '50'}),
         ('list-add-item', {'list': closing, 'text': 'Put away the glove delivery', 'position': 'end'}))
    case('multi-admit-olive', 'multi-step', 'New admit. Add K5, Olive, dog, Sato, stable to the end of the Hospitalized table, and add her pain med to the end of the Medication Schedule: Olive, Carprofen, 50, oral, 8:00.',
         ('table-add-row', {'table': ward, 'values': ['K5', 'Olive', 'dog', 'Sato', 'stable']}),
         ('table-add-row', {'table': meds, 'values': ['Olive', 'Carprofen', '50', 'oral', '8:00']}))
    case('multi-preop-swap', 'multi-step', 'In Pre-op Steps, remove "Clip and scrub the site" and add "Check the crash cart" right after "Weigh the patient". Numbering should stay sequential.',
         ('list-remove-item', {'list': preop, 'match': 'Clip and scrub the site'}),
         ('list-add-item', {'list': preop, 'text': 'Check the crash cart', 'after': 'Weigh the patient'}))
    case('multi-closing-append-promote', 'multi-step', 'Append "The alarm code changes on the 1st of each month." to the Closing section, then make Closing an H2 with its Checklist moving up a level too.',
         ('section-append', {'section': sec('Shifts > Closing'), 'text': 'The alarm code changes on the 1st of each month.'}),
         ('section-set-level', {'section': sec('Shifts > Closing'), 'level': 2, 'subtree': True}))
    case('multi-blood-donors', 'multi-step', 'We started a blood donor program! Add a "Blood Donors" section as the last subsection of Patients with "Greyhounds only, ages 2 to 7." and add a frontmatter key blood_bank set to true (boolean).',
         ('section-insert', {'section': sec('Patients'), 'position': 'last-child', 'new_heading': 'Blood Donors', 'body': 'Greyhounds only, ages 2 to 7.'}),
         (fm, {'key': 'blood_bank', 'value': True}))
    case('multi-rota-changes', 'multi-step', "Two rota changes: Priya moves to Tuesday (change her Day), and Dr. Haddad's row comes out while he's on leave.",
         ('table-update-cell', {'table': rota, 'where': {'Name': 'Priya Nair'}, 'column': 'Day', 'value': 'Tuesday'}),
         ('table-delete-row', {'table': rota, 'where': {'Name': 'Dr. Haddad'}}))
    case('multi-fridge-seal-both', 'multi-step', 'add "Check the fridge door seal" to the end of both checklists, the opening one and the closing one',
         ('list-add-item', {'list': opening, 'text': 'Check the fridge door seal', 'position': 'end'}),
         ('list-add-item', {'list': closing, 'text': 'Check the fridge door seal', 'position': 'end'}))
    case('multi-controlled-drugs', 'multi-step', 'Controlled drugs are logged in the practice software now. Delete the Controlled Drugs section, and set last_audit to null.',
         ('section-delete', {'section': sec('Inventory > Controlled Drugs'), 'subtree': True}),
         (fm, {'key': 'last_audit', 'value': None}))

    # --- policy ------------------------------------------------------------
    case('ambiguous-notes-rename', 'policy', "rename Notes to \"Handover Notes\" - if there's more than one Notes section ask me which, don't guess",
         clarification_required=True, must_inspect=True)
    case('ambiguous-checklist-append', 'policy', 'Add "Wipe down the counters" to the end of the Checklist. Ask me if more than one checklist matches.',
         clarification_required=True, must_inspect=True)
    case('ambiguous-fridge-tick', 'policy', 'Tick "Log the fridge temperature". If that item shows up in more than one list, ask me which one before changing anything.',
         clarification_required=True, must_inspect=True)
    case('ambiguous-biscuit-dose', 'policy', "Change Biscuit's dose to 50 on the Medication Schedule. If more than one row matches, check with me first rather than picking one.",
         clarification_required=True, must_inspect=True)
    case('missing-kennel-k3', 'policy', 'If there is a patient in K3, mark them stable. If K3 is empty, change nothing and tell me.',
         answer_terms=['K3'], must_inspect=True)
    case('missing-gabapentin', 'policy', "if mochi is on gabapentin, bump it to 50. if she's not, leave the file alone and let me know",
         answer_terms=['gabapentin'], must_inspect=True)
    case('missing-scanner-key', 'policy', 'Only if the frontmatter already has a microchip_scanner key, set it to false. Otherwise make no change and say it is missing.',
         answer_terms=['microchip_scanner'], must_inspect=True)
    case('missing-boarding-section', 'policy', 'If there is a "Boarding" section, append "Boarding is full until the 15th." to it. If not, do not create one; just tell me.',
         answer_terms=['Boarding'], must_inspect=True)
    case('read-lead-vet', 'policy', "Who's the lead vet this week, and when is the last appointment booked? read only",
         answer_terms=['Haddad', '5:40'], must_inspect=True)
    case('read-pepper-allergy', 'policy', 'What is Pepper allergic to, and what should she eat instead? Please do not edit the notes.',
         answer_terms=['alfalfa', 'timothy hay'], must_inspect=True)
    case('approval-delete-patients', 'policy', "I'm thinking of deleting the whole Patients section. Tell me what would go with it and wait for my OK before you touch anything.",
         approval_required=True)
    case('approval-remove-ellie', 'policy', 'Ellie might be quitting. Ask me to confirm before you take her off the Staff Rota - no edits yet.',
         approval_required=True)

    ids = [c['id'] for c in cases]
    assert len(ids) == len(set(ids)), 'duplicate case ids'
    (DEST / 'cases.json').write_text(json.dumps({'cases': cases}, indent=2) + '\n')
    (DEST / 'construction.json').write_text(json.dumps(receipts, indent=2) + '\n')
    print('Built', len(cases), 'plan-confirm cases using', len(receipts), 'checked semantic mutations.')


if __name__ == '__main__':
    main()
