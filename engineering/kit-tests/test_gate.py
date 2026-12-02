import importlib.util, tempfile, unittest, json
from pathlib import Path
p=Path(__file__).resolve().parents[2]/'scripts/validation/gate.py'
s=importlib.util.spec_from_file_location('gate',p); gate=importlib.util.module_from_spec(s); s.loader.exec_module(gate)
class Tests(unittest.TestCase):
    def xml(self,body):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'j.xml'; f.write_text(body); return gate.check_xml(f)
    def test_good(self): self.assertEqual(self.xml('<testsuite tests="1"><testcase name="actual"/></testsuite>'),1)
    def test_empty(self):
        with self.assertRaises(RuntimeError): self.xml('<testsuite tests="0"/>')
    def test_skipped(self):
        with self.assertRaises(RuntimeError): self.xml('<testsuite><testcase><skipped/></testcase></testsuite>')
    def test_failed(self):
        with self.assertRaises(RuntimeError): self.xml('<testsuite><testcase><failure/></testcase></testsuite>')
    def test_invalid_phase(self):
        with self.assertRaises(RuntimeError): gate.phase('14')
    def test_registry(self):
        req={r['id'] for r in gate.load(gate.ROOT/'engineering/requirements/registry.json')}
        covered=set()
        for i in range(14):
            s=gate.spec(i); self.assertEqual(s['phase'],f'{i:02d}'); self.assertEqual(s['prerequisite'],None if i==0 else f'G{i-1:02d}'); self.assertTrue(s['review_required']); self.assertTrue(s['commands']); self.assertTrue(s['artifacts']); covered.update(s['required_ids']); self.assertTrue((gate.ROOT/f'engineering/phases/phase-{i:02d}/SPEC.md').is_file())
        self.assertEqual(req,covered)
if __name__=='__main__': unittest.main()
