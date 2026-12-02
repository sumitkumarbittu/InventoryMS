#!/usr/bin/env python3
"""Local evidence runner. Review identity and CI trust require external controls."""
import argparse, datetime, hashlib, json, os, re, subprocess, sys
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[2]
RUN = ROOT / '.ims-dek'

def stop(msg): raise RuntimeError(msg)
def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()
def digest(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    temp=p.with_suffix('.tmp'); temp.write_text(json.dumps(obj, indent=2)+'\n'); temp.replace(p)
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def phase(value):
    if not re.fullmatch(r'0[0-9]|1[0-3]',value): stop('Phase must be 00–13')
    return int(value)
def spec(i): return load(ROOT/f'engineering/gates/G{i:02d}.json')
def policy_digest():
    paths=[ROOT/'scripts/validation/gate.py',ROOT/'AGENTS.md',ROOT/'ARCHITECTURE.md',ROOT/'REQUIREMENTS.md']
    for folder in ['engineering/policies','engineering/gates','engineering/phases']:
        paths.extend(p for p in (ROOT/folder).rglob('*') if p.is_file())
    return hashlib.sha256('\n'.join(f'{p.relative_to(ROOT)}:{digest(p)}' for p in sorted(paths)).encode()).hexdigest()
def clean_head():
    if Path(git('rev-parse','--show-toplevel')).resolve()!=ROOT: stop('Install kit at Git repository root')
    if git('status','--porcelain','--untracked-files=normal'): stop('Commit reviewed source/evidence first; working tree must be clean')
    if subprocess.run(['git','check-ignore','.ims-dek/probe'],cwd=ROOT,stdout=subprocess.DEVNULL).returncode: stop('Ignore .ims-dek/ in Git before verifying')
    return git('rev-parse','HEAD')
def check_xml(p):
    if not p.is_file(): stop('JUnit XML missing')
    root=ET.parse(p).getroot(); cases=list(root.iter('testcase'))
    if not cases: stop('No test cases in JUnit report')
    if any(c.find(tag) is not None for c in cases for tag in ['failure','error','skipped']): stop('JUnit contains failed, errored or skipped tests')
    for suite in root.iter('testsuite'):
        if any(int(suite.get(k,'0')) for k in ['failures','errors','skipped','disabled']): stop('JUnit suite has failed, errored or skipped tests')
    return len(cases)
def approval(i,head,policy):
    f=RUN/f'approvals/G{i:02d}.json'
    if not f.exists(): stop(f'G{i:02d} not approved')
    a=load(f); report=RUN/a['report']
    if not report.is_file() or digest(report)!=a['report_sha256']: stop(f'G{i:02d} report changed or missing')
    r=load(report)
    if not r.get('automated_pass') or r['phase']!=f'{i:02d}' or r['commit']!=a['commit'] or r['policy_sha256']!=policy: stop(f'G{i:02d} stale or invalid')
    if not a.get('reviewer') or not a.get('review_ref'): stop('Human review reference missing')
    for c in r['checks']:
        for k in ('log','junit'):
            if c.get(k):
                p=RUN/c[k]
                if not p.is_file() or digest(p)!=c[k+'_sha256']: stop(f'G{i:02d} evidence changed or missing')
    for item in r['artifacts']:
        p=ROOT/item['path']
        if not p.is_file() or p.is_symlink() or digest(p)!=item['sha256']: stop(f'G{i:02d} approved phase artifact changed: {item["path"]}')
    if subprocess.run(['git','merge-base','--is-ancestor',a['commit'],head],cwd=ROOT).returncode: stop(f'G{i:02d} approved commit is not an ancestor')
    return a

def redact(s):
    for name,val in os.environ.items():
        if len(val)>=5 and re.search(r'SECRET|TOKEN|PASSWORD|API_KEY|DATABASE_URL|DSN|PRIVATE_KEY',name,re.I): s=s.replace(val,'[REDACTED]')
    return re.sub(r'(postgres(?:ql)?(?:\+\w+)?://)[^\s/@]+:[^\s/@]+@',r'\1[REDACTED]@',s)
def check_cmd(c,d):
    d.mkdir(parents=True,exist_ok=True)
    xml=d/(c['id']+'.xml'); log=d/(c['id']+'.log')
    if xml.exists(): xml.unlink()
    env=os.environ.copy(); env['IMS_JUNIT_PATH']=str(xml)
    argv=[sys.executable,'-m','pytest',*c['args'],f'--junitxml={xml}'] if c['kind']=='pytest' else c['argv']
    out={'id':c['id'],'argv':argv,'started':now(),'passed':False}
    try:
        p=subprocess.run(argv,cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,errors='replace',timeout=1800)
        log.write_text(redact(p.stdout)); out['exit_code']=p.returncode
        if p.returncode: stop(f'command exit {p.returncode}')
        if c['kind'] in ('pytest','junit-command'): out['test_count']=check_xml(xml)
        out['passed']=True
    except (OSError,RuntimeError,ET.ParseError,ValueError,subprocess.TimeoutExpired) as e:
        out['error']=str(e)
        if not log.exists(): log.write_text(redact(str(e)))
    out.update(log=str(log.relative_to(RUN)),log_sha256=digest(log),finished=now())
    if xml.exists(): out.update(junit=str(xml.relative_to(RUN)),junit_sha256=digest(xml))
    return out

def artifact_checks(i):
    result=[]
    for rel in spec(i)['artifacts']:
        p=ROOT/rel
        tracked=subprocess.run(['git','ls-files','--error-unmatch',rel],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
        ok=p.is_file() and not p.is_symlink() and p.stat().st_size>0 and tracked
        result.append({'path':rel,'passed':ok,'sha256':digest(p) if ok else None})
    return result

def execute(i,mode):
    head=clean_head(); policy=policy_digest()
    if mode!='ci':
        for j in range(i): approval(j,head,policy)
    if mode=='preflight': indices=range(i)
    else: indices=range(i+1)
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    d=RUN/f'reports/G{i:02d}/{head}/{stamp}'
    checks=[]; artifacts=[]
    for j in indices:
        artifacts.extend(artifact_checks(j))
        for c in spec(j)['commands']:
            if c['retained'] or (mode!='preflight' and j==i):
                result=check_cmd(c,d/f'phase{j:02d}'); checks.append(result)
                print(f"{result['id']}: {'PASS' if result['passed'] else 'FAIL'}",flush=True)
                if not result['passed']: print('  '+result.get('error',''),flush=True)
    same=clean_head()==head and policy_digest()==policy
    passed=same and all(x['passed'] for x in checks+artifacts)
    report={'phase':f'{i:02d}','mode':mode,'commit':head,'policy_sha256':policy,'created':now(),'checks':checks,'artifacts':artifacts,'automated_pass':passed,'human_review':'PENDING','note':'Automated checks do not establish semantic acceptance or reviewer identity.'}
    path=d/'report.json'; save(path,report)
    if mode=='verify': save(RUN/f'latest/G{i:02d}.json',{'path':str(path.relative_to(RUN))})
    print(f'{mode.upper()}: {"PASS" if passed else "FAIL"}; {path.relative_to(ROOT)}')
    if not passed: stop('Mandatory automation/evidence failed')

def approve(i, reviewer, ref):
    if not reviewer.strip() or not ref.strip(): stop('Actual human reviewer and external review reference required')
    head=clean_head(); policy=policy_digest()
    for j in range(i): approval(j,head,policy)
    p=RUN/load(RUN/f'latest/G{i:02d}.json')['path']; r=load(p)
    if r['mode']!='verify' or r['phase']!=f'{i:02d}' or r['commit']!=head or r['policy_sha256']!=policy or not r['automated_pass']: stop('Run verify successfully on current commit first')
    for c in r['checks']:
        for k in ('log','junit'):
            if c.get(k) and digest(RUN/c[k])!=c[k+'_sha256']: stop('Verification evidence modified')
    save(RUN/f'approvals/G{i:02d}.json',{'phase':f'{i:02d}','commit':head,'report':str(p.relative_to(RUN)),'report_sha256':digest(p),'reviewer':reviewer,'review_ref':ref,'recorded':now(),'note':'Local record; verify identity externally through protected review.'})
    print(f'G{i:02d}: approval recorded; external review identity is not authenticated by this tool.')

def status():
    head=git('rev-parse','HEAD'); policy=policy_digest(); blocked=False
    for i in range(14):
        try:
            if blocked: stop('earlier gate unapproved or invalid')
            approval(i,head,policy); state='APPROVED (historical; preflight reruns retained checks)'
        except (RuntimeError,OSError,KeyError,ValueError) as e:
            state=f'NOT APPROVED: {e}'; blocked=True
        print(f'G{i:02d}: {state}')

def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='mode',required=True)
    for mode in ['preflight','verify','ci','approve']:
        q=sub.add_parser(mode); q.add_argument('--phase',required=True)
        if mode=='approve': q.add_argument('--reviewer',required=True); q.add_argument('--review-ref',required=True)
    sub.add_parser('status'); args=p.parse_args()
    try:
        if args.mode=='status': status()
        elif args.mode=='approve': approve(phase(args.phase),args.reviewer,args.review_ref)
        else: execute(phase(args.phase),args.mode)
    except (RuntimeError,OSError,KeyError,ValueError,subprocess.CalledProcessError) as e:
        print('BLOCKED:',e,file=sys.stderr); return 1
    return 0
if __name__=='__main__': sys.exit(main())
