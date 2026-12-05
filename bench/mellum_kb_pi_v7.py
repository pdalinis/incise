"""Unchanged v6 execution/review with the full normal Mellum registry permitted.

The registry includes existing action aliases and the new list reader. The old
action_tools flag can remain false for the explicitly ideal, direct-definition
CPU dispatch; it no longer accidentally restricts the actual SDK registry.
Actual model requests still advertise only tools activated by the real plugin.
"""
import mellum_kb_pi_v5 as execution
import mellum_kb_pi_v6 as controlled

execution.base.host.ALL_TOOLS = list(dict.fromkeys([
    *execution.base.host.ALL_TOOLS, 'list_get',
    *[name.replace('-', '_') for name in (
        'table-add-row', 'table-update-cell', 'table-delete-row', 'table-realign',
        'list-add-item', 'list-remove-item', 'list-set-checked', 'section-append',
        'section-replace-body', 'section-insert', 'section-delete', 'section-rename',
        'section-set-level', 'frontmatter-set', 'frontmatter-delete')],
]))

if __name__ == '__main__':
    raise SystemExit(controlled.main())
