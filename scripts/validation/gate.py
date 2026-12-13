"""Local evidence runner. Review identity and CI trust require external controls."""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.security.redaction import redact_text

RUN = ROOT / '.ims-dek'
TRUST = ROOT / 'engineering/trust/allowed_signers'

class TechnicalStale(RuntimeError): pass

# These paths define the material scope of each human decision. A legacy signed
# report binds its Git commit, so the same paths can be reconstructed at signing
# time without changing a byte of the original attestation.
DECISION_PATHS = {
    'legacy_data_preservation': [
        'engineering/evidence/phase-00/owner-decisions.md',
        'engineering/decisions/ADR-003.md', 'engineering/policies/core.md',
        'engineering/policies/database-security.md'],
    'licensing_and_academic_attribution': [
        'LICENSE', 'ATTRIBUTION.md', 'engineering/evidence/phase-00/owner-decisions.md',
        'engineering/decisions/ADR-003.md', 'engineering/policies/core.md'],
    'licensing_and_attribution': ['LICENSE', 'ATTRIBUTION.md', 'engineering/policies/core.md'],
    'security_sensitive_permissions': [
        'backend/db/runtime_permissions.sql', 'backend/db/runtime_permissions_rollback.sql',
        'backend/db/identity_permissions_upgrade.sql', 'backend/db/identity_permissions_rollback.sql',
        'backend/app/auth.py', 'backend/app/settings.py', 'backend/app/deps.py',
        'backend/db/engine.py', 'backend/migrations/',
        'scripts/security/provision_runtime.py', 'scripts/security/verify_runtime_permissions.py',
        'engineering/evidence/phase-02/runtime-permissions.md',
        'engineering/policies/core.md', 'engineering/policies/database-security.md'],
    'destructive_database_operation': [
        'backend/migrations/', 'engineering/evidence/phase-02/restore-drill.md',
        'engineering/policies/database-security.md'],
    'major_architecture_change': ['ARCHITECTURE.md', 'engineering/policies/core.md'],
    'production_release': ['deploy/', 'infra/', 'engineering/policies/core.md',
                           'engineering/policies/database-security.md'],
}

CORE_ROUTES = {'/dashboard', '/products', '/warehouses', '/vendors', '/orders', '/shipments'}
CORE_ICONS = {'overview', 'products', 'warehouses', 'vendors', 'orders', 'shipments',
              'menu', 'moon', 'sun', 'search', 'arrow', 'close'}
VISUAL_SCOPE = {
    4: ['frontend/src/App.tsx', 'frontend/src/App.css', 'frontend/src/Shell.tsx',
        'frontend/src/icons.tsx', 'frontend/src/index.css', 'frontend/src/main.tsx',
        'frontend/src/auth.tsx', 'frontend/src/auth-context.ts',
        'frontend/src/theme.tsx', 'frontend/src/theme-context.ts',
        'frontend/src/api/client.ts'],
    5: ['frontend/src/App.css', 'frontend/src/pages/Dashboard.tsx',
        'frontend/src/pages/ResourcePage.tsx', 'frontend/src/pages/OperationForm.tsx',
        'frontend/src/pages/operation-config.ts'],
}

def stop(msg): raise RuntimeError(msg)
def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    temp=p.with_suffix('.tmp'); temp.write_text(json.dumps(obj, indent=2)+'\n'); temp.replace(p)
def now(): return datetime.datetime.now(datetime.UTC).isoformat()
def phase(value):
    if not re.fullmatch(r'0[0-9]|1[0-3]',value): stop('Phase must be 00–13')
    return int(value)
def spec(i): return load(ROOT/f'engineering/gates/G{i:02d}.json')
def hashed(obj): return hashlib.sha256(json.dumps(obj,sort_keys=True).encode()).hexdigest()
def verification_digest(i):
    paths=['scripts/validation/gate.py','AGENTS.md','ARCHITECTURE.md',
           'REQUIREMENTS.md','PROJECT_STATE.json','engineering/project-state.schema.json',
           'engineering/policies/core.md',f'engineering/gates/G{i:02d}.json',
           f'engineering/phases/phase-{i:02d}/SPEC.md']
    if i in (2,3,5,6,7,8,9,10,11,12,13): paths.append('engineering/policies/database-security.md')
    if i in (4,5,9,10,11,12,13): paths.append('engineering/policies/frontend.md')
    if 6<=i<=10: paths.append('engineering/policies/data-ml.md')
    if i==11: paths.append('engineering/policies/ai.md')
    requirements={x['id']:x for x in load(ROOT/'engineering/requirements/registry.json')}
    defects=[x for x in load(ROOT/'engineering/defects.json') if int(x['gate'])<=i]
    return hashed({'files':{p:digest(ROOT/p) for p in paths},
                   'requirements':{k:requirements.get(k) for k in spec(i)['required_ids']},
                   'defects':defects})

def scope_paths(i,decisions,legacy_visual=False):
    paths={'engineering/trust/allowed_signers',f'engineering/gates/G{i:02d}.json',
           f'engineering/phases/phase-{i:02d}/SPEC.md'}
    for decision in decisions:
        if decision=='frontend_visual_acceptance':
            paths.update(('engineering/policies/frontend.md',
                          f'engineering/evidence/phase-{i:02d}/'))
            if i in VISUAL_SCOPE and not legacy_visual:
                paths.update(VISUAL_SCOPE[i])
            else:
                paths.add('frontend/src/')
        elif decision not in DECISION_PATHS: stop(f'Unknown human decision scope: {decision}')
        else: paths.update(DECISION_PATHS[decision])
    if 'production_release' in decisions:
        paths.update((f'engineering/evidence/phase-{i:02d}/','frontend/src/',
                      'backend/app/'))
    return sorted(paths)

def visual_projection(path, data):
    """Exclude additive feature registrations, preserving approved shared behavior."""
    if path not in {'frontend/src/App.tsx','frontend/src/Shell.tsx',
                    'frontend/src/icons.tsx'}:
        return data
    lines=[]
    for line in data.decode().splitlines(keepends=True):
        stripped=line.strip()
        if path=='frontend/src/App.tsx':
            imported=re.fullmatch(r"import \{ \w+ \} from './pages/(\w+)'",stripped)
            if imported and imported.group(1) not in {'Dashboard','ResourcePage'}:
                continue
            route=re.fullmatch(r'<Route path="([^"]+)" element=\{<\w+[^>]*\s*/>\} />',stripped)
            if route and route.group(1) not in CORE_ROUTES and route.group(1)!='*':
                continue
        elif path=='frontend/src/Shell.tsx':
            link=re.fullmatch(r"\['(/[^']+)', '[^']+', '[^']+'\],",stripped)
            if link and link.group(1) not in CORE_ROUTES:
                continue
        else:
            icon=re.fullmatch(r"([a-z_]+): .*,",stripped)
            if icon and icon.group(1) not in CORE_ICONS:
                continue
            if stripped.startswith('type IconName =') or stripped.startswith("| '"):
                line=re.sub(r"\s*\|\s*'([^']+)'",
                            lambda m: m.group(0) if m.group(1) in CORE_ICONS else '',line)
        lines.append(line)
    return ''.join(lines).encode()

def scope_snapshot(i,commit,decisions,legacy_visual=False):
    tracked=git('ls-tree','-r','--name-only',commit).splitlines()
    paths=scope_paths(i,decisions,legacy_visual)
    names=sorted(p for p in tracked if any(p==q or (q.endswith('/') and p.startswith(q)) for q in paths))
    # A newly introduced relevant file must invalidate reuse, not disappear.
    result={}
    for p in names:
        blob=subprocess.check_output(['git','show',f'{commit}:{p}'],cwd=ROOT)
        if not legacy_visual: blob=visual_projection(p,blob)
        result[p]=hashlib.sha256(blob).hexdigest()
    return result

def scope_digest(i,commit,decisions,legacy_visual=False):
    return hashed({'paths':scope_paths(i,decisions,legacy_visual),
                   'files':scope_snapshot(i,commit,decisions,legacy_visual)})
def clean_head():
    if Path(git('rev-parse','--show-toplevel')).resolve()!=ROOT: stop('Install kit at Git repository root')
    if git('status','--porcelain','--untracked-files=normal'): stop('Commit reviewed source/evidence first; working tree must be clean')
    if subprocess.run(['git','check-ignore','.ims-dek/probe'],cwd=ROOT,stdout=subprocess.DEVNULL,check=False).returncode: stop('Ignore .ims-dek/ in Git before verifying')
    return git('rev-parse','HEAD')
def check_xml(p):
    if not p.is_file(): stop('JUnit XML missing')
    root=ET.parse(p).getroot(); cases=list(root.iter('testcase'))
    if not cases: stop('No test cases in JUnit report')
    if any(c.find(tag) is not None for c in cases for tag in ['failure','error','skipped']): stop('JUnit contains failed, errored or skipped tests')
    for suite in root.iter('testsuite'):
        if any(int(suite.get(k,'0')) for k in ['failures','errors','skipped','disabled']): stop('JUnit suite has failed, errored or skipped tests')
    return len(cases)
def referenced_file(ref):
    rel=ref.split(':',1)[0]; p=ROOT/rel
    return p.is_file() and not p.is_symlink() and subprocess.run(
        ['git','ls-files','--error-unmatch',rel],cwd=ROOT,
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False).returncode==0

def traceability(i):
    registry={x['id']:x for x in load(ROOT/'engineering/requirements/registry.json')}
    result=[]
    for req in spec(i)['required_ids']:
        item=registry.get(req); ok=bool(item) and f'{i:02d}' in item['phases']
        if ok:
            ok=all(item.get(k) and all(referenced_file(p) for p in item[k])
                   for k in ('implementation_refs','test_ids','evidence_refs'))
            ok=ok and any(p.startswith(f'tests/gates/phase{i:02d}/') for p in item['test_ids'])
            ok=ok and any(p.startswith(f'engineering/evidence/phase-{i:02d}/') for p in item['evidence_refs'])
        result.append({'requirement_id':req,'passed':bool(ok)})
    return result

def blockers(i):
    result=[]
    for item in load(ROOT/'engineering/defects.json'):
        if int(item['gate'])>i or not item['release_blocking']: continue
        if item['status']=='open': result.append(item['id'])
        elif item['status']=='closed' and not referenced_file(item.get('resolution_evidence','')):
            result.append(item['id']+': unverified closure')
    return result

def destructive_migration_diff(diff):
    """Flag data-removing SQL additions, not a constraint's DROP NOT NULL clause."""
    pattern = re.compile(
        r'\b(?:TRUNCATE\b|DELETE\s+FROM\b|DROP\s+(?!NOT\s+NULL\b|DEFAULT\b)\w+)',
        re.IGNORECASE,
    )
    return any(pattern.search(line[1:]) for line in diff.splitlines()
               if line.startswith('+') and not line.startswith('+++'))

def security_decision_covered(head):
    """Reuse a verified G02 permission decision across later gate commit gaps."""
    record=RUN/'authorizations/G02.json'
    if not record.is_file(): return False
    try:
        return 'security_sensitive_permissions' in human_record(2,load(record),head)
    except (RuntimeError,OSError,KeyError,ValueError):
        return False

def human_decisions(i,previous,head):
    result=set(spec(i).get('human_decisions',[]))
    if i and previous!=head:
        for p in git('diff','--name-only',previous,head).splitlines():
            if p=='ARCHITECTURE.md': result.add('major_architecture_change')
            if i>=2 and (p.startswith(('backend/migrations/','backend/db/runtime_permissions',
                                      'scripts/security/')) or p in ('backend/app/auth.py',
                                                                     'backend/app/settings.py')):
                result.add('security_sensitive_permissions')
            if p.startswith('backend/migrations/'):
                diff=git('diff','-U0',previous,head,'--',p)
                if destructive_migration_diff(diff):
                    result.add('destructive_database_operation')
            if p=='LICENSE' or p.startswith('LICENSE.'): result.add('licensing_and_attribution')
            if p.startswith(('deploy/','infra/')): result.add('production_release')
    if i>2 and 'security_sensitive_permissions' in result and security_decision_covered(head):
        result.remove('security_sensitive_permissions')
    return sorted(result)

def signed_human_decision(data,sig,principal):
    if not TRUST.is_file() or not TRUST.read_text().strip(): stop('Trusted human signer missing')
    if not principal or not re.fullmatch(r'[A-Za-z0-9_.@+-]+',principal): stop('Invalid signer')
    p=subprocess.run(['ssh-keygen','-Y','verify','-f',str(TRUST),'-I',principal,
                      '-n','ims-dek-gate','-s',str(sig)],input=data,
                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
    if p.returncode: stop('Human attestation signature invalid or signer untrusted')

def validate_report(i,r,head):
    if r.get('mode')!='verify' or not r.get('automated_pass') or r.get('phase')!=f'{i:02d}':
        raise TechnicalStale(f'G{i:02d} verification stale or failed')
    if r.get('commit')!=head or r.get('verification_sha256')!=verification_digest(i):
        raise TechnicalStale(f'G{i:02d} technical verification stale')
    expected=[c['id'] for j in range(i+1) for c in spec(j)['commands']
              if c['retained'] or j==i]
    if [c['id'] for c in r['checks']]!=expected or not all(c['passed'] for c in r['checks']):
        raise TechnicalStale(f'G{i:02d} mandatory checks stale')
    for c in r['checks']:
        for k in ('log','junit'):
            if c.get(k):
                p=RUN/c[k]
                if not p.is_file() or digest(p)!=c[k+'_sha256']: raise TechnicalStale(f'G{i:02d} test evidence changed')
    for item in r['artifacts']:
        p=ROOT/item['path']
        if not referenced_file(item['path']) or digest(p)!=item['sha256']:
            raise TechnicalStale(f'G{i:02d} phase artifact changed: {item["path"]}')
    if not all(x['passed'] for x in traceability(i)): raise TechnicalStale(f'G{i:02d} traceability invalidated')
    if blockers(i): raise TechnicalStale(f'G{i:02d} release-blocking defects remain open')

def human_record(i,a,head):
    report=RUN/a['report']
    if not report.is_file() or digest(report)!=a['report_sha256']: stop(f'G{i:02d} signed report changed')
    original=load(report)
    if original.get('mode')!='verify' or not original.get('automated_pass') or original.get('phase')!=f'{i:02d}' or original.get('commit')!=a['commit']:
        stop(f'G{i:02d} original signed verification invalid')
    att=RUN/a['attestation']; sig=RUN/a['signature']
    if not att.is_file() or not sig.is_file() or digest(att)!=a['attestation_sha256'] or digest(sig)!=a['signature_sha256']:
        stop(f'G{i:02d} human attestation changed')
    data=att.read_bytes(); d=json.loads(data); decisions=d.get('decisions',{})
    if d.get('phase')!=original['phase'] or d.get('commit')!=original['commit'] or d.get('report_sha256')!=a['report_sha256'] or set(decisions)!=set(original['human_decisions']) or any(v!='approved' for v in decisions.values()) or not d.get('review_ref'):
        stop(f'G{i:02d} human attestation incomplete')
    signed_human_decision(data,sig,d.get('reviewer'))
    if subprocess.run(['git','merge-base','--is-ancestor',a['commit'],head],cwd=ROOT,check=False).returncode:
        stop(f'G{i:02d} signed commit is not an ancestor')
    prior_scope=scope_digest(i,a['commit'],decisions)
    signed_scope=d.get('decision_scope_sha256')
    legacy_scope=scope_digest(i,a['commit'],decisions,legacy_visual=True) if i in VISUAL_SCOPE else None
    if ('verification_sha256' in original and signed_scope not in (prior_scope,legacy_scope)) or (
        'verification_sha256' not in original and signed_scope not in (None,prior_scope,legacy_scope)):
        stop(f'G{i:02d} signed decision scope mismatch')
    if legacy_scope is not None and signed_scope==legacy_scope:
        original_files=scope_snapshot(i,a['commit'],decisions,legacy_visual=True)
        relevant_files=scope_snapshot(i,a['commit'],decisions)
        if not set(relevant_files).issubset(original_files) or any(
            relevant_files[p]!=original_files[p] for p in relevant_files
        ):
            stop(f'G{i:02d} original signature does not cover corrected visual scope')
    if prior_scope!=scope_digest(i,head,decisions):
        stop(f'G{i:02d} human decision scope changed; fresh signature required')
    return decisions

def authorization(i,head):
    f=RUN/f'authorizations/G{i:02d}.json'
    if not f.exists(): stop(f'G{i:02d} not authorized')
    a=load(f)
    decisions=human_record(i,a,head) if a['kind']=='human' else None
    latest=RUN/f'latest/G{i:02d}.json'
    if not latest.is_file(): raise TechnicalStale(f'G{i:02d} technical verification missing')
    report=RUN/load(latest)['path']
    if not report.is_file(): raise TechnicalStale(f'G{i:02d} technical report missing')
    r=load(report); validate_report(i,r,head)
    if decisions is not None:
        if set(decisions)!=set(r['human_decisions']):
            stop(f'G{i:02d} human decision scope changed; fresh signature required')
    elif r['human_decisions']:
        stop(f'G{i:02d} needs human authorization')
    elif a['kind']!='automated' or a['report']!=load(latest)['path'] or a['report_sha256']!=digest(report) or a['commit']!=head:
        raise TechnicalStale(f'G{i:02d} routine authorization stale')
    return a

def redact(s):
    return redact_text(s, root=ROOT)
def check_cmd(c,d):
    d.mkdir(parents=True,exist_ok=True)
    xml=d/(c['id']+'.xml'); log=d/(c['id']+'.log')
    if xml.exists(): xml.unlink()
    env=os.environ.copy(); env['IMS_JUNIT_PATH']=str(xml)
    env['PATH']=str(Path(sys.executable).parent)+os.pathsep+env.get('PATH','')
    argv=[sys.executable,'-m','pytest',*c['args'],f'--junitxml={xml}'] if c['kind']=='pytest' else c['argv']
    out={'id':c['id'],'argv':argv,'started':now(),'passed':False}
    try:
        p=subprocess.run(argv,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',timeout=1800,check=False)
        log.write_text(redact(p.stdout)); out['exit_code']=p.returncode
        if xml.exists(): xml.write_text(redact(xml.read_text()))
        if p.returncode: stop(f'command exit {p.returncode}')
        if c['kind'] in ('pytest','junit-command'): out['test_count']=check_xml(xml)
        out['passed']=True
    except (OSError,RuntimeError,ET.ParseError,ValueError,subprocess.TimeoutExpired) as e:
        out['error']=redact(str(e))
        if not log.exists(): log.write_text(redact(str(e)))
    out.update(log=str(log.relative_to(RUN)),log_sha256=digest(log),finished=now())
    if xml.exists(): out.update(junit=str(xml.relative_to(RUN)),junit_sha256=digest(xml))
    return out

def artifact_checks(i):
    result=[]
    for rel in spec(i)['artifacts']:
        p=ROOT/rel
        tracked=subprocess.run(['git','ls-files','--error-unmatch',rel],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False).returncode==0
        ok=p.is_file() and not p.is_symlink() and p.stat().st_size>0 and tracked
        result.append({'path':rel,'passed':ok,'sha256':digest(p) if ok else None})
    return result

def preserve_authorization(i):
    p=RUN/f'authorizations/G{i:02d}.json'
    if p.is_file():
        archive=RUN/f'authorization-history/G{i:02d}/{digest(p)}.json'
        archive.parent.mkdir(parents=True,exist_ok=True)
        if not archive.exists():
            record=load(p)
            if record['kind']=='human':
                folder=archive.with_suffix('')
                folder.mkdir(parents=True,exist_ok=True)
                for field,name in [('attestation','decision.json'),('signature','decision.json.sig')]:
                    source=RUN/record[field]; target=folder/name
                    shutil.copyfile(source,target)
                    record[field]=str(target.relative_to(RUN))
            save(archive,record)

def ensure_prior(i,head):
    prior=[]
    for j in range(i):
        try:
            a=authorization(j,head)
        except TechnicalStale:
            execute(j,'verify',refresh=False)
            a=authorization(j,head)
        prior.append(a)
    return prior

def execute(i,mode,refresh=True):
    head=clean_head(); fingerprint=verification_digest(i)
    prior=ensure_prior(i,head) if mode!='ci' and refresh else (
        [authorization(j,head) for j in range(i)] if mode!='ci' else [])
    if mode=='preflight': indices=range(i)
    else: indices=range(i+1)
    stamp=datetime.datetime.now(datetime.UTC).strftime('%Y%m%dT%H%M%S%fZ')
    d=RUN/f'reports/G{i:02d}/{head}/{stamp}'
    checks=[]; artifacts=[]; traces=[]
    for j in indices:
        artifacts.extend(artifact_checks(j))
        traces.extend(traceability(j))
        for c in spec(j)['commands']:
            if c['retained'] or (mode!='preflight' and j==i):
                result=check_cmd(c,d/f'phase{j:02d}'); checks.append(result)
                print(f"{result['id']}: {'PASS' if result['passed'] else 'FAIL'}",flush=True)
                if not result['passed']: print('  '+result.get('error',''),flush=True)
    same=clean_head()==head and verification_digest(i)==fingerprint
    defects=blockers(i if mode!='preflight' else i-1)
    decisions=human_decisions(i,prior[-1]['commit'] if prior else head,head) if mode!='preflight' else []
    passed=same and not defects and all(x['passed'] for x in checks+artifacts+traces)
    report={'phase':f'{i:02d}','mode':mode,'commit':head,'verification_sha256':fingerprint,
            'created':now(),'checks':checks,'artifacts':artifacts,'traceability':traces,
            'blocking_defects':defects,'human_decisions':decisions,'automated_pass':passed,
            'authorization':'human_required' if decisions else 'eligible_for_automation',
            'note':'Technical checks do not authenticate human decisions.'}
    if decisions: report['decision_scope_sha256']=scope_digest(i,head,decisions)
    path=d/'report.json'; save(path,report)
    if mode=='verify':
        save(RUN/f'latest/G{i:02d}.json',{'path':str(path.relative_to(RUN))})
        if passed and not decisions:
            preserve_authorization(i)
            save(RUN/f'authorizations/G{i:02d}.json',
                 {'phase':f'{i:02d}','kind':'automated','commit':head,
                  'report':str(path.relative_to(RUN)),'report_sha256':digest(path),
                  'recorded':now()})
    print(f'{mode.upper()}: {"PASS" if passed else "FAIL"}; {path.relative_to(ROOT)}')
    if not passed: stop('Mandatory automation, traceability, evidence or defect check failed')
    if mode=='verify':
        if not decisions: print('AUTO_AUTHORIZED')
        else:
            try:
                authorization(i,head)
                print('HUMAN_REUSED: existing signature and decision scope valid')
            except (RuntimeError,OSError,KeyError,ValueError):
                print('HUMAN_REQUIRED: '+', '.join(decisions))

def human_accept(i, attestation):
    head=clean_head(); ensure_prior(i,head)
    p=RUN/load(RUN/f'latest/G{i:02d}.json')['path']; r=load(p)
    validate_report(i,r,head)
    if r['commit']!=head: stop('Run verify on current commit first')
    if not r['human_decisions']: stop('Routine phase uses automated authorization')
    signature=Path(str(attestation)+'.sig')
    if not attestation.is_file() or not signature.is_file(): stop('Signed attestation and .sig required')
    data=attestation.read_bytes(); decision=json.loads(data)
    if decision.get('phase')!=r['phase'] or decision.get('commit')!=head or decision.get('report_sha256')!=digest(p) or decision.get('decision_scope_sha256')!=r['decision_scope_sha256'] or set(decision.get('decisions',{}))!=set(r['human_decisions']) or any(v!='approved' for v in decision['decisions'].values()) or not decision.get('review_ref'):
        stop('Human attestation does not match report and required decisions')
    signed_human_decision(data,signature,decision.get('reviewer'))
    target=RUN/f'attestations/G{i:02d}'; target.mkdir(parents=True,exist_ok=True)
    preserve_authorization(i)
    shutil.copyfile(attestation,target/'decision.json')
    shutil.copyfile(signature,target/'decision.json.sig')
    save(RUN/f'authorizations/G{i:02d}.json',
         {'phase':f'{i:02d}','kind':'human','commit':head,'report':str(p.relative_to(RUN)),
          'report_sha256':digest(p),'attestation':str((target/'decision.json').relative_to(RUN)),
          'attestation_sha256':digest(target/'decision.json'),
          'signature':str((target/'decision.json.sig').relative_to(RUN)),
          'signature_sha256':digest(target/'decision.json.sig'),'recorded':now()})
    print(f'G{i:02d}: HUMAN_ACCEPTED; signature verified')

def status():
    head=git('rev-parse','HEAD'); blocked=False
    for i in range(14):
        try:
            if blocked: stop('earlier gate not authorized or invalid')
            record=authorization(i,head)
            state='AUTO_AUTHORIZED' if record['kind']=='automated' else 'HUMAN_ACCEPTED (decision signature valid; technical verification current)'
        except TechnicalStale as e:
            f=RUN/f'authorizations/G{i:02d}.json'
            human=''
            if f.is_file() and load(f).get('kind')=='human':
                try:
                    human_record(i,load(f),head)
                    human='; HUMAN_DECISION_VALID'
                except (RuntimeError,OSError,KeyError,ValueError): pass
            state=f'BLOCKED: {redact(str(e))}{human}'; blocked=True
        except (RuntimeError,OSError,KeyError,ValueError) as e:
            state=f'BLOCKED: {redact(str(e))}'; blocked=True
        print(f'G{i:02d}: {state}')

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='mode',required=True)
    for mode in ['preflight','verify','ci','human-accept']:
        q=sub.add_parser(mode); q.add_argument('--phase',required=True)
        if mode=='human-accept': q.add_argument('--attestation',type=Path,required=True)
    sub.add_parser('status'); args=p.parse_args()
    try:
        if args.mode=='status': status()
        elif args.mode=='human-accept': human_accept(phase(args.phase),args.attestation)
        else: execute(phase(args.phase),args.mode)
    except (RuntimeError,OSError,KeyError,ValueError,subprocess.CalledProcessError) as e:
        print('BLOCKED:',redact(str(e)),file=sys.stderr); return 1
    return 0
if __name__=='__main__': sys.exit(main())
