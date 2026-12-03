"""Accept only the preregistered strict flag beside unchanged sampler values."""
import copy

WRITES = frozenset({
    'section_rename_target', 'section_replace_target', 'section_insert_target',
    'section_append_target', 'section_delete_target', 'section_set_level_target',
    'frontmatter_clear', 'frontmatter_set_string', 'frontmatter_set_integer',
    'frontmatter_set_boolean', 'frontmatter_create_target', 'frontmatter_delete_target',
    'frontmatter_release_target', 'list_remove_target', 'list_append_target',
    'list_set_checked_target', 'table_add_row_target', 'table_delete_row_target',
    'table_update_cell_target',
})


def sampling_matches(payload, plan):
    expected = copy.deepcopy(plan['sampling'])
    template = payload.get('chat_template_kwargs')
    if isinstance(template, dict) and 'incise_tool_only' in template:
        if (plan.get('strict_prepared_calls') is not True
                or payload.get('model') != 'sensenova-loop-9b-q8'
                or template['incise_tool_only'] is not True):
            return False
        choice = payload.get('tool_choice')
        if not isinstance(choice, dict) or not isinstance(choice.get('function'), dict):
            return False
        name = choice['function'].get('name')
        if (not isinstance(name, str) or name not in WRITES
                or choice != {'type': 'function', 'function': {'name': name}}):
            return False
        tools = payload.get('tools')
        if not isinstance(tools, list):
            return False
        functions = [tool.get('function') for tool in tools
                     if isinstance(tool, dict) and tool.get('type') == 'function']
        if any(not isinstance(tool, dict) or not isinstance(tool.get('name'), str) for tool in functions):
            return False
        if not {'read_file', 'terminal'}.issubset({tool['name'] for tool in functions}):
            return False
        selected = [tool for tool in functions if tool['name'] == name]
        if len(selected) != 1:
            return False
        schema = selected[0].get('parameters')
        if (not isinstance(schema, dict) or schema.get('type') != 'object'
                or schema.get('properties') != {} or schema.get('additionalProperties') is not False
                or ('required' in schema and schema['required'] != [])):
            return False
        expected['chat_template_kwargs'] = {**expected.get('chat_template_kwargs', {}), 'incise_tool_only': True}
    return all(payload.get(key) == value for key, value in expected.items())
