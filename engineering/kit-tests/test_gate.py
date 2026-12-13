import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
    def test_nested_commands_use_gate_python(self):
        gate.RUN.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=gate.RUN) as directory:
            command={'id':'nested-python','kind':'command','argv':['python','-c',
                f'import sys; assert sys.prefix == {sys.prefix!r}']}
            result=gate.check_cmd(command,Path(directory))
            self.assertTrue(result['passed'],result)
    def test_gate_redacts_output_and_junit(self):
        gate.RUN.mkdir(parents=True,exist_ok=True)
        secret='synthetic-secret-credential-value'
        url=f'postgresql+psycopg://postgres:{secret}@example.invalid/postgres'
        script=("import os; from pathlib import Path; "
                "s=os.environ['IMS_DATABASE_URL']; "
                "Path(os.environ['IMS_JUNIT_PATH']).write_text("
                "'<testsuite><testcase name=\"'+s+'\"/></testsuite>'); print(s)")
        with tempfile.TemporaryDirectory(dir=gate.RUN) as directory, patch.dict(
            os.environ, {'IMS_DATABASE_URL':url}
        ):
            result=gate.check_cmd({'id':'redaction','kind':'junit-command',
                                   'argv':[sys.executable,'-c',script]},Path(directory))
            self.assertTrue(result['passed'],result)
            self.assertNotIn(secret,(gate.RUN/result['log']).read_text())
            self.assertNotIn(secret,(gate.RUN/result['junit']).read_text())
            self.assertIn('[REDACTED]',(gate.RUN/result['junit']).read_text())
    def test_registry(self):
        req={r['id'] for r in gate.load(gate.ROOT/'engineering/requirements/registry.json')}
        covered=set()
        for i in range(14):
            s=gate.spec(i); self.assertEqual(s['phase'],f'{i:02d}'); self.assertEqual(s['prerequisite'],None if i==0 else f'G{i-1:02d}'); self.assertIsInstance(s['human_decisions'],list); self.assertTrue(s['commands']); self.assertTrue(s['artifacts']); covered.update(s['required_ids']); self.assertTrue((gate.ROOT/f'engineering/phases/phase-{i:02d}/SPEC.md').is_file())
        self.assertEqual(req,covered)
    def test_deferred_credential_incident_blocks_production(self):
        self.assertNotIn('CREDENTIAL-01',gate.blockers(12))
        self.assertIn('CREDENTIAL-01',gate.blockers(13))
    def test_signed_g02_permission_scope_covers_later_gate_commit_gap(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/'authorizations').mkdir()
            (root/'authorizations/G02.json').write_text('{}')
            with patch.object(gate,'RUN',root), patch.object(gate,'git',return_value='backend/db/runtime_permissions.sql'), patch.object(gate,'human_record',return_value={'security_sensitive_permissions'}):
                self.assertEqual(gate.human_decisions(5,'previous','head'),['frontend_visual_acceptance'])
            with patch.object(gate,'RUN',root), patch.object(gate,'git',return_value='backend/db/runtime_permissions.sql'), patch.object(gate,'human_record',side_effect=RuntimeError('changed scope')):
                self.assertEqual(gate.human_decisions(5,'previous','head'),['frontend_visual_acceptance','security_sensitive_permissions'])
    def test_g09_functional_followups_block_their_due_gates(self):
        defects={item['id']:item for item in gate.load(gate.ROOT/'engineering/defects.json')}
        due={'RESEARCH-COVERAGE-01':10,'SUPPLIER-RELIABILITY-01':12,
             'ABC-CLASSIFICATION-01':12,'PREDICTIVE-ALERTS-01':12}
        for identifier,phase in due.items():
            record=defects[identifier]
            self.assertEqual(int(record['gate']),phase)
            self.assertTrue(record['release_blocking'])
            self.assertNotIn(identifier,gate.blockers(phase-1))
            if record['status']=='open': self.assertIn(identifier,gate.blockers(phase))
            else:
                self.assertEqual(record['status'],'closed')
                self.assertTrue(record.get('resolution_evidence'))
    def test_bootstrap_state_schema(self):
        state=gate.load(gate.ROOT/'PROJECT_STATE.json')
        schema=gate.load(gate.ROOT/'engineering/project-state.schema.json')
        self.assertEqual(set(state),set(schema['required']))
        for key,rule in schema['properties'].items():
            if 'const' in rule: self.assertEqual(state[key],rule['const'])
        self.assertEqual(state['authorization_model'],'risk_based')
if __name__=='__main__': unittest.main()
