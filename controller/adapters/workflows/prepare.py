from pathlib import Path
import os,json,sys,shutil
w,d,t=(Path(os.environ[k]) for k in ('W','D','T'))
base=w/'bench/benchmarks'
sys.path.insert(0,str(base/'work-profiles-v1'))
import catalog
cases=base/'personal-workflows-v1'
out={}
for p in sorted(cases.glob('*.outputs')):
    n=p.stem
    scope=p.read_text().splitlines()
    dest=d/'projects'/n
    if not dest.exists():shutil.copytree(cases/n,dest)
    check='from pathlib import Path\nfor f in '+repr(scope)+': assert Path(f).is_file() and Path(f).stat().st_size\n'
    (dest/'check.py').write_text(check)
    out[n]=dict(family='workflows',brief=(dest/'TASK.md').read_text()+'\nRun python3 -B check.py to verify file presence.',tree=catalog.tree(dest),scope=scope,public=['python3','-B','check.py'])
doc={'fixtures':out,'image':os.environ['BENCH_IMAGE']}
p=w/'fixtures.json'
if p.exists():assert doc==json.loads(p.read_bytes())
else:p.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
print('Verified',len(out),'synthetic workflow inputs')
