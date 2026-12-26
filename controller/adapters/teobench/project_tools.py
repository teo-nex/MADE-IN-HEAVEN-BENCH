import hashlib, json, os, subprocess, sys
from pathlib import Path

D = Path(__file__).resolve().parent
IMAGE=json.loads((D.parent/'fixtures.json').read_text())['image']
PUBLIC = ['python3','-B','check.py']
def docker(repo, args, writable=False):
    return ['docker','run','--rm','--init','--network','none','--cap-drop','ALL','--security-opt','no-new-privileges','--read-only','--pids-limit','256','--memory','1400m','--cpus','2','--user',f'{os.getuid()}:{os.getgid()}','--tmpfs','/tmp:rw,exec,size=200m','-e','HOME=/tmp','-e','PYTHONPATH=/work/src','-e','PYTHONDONTWRITEBYTECODE=1','-e','PYTEST_DISABLE_PLUGIN_AUTOLOAD=1','-v',str(repo)+':/work:'+('rw' if writable else 'ro'),'-w','/work','--entrypoint',args[0],IMAGE,*args[1:]]
def run(repo, args, writable=False):
    p=subprocess.run(docker(repo,args,writable),capture_output=True,text=True,timeout=150)
    out=p.stdout+p.stderr
    return {'exit':p.returncode,'output':out if len(out)<22000 else out[:13000]+'\n[truncated]\n'+out[-6000:]}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def promote(slot):
    sys.path.insert(0,str(D))
    from public48 import receipt as check_receipt
    allowed=json.loads((slot/'files.json').read_text())
    repo=slot/'repo'
    for result in sorted((slot/'install/runs').glob('run-*/RESULT.json'),key=lambda f:f.stat().st_mtime,reverse=True):
        obj=json.loads(result.read_text())
        if not obj.get('ok') or not obj.get('candidate_receipt_sha256'):continue
        _,receipt=check_receipt(result.parent.resolve(strict=True),obj['candidate_receipt_sha256'])
        ws=result.parent/'state/prepared/workspace'
        changed={}
        for name,original in allowed.items():
            if name not in receipt['files']:continue
            actual=sha(ws/name)
            if actual!=receipt['files'][name]:raise ValueError('candidate hash mismatch')
            if actual!=original:changed[name]=actual
        if not changed:continue
        if any((sha(repo/name) if (repo/name).is_file() else None) not in (allowed[name],after) for name,after in changed.items()):raise ValueError('baseline drift')
        for name in changed:(repo/name).write_bytes((ws/name).read_bytes())
        if any(sha(repo/name)!=after for name,after in changed.items()):raise ValueError('delivery hash mismatch')
        evidence={'receipt':obj['candidate_receipt_sha256'],'changed_files':changed,'delivery':'verified candidate imported by evaluation harness'}
        (slot/'delivery.json').write_text(json.dumps(evidence))
        return evidence
    raise ValueError('no passing verified candidate')
def serve(slot):
    arm='clean' if slot.name.endswith(('-clean','-bloated')) else 'sky48'
    desc={'run':('Run a shell command to inspect, edit or test the isolated Linux project. cwd /work; Python 3 and pytest are available. Use Python, grep or sed to edit files.',{'command':{'type':'string'}}),'public_check':('Run the project acceptance check in the saved project.',{}),'deliver_candidate':('Import the latest receipt-verified stock Sky candidate into the checkout, without changing its contents.',{})}
    names=['run'] if arm in ('personal','clean') else ['public_check']+(['deliver_candidate'] if arm=='sky48' else [])
    if arm=='clean' and (slot/'lookup-settings.json').is_file():
        cfg=json.loads((slot/'lookup-settings.json').read_text())['spec']
        desc['lookup']=(cfg['description'],cfg['parameters']['properties']);names.append('lookup')
        sys.path.insert(0,str(D))
        import trusted
    for line in sys.stdin:
        m=json.loads(line)
        if 'id' not in m:continue
        method=m.get('method')
        if method=='initialize':result={'protocolVersion':m['params']['protocolVersion'],'capabilities':{'tools':{}},'serverInfo':{'name':'project','version':'1'}}
        elif method=='tools/list':result={'tools':[{'name':n,'description':desc[n][0],'inputSchema':{'type':'object','properties':desc[n][1],'required':list(desc[n][1]),'additionalProperties':False}} for n in names]}
        elif method=='tools/call':
            try:
                n=m['params']['name'];args=m['params'].get('arguments',{});assert n in names and set(args)==set(desc[n][1])
                if n=='lookup':out=trusted.run(slot,args,'mcp')
                elif n=='run':
                    command=args['command'];assert isinstance(command,str) and 0<len(command)<30000
                    out=run(slot/'repo',['/bin/sh','-c',command],True)
                elif n=='deliver_candidate':out=promote(slot)
                else:out=run(slot/'repo',json.loads((slot/'public.json').read_bytes()))
                result={'content':[{'type':'text','text':json.dumps(out)}],'isError':False}
            except Exception as e:result={'content':[{'type':'text','text':str(e)[:500]}],'isError':True}
        else:result={}
        print(json.dumps({'jsonrpc':'2.0','id':m['id'],'result':result}),flush=True)
if __name__=='__main__':serve(Path(sys.argv[1]).resolve())
