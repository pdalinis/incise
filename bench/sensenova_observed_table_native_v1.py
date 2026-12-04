"""Exercise an actual table reader before the existing scripted compound turn.

Only the CPU action sequence differs from the original native controller.
Live requests, budgets, forwarding, recording and grading use its unchanged main.
"""
import sensenova_hermes_candidate_stable_menu_v2 as native


original_cpu_actions = native.cpu_actions


def observed_cpu_actions(step, project, guard_probe=False):
    actions = original_cpu_actions(step, project, guard_probe)
    operations = step.get('operations', [])
    if (len(operations) == 2
            and all(op.get('op') == 'table-update-cell' for op in operations)
            and operations[0]['file'] == operations[1]['file']):
        index = next((i for i, action in enumerate(actions)
                      if action['name'] == 'table_edit'), len(actions))
        actions.insert(index, {'name': 'md_tables',
                              'arguments': {'path': str(project / operations[0]['file'])}})
    return actions


if __name__ == '__main__':
    native.cpu_actions = observed_cpu_actions
    native.main()
