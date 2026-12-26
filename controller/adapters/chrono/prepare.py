from pathlib import Path
import os,json,sys,subprocess,tempfile,shutil
w,d,t=(Path(os.environ[k]) for k in ('W','D','T'))
root=w/'bench';sys.path[:0]=[str(t),str(root)]
import catalog
from run_bench import materialize_level,audit_workspace_isolation,LEVEL_SPECS
from adapters import build_agent_prompt
from frozen import private_marker
ref={'image':os.environ['BENCH_IMAGE']}
commit='db00ada748bb73e28ebc23dc0c1938e92b560238'

assert len(LEVEL_SPECS)==8
assert not (w/'registration.json').exists()
out={}
command='python3 -B -m unittest -v tests/test_legacy.py tests/test_visible.py'
pins=command.split()[-2:]
for level,spec in LEVEL_SPECS.items():
 dest=d/'projects'/level
 with tempfile.TemporaryDirectory(dir=d/'tmp') as tmp:
  refdir=materialize_level(level,Path(tmp)/'pristine')
  if not dest.exists():shutil.copytree(refdir,dest)
  assert catalog.tree(refdir)==catalog.tree(dest)
 assert not audit_workspace_isolation(spec,dest)
 tree=catalog.tree(dest)
 allsource=sorted(k for k in tree if k.startswith('chronoledger/') and k.endswith('.py'))
 assert set(tree)=={*allsource,'TASK.md',*pins}
 # Every task uses the complete set of existing package modules. No selection by solution or private test.
 assert all(not private_marker((dest/q).read_text()) for q in tree)
 brief=build_agent_prompt(level)
 assert command in brief
 lim=900 if spec.tier=='A0' else 1800 if spec.tier=='A1' else 2700
 out[level]=dict(family='chronoledger',tier=spec.tier,brief=brief,tree=tree,scope=allsource,public=command.split(),pins=pins,timeout_s=lim)
assert len({tuple(f['scope']) for f in out.values()})==1
for n,nfiles in [('dummy',1),('dummywide',len(allsource))]:
 ds=d/'projects'/n
 for sub in ('tests','chronoledger'):(ds/sub).mkdir(parents=True,exist_ok=True)
 (ds/'TASK.md').write_text('Change chronoledger/a.py to contain the line VALUE=1 only. Run '+command+'.')
 (ds/'tests/test_legacy.py').write_text('import unittest\nclass Legacy(unittest.TestCase):\n def test_noop(self): self.assertTrue(True)\n')
 (ds/'tests/test_visible.py').write_text('import unittest\nfrom chronoledger.a import VALUE\nclass Smoke(unittest.TestCase):\n def test_wire(self): self.assertEqual(VALUE,1)\n')
 names=['chronoledger/a.py']+['chronoledger/f%02d.py'%k for k in range(nfiles-1)]
 for name in names:(ds/name).write_text('VALUE=0\n')
 out[n]=dict(family='dummy',tier='dummy',brief=(ds/'TASK.md').read_text(),tree=catalog.tree(ds),scope=names,public=command.split(),pins=pins,timeout_s=180)
doc=dict(fixtures=out,image=ref['image'],commit=commit)
p=w/'fixtures.json';s=json.dumps(doc,ensure_ascii=False,indent=2)+'\n'
if p.exists():assert p.read_text()==s
else:p.write_text(s)
print('frozen inputs',len(LEVEL_SPECS),'all modules',len(allsource),'max total bytes',max(sum((d/'projects'/n/k).stat().st_size for k in f['tree']) for n,f in out.items()))
