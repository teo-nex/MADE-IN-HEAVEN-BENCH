"""Private grader. Candidate programs only run in a disposable, offline container."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path
from catalog import SUITE,grade_data,hidden_program,oracle,prepare

def evaluate(n,p,image):
    if SUITE[n] in ('analytics','research','3d'):return grade_data(n,p),'data'
    args=['docker','run','--rm','--init','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','96','--memory','512m','--cpus','1','--tmpfs','/tmp:rw,size=32m','--user',f'{os.getuid()}:{os.getgid()}','-v',str(p.resolve())+':/work:ro','-w','/work','--entrypoint','python3','-i',image,'-B','-']
    cp=subprocess.run(args,input=hidden_program(n),text=True,capture_output=True,timeout=45)
    if cp.returncode in (125,126,127):raise RuntimeError('container unavailable '+cp.stderr[-280:])
    return cp.returncode==0,(cp.stderr or cp.stdout)[-550:]
def qualify(image):
    passed=[]
    for n in SUITE:
        with tempfile.TemporaryDirectory() as td:
            repo=Path(td)/'workspace';prepare(n,repo)
            assert not evaluate(n,repo,image)[0],(n,'negative control accepted')
            oracle(n,repo)
            ok,detail=evaluate(n,repo,image);assert ok,(n,'positive control failed',detail)
            passed.append(n)
    return passed
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--image',required=True);a.add_argument('--qualify',action='store_true');a.add_argument('--task');a.add_argument('--repo',type=Path);v=a.parse_args()
    if v.qualify:print(json.dumps(qualify(v.image)))
    else:
        ok,detail=evaluate(v.task,v.repo,v.image);print(json.dumps({'accepted':ok,'detail':detail}));raise SystemExit(0 if ok else 1)
