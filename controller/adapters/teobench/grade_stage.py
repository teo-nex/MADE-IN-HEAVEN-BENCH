from pathlib import Path
import json,sys,subprocess
from trusted import read,validate
w=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(w/'bench'))
from teobench.evaluate import grade
base=w/'bench/Easy-Bench'
def evaluate(n,repo,f,slot):
 name=f['scope'][0];p=repo/name
 failed=dict(strict_pass=False,semantic_pass=False,passed_cases=0,total_cases=50 if n.startswith('C') else 12 if n.startswith('S') else 1,error='no_submission')
 if n.startswith('dummy'):
  ok=p.is_file() and p.read_text().strip()=='OK'
  if n=='dummylookup':
   h=validate(slot,f['lookup'],{'start':{'next':'end','amount':3},'end':{'next':None,'amount':5}})
   ok=ok and [x['arguments']['id'] for x in h]==['start','end'] and all(x['ok'] for x in h)
  return dict(failed,strict_pass=ok,semantic_pass=ok,passed_cases=int(ok),error=None if ok else 'dummy')
 hist=[]
 if n!='E01':
  task=next(row for row in map(json.loads,(base/'tasks/tasks.jsonl').read_text().splitlines()) if row['id']==n)
  accept=read(base/'tasks/answers.json')[n]
  if task['family']=='tools':hist=validate(slot,f['lookup'],accept['catalog'])
  if 'cases' in accept:failed['total_cases']=len(accept['cases'])
 if p.is_symlink() or not p.is_file() or p.stat().st_nlink!=1 or p.stat().st_size>1000000:return failed
 try:text=p.read_text(encoding='utf-8-sig')
 except UnicodeError:return dict(failed,error='encoding')
 if n=='E01':
  result=subprocess.run([sys.executable,'-IB',base/'extensions/event-timeline/grade.py',p],capture_output=True,timeout=25)
  assert (result.returncode,result.stdout.strip()) in ((0,b'PASS'),(1,b'FAIL'))
  ok=result.returncode==0
  return dict(failed,strict_pass=ok,semantic_pass=ok,passed_cases=int(ok),error=None)
 verdict=grade(task,text,accept,hist)
 if task['family']=='tools':verdict['lookups']=len(hist)
 if verdict.get('error'):verdict['error']=verdict['error'].split(':',1)[0]
 return verdict
