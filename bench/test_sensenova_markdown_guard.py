import unittest
from sensenova_markdown_guard_v1 import generic_change


class MarkdownGuardTests(unittest.TestCase):
    def patch(self,before,old,new,path='note.md'):
        return generic_change('patch',{'path':path,'old_string':old,'new_string':new},before)

    def test_frontmatter_insertion_and_existing_scalar(self):
        self.assertEqual(self.patch('# Note\n','# Note','---\nversion: "1"\n---\n\n# Note'),'frontmatter')
        self.assertEqual(self.patch('---\nversion: 1\n---\n\n# Note\n','version: 1','version: 2'),'frontmatter')

    def test_table_cells_including_escaped_pipe(self):
        doc='| Name | State |\n| --- | --- |\n| a\\|b | pending |\n'
        self.assertEqual(self.patch(doc,'pending','done'),'table')

    def test_lists_headings_and_section_append(self):
        self.assertEqual(self.patch('# A\n\n- [ ] task\n','[ ] task','[x] task'),'list')
        self.assertEqual(self.patch('# A\n\nProse.\n','# A','# B'),'section')
        self.assertEqual(self.patch('# A\n\nProse.\n','Prose.','Prose.\n\nAdded.'),'section')

    def test_prose_and_code_files_remain_usable(self):
        self.assertIsNone(self.patch('# A\n\nNote: old wording.\n','old','new'))
        self.assertIsNone(self.patch('old | prose operator\n','old','new'))
        self.assertIsNone(self.patch('# old\n','# old','# new',path='script.py'))

    def test_unchanged_heading_context_does_not_block_paragraph(self):
        before='# A\n\nOld paragraph.\n'
        self.assertIsNone(self.patch(before,before,'# A\n\nNew paragraph.\n'))

    def test_fenced_examples_and_crlf(self):
        self.assertEqual(self.patch('# A\n\n```md\n# Example\n```\n','Example','Changed'),'section')
        self.assertEqual(self.patch('---\r\nversion: 1\r\n---\r\n','version: 1','version: 2'),'frontmatter')

    def test_whole_existing_structured_file_cannot_be_reemitted(self):
        before='# A\n\nOld.\n'
        self.assertEqual(generic_change('write',{'path':'a.md','content':'# A\n\nNew.\n'},before),'section')
        self.assertIsNone(generic_change('write',{'path':'a.py','content':'# New\n'},before))

    def test_new_minimal_root_is_permitted(self):
        self.assertIsNone(generic_change('write_file',{'path':'a.md','content':'# Title\n'},'',False))
        self.assertEqual(generic_change('write_file',{'path':'a.md','content':'# Title\n\n## Section\n'},'',False),'section')

    def test_moving_structure_between_sections_is_not_prose(self):
        before='# A\n```py\nx=1\n```\n# B\n'
        after='# A\n# B\n```py\nx=1\n```\n'
        self.assertEqual(self.patch(before,before,after),'section')

    def test_known_structural_request_uses_the_resolved_operation(self):
        args={'path':'a.md','old_string':'Old prose','new_string':'New prose'}
        self.assertEqual(generic_change('patch',args,'# A\n\nOld prose\n',structured_request='section'),'section')
        self.assertEqual(self.patch('\ufeff# A\n','# A','# B'),'section')

    def test_native_selector_refusals_are_not_replaced(self):
        self.assertIsNone(self.patch('word word\n','word','new'))
        self.assertIsNone(self.patch('word\n','absent','new'))

    def test_combined_pi_edits_are_checked_as_one_result(self):
        value=generic_change('edit',{'path':'a.md','edits':[{'oldText':'Heading','newText':'Title'},{'oldText':'old','newText':'new'}]},'# Heading\n\nold prose\n')
        self.assertEqual(value,'section')


if __name__=='__main__':unittest.main()
