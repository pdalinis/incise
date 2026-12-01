"""Pinned native Pi controller with scripted checked-task dispatch support."""
import sensenova_pi_everyday_v5 as controller

previous_actions = controller.cpu_actions


def cpu_actions(step, project, probe=False):
    filtered = {**step, 'operations': [op for op in step['operations'] if op['op'] != 'list-set-checked']}
    actions = previous_actions(filtered, project, probe)
    for op in step['operations']:
        if op['op'] == 'list-set-checked':
            actions.append({'name': 'list_edit', 'arguments': {'path': str(project/op['file']), 'action': 'set-checked', **op['args']}})
    return actions


controller.cpu_actions = cpu_actions

if __name__ == '__main__':
    controller.main()
