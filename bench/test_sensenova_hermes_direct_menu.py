import unittest
from sensenova_hermes_direct_menu_v1 import missing_direct_tools


def tool(name):
    return {'type':'function','function':{'name':name,'parameters':{'type':'object'}}}


class DirectMenuTests(unittest.TestCase):
    def test_native_declarations_pass(self):
        self.assertEqual(missing_direct_tools({'tools':[tool('frontmatter_edit'),tool('read_file')]},['frontmatter_edit']),[])

    def test_bridge_does_not_declare_underlying_handler(self):
        payload={'tools':[tool('tool_call')],'events':[{'name':'frontmatter_edit'}]}
        self.assertEqual(missing_direct_tools(payload,['frontmatter_edit']),['frontmatter_edit'])

    def test_partial_menu_refuses_remaining_tools(self):
        self.assertEqual(missing_direct_tools({'tools':[tool('md_tables')]},['md_tables','table_edit']),['table_edit'])

    def test_missing_or_malformed_definitions_do_not_qualify(self):
        for payload in [{},{'tools':[{'name':'table_edit'}]},{'tools':[{'type':'function','function':None}]}]:
            self.assertEqual(missing_direct_tools(payload,['table_edit']),['table_edit'])


if __name__=='__main__':unittest.main()
