"""Frozen, paired pass@1 lanes. Only --measure sends live requests."""
from pathlib import Path
import json,sys,os,shutil,hashlib,subprocess,fcntl,random,time
here=Path(__file__).resolve().parent
suites=here.parent/'suites'
sys.path.insert(0,str(suites/'longhaul'))
from metrics import usage
root=Path(os.environ['D'])/'core'
image='sha256:8c82e8e9316d111d2d07dd058e48509cbb82d44f01419e8d0c27960478068003'
paths={'workflows':suites,'skybench':suites,'teobench':suites/'benchmarks/TeoBench','chrono':suites/'chronoledger'}
def save(p,obj):
 tmp=p.with_suffix('.part')
 tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
 tmp.replace(p)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def render(family,live,smoke):
 w=root/family
 d=w/'run'
 t=w/'tools'
 for sub in [t,d/'bin',d/'slots',d/'tmp',d/'projects',w/'materials']:sub.mkdir(parents=True,exist_ok=True)
 lock=(w/'lock').open('a')
 fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 # A new checkout must not overwrite pinned tools or fixtures on resume.
 sources={p.name:p for src in [here/'adapters/common',*([here/'adapters/skybench'] if family=='workflows' else []),here/'adapters'/family] for p in src.iterdir() if p.is_file()}
 if (w/'plan.json').exists():
  old=json.loads((w/'plan.json').read_bytes())['pins']
  incoming={name:digest(p) for name,p in sources.items() if name.endswith('.py')}
  existing={p.name:digest(p) for p in t.glob('*.py')}
  if incoming!={k:v for k,v in old.items() if k.endswith('.py')} or existing!=incoming or digest(here/'docker')!=old['docker']:
   raise RuntimeError('adapter drift before staging, use a fresh HEAVEN_RUN')
 def link(p,src):
  if not p.exists():p.symlink_to(src)
  assert p.samefile(src)
 link(w/'bench',paths[family])
 for key in ('STOCK','SKY_FREEHAND_PACKAGE','TTBRIDGE'):
  p=Path(os.environ[key])
  link(w/'materials'/p.name,p)
 if family=='skybench':link(w/'materials/room.original.py',here/'adapters/skybench/room.original.py')
 env=dict(os.environ,W=str(w),T=str(t),D=str(d),BENCH_IMAGE=image)
 for name,p in sources.items():shutil.copy2(p,t/name)
 shutil.copy2(here/'docker',d/'bin/docker')
 save(d/'container.json',dict(stage=env['TT_STAGE'],target=env['TT_TARGET'],image=image))
 def run(args,**kw):
  return subprocess.run([sys.executable,'-B',*args],cwd=t,env=env,check=True,**kw)
 meta=json.loads(subprocess.check_output([w/'materials/stock/sky-rs','--version']))
 assert meta['version']=='0.1.0-beta.5.0.10' and meta['source_commit']=='59f5abea5bfe7caa036142738d0e2de910d56d2b'
 run(['prepare.py'])
 fixtures=json.loads((w/'fixtures.json').read_bytes())['fixtures']
 names=sorted(n for n in fixtures if not n.startswith('dummy'))
 random.Random(37).shuffle(names)
 if family=='chrono': names=sorted(names)
 if family=='workflows':names=sorted(names,key=lambda n:n=='chapters')
 if family=='skybench':names=[n for n in names if n!='click']+['click']
 assert len(names)=={'chrono':8,'skybench':20,'teobench':31,'workflows':5}[family]
 steps=[dict(uid=f'{family}-{n}-{a}',task=n,arm=a) for i,n in enumerate(names) for a in (('clean','sky') if i%2==0 else ('sky','clean'))]
 pins={p.name:digest(p) for p in [w/'fixtures.json',d/'bin/docker',w/'materials/stock/sky-rs',Path(shutil.which('codex')).resolve(),*t.glob('*.py')]}
 plan=dict(pins=pins,steps=steps,image=image,limit_usd=35)
 if (w/'plan.json').exists():assert plan==json.loads((w/'plan.json').read_bytes()),'plan drift'
 else:save(w/'plan.json',plan)
 run(['-c',"""import runner,tempfile,shutil
with tempfile.TemporaryDirectory(dir=runner.d/'tmp') as tmp:
 p=runner.Path(tmp)
 out=runner.project_tools.run(p,['/bin/sh','-c','echo smoke > probe'],True)
 assert out['exit']==0 and (p/'probe').read_text().strip()=='smoke',out
 assert runner.project_tools.run(p,['cat','probe'])['output']=='smoke\\n'
 print('ready',runner.w.name,runner.wire.models())"""])
 if family=='teobench':
  run(['-c',"import runner;from teobench.sandbox import doctor;print(doctor())"])
 if smoke and family=='workflows':run(['workflow.py','--smoke'])
 if smoke and family in ('chrono','teobench'):
  for a in ['clean','sky']:
   n='dummylookup' if family=='teobench' else 'dummywide'
   uid='control-'+str(time.time_ns())+'-'+a
   run(['runner.py',uid,n,a,'mock'],stdout=subprocess.DEVNULL)
   assert json.loads((d/'slots'/uid/'result.json').read_bytes())['strict'],uid
   print('mock ok',uid)
 if not live:return
 missing=0;total=0
 for step in steps:
  uid=step['uid']
  slot=d/'slots'/uid
  if not slot.exists():
   assert total<plan['limit_usd']*10**9 and missing<3,'review cost or traffic before resuming'
   if {p.name:digest(p) for p in t.glob('*.py')}!={k:v for k,v in pins.items() if k.endswith('.py')}:
    raise RuntimeError('adapter drift during run, preserved existing results')
   print('START',uid,flush=True)
   run(['workflow.py' if family=='workflows' else 'runner.py',uid,step['task'],step['arm']],stdout=subprocess.DEVNULL)
  if not (slot/'result.json').exists():raise RuntimeError('preserved incomplete attempt '+uid)
  row=json.loads((slot/'result.json').read_bytes())
  assert not row['mock'] and row['uid']==uid
  calls=slot/'calls.jsonl'
  u=usage(list(map(json.loads,calls.read_text().splitlines())) if calls.is_file() else [])
  total+=u['total'].get('nano',0)
  missing=0 if u['total'].get('input') else missing+1
  print('DONE',uid,row['strict'],row['seconds'],u['complete'],flush=True)
 print('END',family)
if __name__=='__main__':
 assert len(sys.argv) in (2,3) and sys.argv[1] in paths and sys.argv[2:] in ([],['--measure'],['--smoke'])
 render(sys.argv[1],'--measure' in sys.argv,'--smoke' in sys.argv)
