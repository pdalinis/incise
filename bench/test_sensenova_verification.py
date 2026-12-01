import unittest
from sensenova_verification_v1 import verify


class VerificationTests(unittest.TestCase):
    def test_findings_are_retained_without_repairs(self):
        report={'schema_version':1,'hash':'same','status':'warning','findings':[{'repair':{'class':'manual'}}]}
        calls=[]
        def invoke(args):
            calls.append(args)
            return 0,report,''
        value=verify('a.md','same',invoke,lambda _:None)
        self.assertTrue(value['verified']);self.assertIs(value['report'],report)
        self.assertEqual(calls,[['check','a.md']])

    def test_denial_stale_schema_and_process_failures_are_not_validation(self):
        def forbidden(_):raise AssertionError('denied read must not execute')
        self.assertFalse(verify('a.md','h',forbidden,lambda _:'denied')['verified'])
        for report in [{},{'schema_version':1,'hash':'other','status':'clean','findings':[]},
                       {'schema_version':2,'hash':'h','status':'clean','findings':[]}]:
            self.assertFalse(verify('a.md','h',lambda _:(0,report,''),lambda _:None)['verified'])
        self.assertFalse(verify('a.md','h',lambda _:(_ for _ in ()).throw(OSError('missing')),lambda _:None)['verified'])


if __name__=='__main__':unittest.main()
