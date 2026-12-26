"""Author-owned task bank. Only prepared project files and the brief go to the client."""
import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path
import geometry_tasks as geom
import refactor_tasks as ref
import app_tasks as app
import data_tasks as data
import research_tasks as research

GROUPS={'3d':geom.NAMES,'refactor':tuple(ref.CASES),'application':tuple(app.BRIEFS),'analytics':tuple(data.TASKS),'research':tuple(research.CASES)}
SUITE={n:g for g,ns in GROUPS.items() for n in ns}
def public_check(n):
    g=SUITE[n]
    if g=='refactor':return ref.public(n)
    if g=='application':return app.check(n)
    if g=='3d':return "import json\ns=json.load(open('scene.gltf'));assert s['asset']['version']=='2.0' and s['meshes'] and s['nodes'] and s['buffers']\n"
    if g=='analytics':return "import json,csv\nr=json.load(open('result.json'));names={x["+repr(data.TASKS[n][1])+"] for x in csv.DictReader(open('records.csv'))};assert set(r)==names and all(type(v) is int for v in r.values())\n"
    keys=list(research.CASES[n][1])
    return "import json\nr=json.load(open('report.json')); assert set(r)==set("+repr(keys)+") and all(isinstance(v,dict) and 'value' in v and isinstance(v.get('sources'),list) and v['sources'] for v in r.values())\n"
def spec(n):
    g=SUITE[n]
    if g=='refactor':
        o,m,_=ref.CASES[n];return [f'click/{o}.py',f'click/{m}.py']
    return [{'3d':'scene.gltf','application':'app.py','analytics':'result.json','research':'report.json'}[g]]
def prepare(n,root):
    root.mkdir(exist_ok=False,parents=True)
    family=SUITE[n];mod={'3d':geom,'application':app,'refactor':ref,'analytics':data,'research':research}[family]
    brief=mod.fixture(n,root)+'\nThe public check command is python3 -B check.py.'
    (root/'check.py').write_text(public_check(n));(root/'TASK.md').write_text(brief+'\n')
    return brief
def oracle(n,p):
    g=SUITE[n];f=p/spec(n)[0]
    if g=='3d':f.write_text(json.dumps(geom.reference(n)))
    elif g=='analytics':f.write_text(json.dumps(data.build(n)[1]))
    elif g=='research':f.write_text(json.dumps({k:{'value':v,'sources':s} for k,(v,s) in research.CASES[n][1].items()}))
    elif g=='refactor':ref.oracle(n,p)
    else:f.write_text(Path(__file__).with_name('oracle_app.py').read_text()+'\nrun('+repr(n)+','+repr(app.FIELDS[n])+')\n')
def hidden_program(n):
    g=SUITE[n]
    if g=='application':return app.check(n,True)
    if g=='refactor':return ref.hidden(n)
    raise ValueError(n)
def grade_data(n,p):
    try:v=json.loads((p/spec(n)[0]).read_bytes())
    except (ValueError,OSError):return False
    return {'3d':geom.grade,'analytics':data.valid,'research':research.valid}[SUITE[n]](n,v)
def tree(p):
    return {f.relative_to(p).as_posix():hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file() and all(k not in ('.sky-agent','.codex','__pycache__','.pytest_cache') for k in f.relative_to(p).parts)}
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('action',choices=['list','prepare']);a.add_argument('name',nargs='?',choices=list(SUITE));a.add_argument('dest',nargs='?',type=Path);args=a.parse_args()
    if args.action=='list':print(json.dumps(GROUPS,indent=2))
    else:print(prepare(args.name,args.dest))
