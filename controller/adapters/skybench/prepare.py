from pathlib import Path
import os,json,sys,shutil
w,d,t=(Path(os.environ[k]) for k in ('W','D','T'))
base=w/'bench'
sys.path.insert(0,str(base/'benchmarks/work-profiles-v1'))
import catalog
doc=json.loads((t/'fixtures.json').read_text())
assert doc['image']==os.environ['BENCH_IMAGE']
out=doc['fixtures']
for name,f in list(out.items()):
 if name=='dummy':del out[name];continue
 dest=d/'projects'/name
 if not dest.exists():shutil.copytree(base/'public'/f['family']/name,dest)
 assert f['tree']==catalog.tree(dest),name
shutil.copyfile(base/'benchmarks/practical/grade.py',d/'grader.py')
dest=d/'projects/click'
if not dest.exists():
 shutil.copytree(base/'public/click/regressions',dest)
 (dest/'check.py').write_text("import sys,os\nos.environ['PYTHONPATH']='src'\nos.execv(sys.executable,[sys.executable,'-B','-m','pytest','-q','-p','no:cacheprovider','tests/test_regressions.py'])\n")
out['click']=dict(family='click',brief=(dest/'TASK.md').read_text(),tree=catalog.tree(dest),scope=sorted('src/click/'+s+'.py' for s in ['core','types','parser','formatting']),public=['python3','-B','check.py'])
p=w/'fixtures.json'
if p.exists():assert doc==json.loads(p.read_bytes())
else:p.write_text(json.dumps(doc,ensure_ascii=False,indent=2))
print('Verified',len(out),'Skybench tasks')
