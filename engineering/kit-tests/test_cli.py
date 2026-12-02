"""Integration tests use temporary Git repositories and synthetic fixtures only."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
class CLI(unittest.TestCase):
    def run_cmd(self,*args,ok=True):
        p=subprocess.run(args,cwd=self.repo,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'},timeout=45)
        self.assertEqual(p.returncode==0,ok,p.stdout); return p.stdout
    def gate(self,*args,ok=True): return self.run_cmd(sys.executable,'scripts/validation/gate.py',*args,ok=ok)
    def commit(self): self.run_cmd('git','add','.'); self.run_cmd('git','commit','-qm','synthetic test fixture')
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); self.repo=Path(self.tmp.name)/'repo'
        shutil.copytree(ROOT,self.repo,ignore=shutil.ignore_patterns('__pycache__','.ims-dek','.git','.pytest_cache','.venv','node_modules','dist','.mypy_cache','.ruff_cache','.env','*.env.local','.DS_Store'))
        # Gate mechanics use synthetic fixtures, not the repository's historical
        # audit or app tests. The fixture() method adds its own phase tests.
        for real_test in (self.repo/'tests/gates').rglob('test_*.py'):
            real_test.unlink()
        (self.repo/'.gitignore').write_text('.ims-dek/\n.pytest_cache/\n__pycache__/\n')
        self.run_cmd('git','init','-q'); self.run_cmd('git','config','user.name','Fixture'); self.run_cmd('git','config','user.email','fixture@example.invalid'); self.commit()
    def fixture(self,content):
        spec=json.loads((self.repo/'engineering/gates/G00.json').read_text())
        for path in spec['artifacts']:
            f=self.repo/path; f.parent.mkdir(parents=True,exist_ok=True); f.write_text('Synthetic integration fixture, not project evidence.\n')
        t=self.repo/'tests/gates/phase00/test_fixture.py'; t.parent.mkdir(parents=True,exist_ok=True); t.write_text(content); self.commit()
    def test_missing_previous_and_evidence(self):
        self.gate('preflight','--phase','00'); self.assertIn('not approved',self.gate('preflight','--phase','01',ok=False)); self.gate('verify','--phase','00',ok=False)
    def test_skip_rejected(self):
        self.fixture('import pytest\ndef test_skip(): pytest.skip("fixture")\n'); self.assertIn('skipped',self.gate('verify','--phase','00',ok=False))
    def test_approval_and_tampering(self):
        self.fixture('def test_ok(): assert 1 + 1 == 2\n'); self.gate('verify','--phase','00'); self.gate('preflight','--phase','01',ok=False)
        self.gate('approve','--phase','00','--reviewer','SYNTHETIC FIXTURE','--review-ref','SYNTHETIC ONLY'); self.gate('preflight','--phase','01')
        approval=json.loads((self.repo/'.ims-dek/approvals/G00.json').read_text()); report=self.repo/'.ims-dek'/approval['report']; report.write_text(report.read_text()+'\n'); self.assertIn('changed or missing',self.gate('preflight','--phase','01',ok=False))
    def test_retained_regression(self):
        # Simplify phase 01 commands in this disposable synthetic fixture only.
        f=self.repo/'engineering/gates/G01.json'; cfg=json.loads(f.read_text()); cfg['commands']=cfg['commands'][:1]; f.write_text(json.dumps(cfg)); self.commit()
        self.fixture('def test_ok(): assert True\n'); self.gate('verify','--phase','00'); self.gate('approve','--phase','00','--reviewer','SYNTHETIC FIXTURE','--review-ref','SYNTHETIC ONLY')
        for rel in cfg['artifacts']:
            f=self.repo/rel; f.parent.mkdir(parents=True,exist_ok=True); f.write_text('Synthetic integration fixture.\n')
        f=self.repo/'tests/gates/phase01/test_fixture.py'; f.parent.mkdir(parents=True,exist_ok=True); f.write_text('def test_ok(): assert True\n'); self.commit(); self.gate('verify','--phase','01'); self.gate('approve','--phase','01','--reviewer','SYNTHETIC FIXTURE','--review-ref','SYNTHETIC ONLY')
        f.write_text('def test_ok(): assert False\n'); self.commit(); self.assertIn('pytest-01: FAIL',self.gate('preflight','--phase','02',ok=False))
    def test_dirty_and_stale_policy(self):
        self.fixture('def test_ok(): assert True\n'); self.gate('verify','--phase','00'); self.gate('approve','--phase','00','--reviewer','SYNTHETIC FIXTURE','--review-ref','SYNTHETIC ONLY'); p=self.repo/'AGENTS.md'; p.write_text(p.read_text()+'\n# fixture change\n'); self.assertIn('working tree must be clean',self.gate('preflight','--phase','01',ok=False)); self.commit(); self.assertIn('stale or invalid',self.gate('preflight','--phase','01',ok=False))
if __name__=='__main__': unittest.main()
