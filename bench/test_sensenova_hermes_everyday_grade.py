import unittest
from sensenova_hermes_everyday_grade_v1 import document_matches
from sensenova_hermes_everyday_v2 import expected

class GradeTests(unittest.TestCase):
    def setUp(self):
        self.before = '# Original\n\nBody stays byte exact.  \n'
        self.ops = [{'file':'a.md','op':'frontmatter-set','args':{'key':k,'value':v}} for k,v in [('version','0.9.1'),('released','2026-12-01')]]
        self.oracle = expected({'a.md':self.before},self.ops)['a.md']
    def grade(self, text, before=None, ops=None):
        return document_matches(self.before if before is None else before,self.oracle,text,self.ops if ops is None else ops)
    def test_equivalent_new_scalars(self):
        for value in ['version: "0.9.1"\nreleased: "2026-12-01"','released: 2026-12-01\nversion: 0.9.1',"version: '0.9.1'\nreleased: '2026-12-01'"]:
            self.assertTrue(self.grade('---\n'+value+'\n---\n\n'+self.before))
    def test_reject_wrong_extra_duplicate_or_nonstring(self):
        for value in ['version: 0.9.2\nreleased: 2026-12-01','version: 0.9.1\nreleased: 2026-12-01\nextra: true','version: 0.9.1\nversion: 0.9.1\nreleased: 2026-12-01','version: 1\nreleased: 2026-12-01']:
            self.assertFalse(self.grade('---\n'+value+'\n---\n\n'+self.before))
    def test_reject_body_loss_or_added_prose(self):
        prefix='---\nversion: "0.9.1"\nreleased: "2026-12-01"\n---\n\n'
        for body in [self.before.rstrip()+'\n',self.before.replace('Body','Changed'), 'Extra\n'+self.before]:
            self.assertFalse(self.grade(prefix+body))
    def test_existing_frontmatter_and_other_edits_stay_exact(self):
        self.assertFalse(self.grade(self.oracle+'\n',before=self.oracle))
        self.assertFalse(document_matches(self.before,self.before,self.before+'\n',[]))
        self.assertFalse(document_matches(self.before,self.before,self.before+'\n',[{'op':'section-append'}]))
    def test_exact_oracle_always_accepted(self):
        self.assertTrue(self.grade(self.oracle))

if __name__ == '__main__': unittest.main()
