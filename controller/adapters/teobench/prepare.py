from pathlib import Path
import hashlib,json,os,sys,subprocess
w,d,t=(Path(os.environ[k]) for k in ('W','D','T'))
sys.path.insert(0,str(t))
import catalog
root=w/'bench';base=root/'Easy-Bench'
ref={'image':os.environ['BENCH_IMAGE']}
commit='42a954b8e09b82ccaac0245d976c35aefdebd235'
tasks=[json.loads(i) for i in (base/'tasks/tasks.jsonl').read_text().splitlines()]
assert len(tasks)==30 and len(set(k['id'] for k in tasks))==30
ext=base/'extensions/event-timeline/public'
tasks.append({'id':'E01','family':'extension','title':'Event Timeline','prompt':(ext/'README.md').read_text()})
answer=lambda name:"from pathlib import Path\nx=Path("+repr(name)+").read_text(encoding='utf-8')\nassert 0<len(x.strip())<=200000\n"
checks={'code':"import ast\nassert any(isinstance(i,ast.FunctionDef) and i.name=='solve' for i in ast.parse(x).body)\n",'sql':"assert not x.strip().startswith('```')\n",'json':"import json\njson.loads(x)\n"}
out={}
for task in tasks:
 n=task['id'];family=task['family'];dest=d/'projects'/n;dest.mkdir(exist_ok=True)
 sf=family if family in ('code','sql') else 'json'
 name={'code':'answer.py','sql':'query.sql','json':'answer.json'}[sf]
 instruction=f"Complete the task in TASK.md. Put the exact requested answer, with no markdown or commentary, into {name}. Run python3 -B check.py for a format check. "
 if family=='tools':instruction+='Use the lookup tool, one call at a time, before writing the answer. Follow only the returned next field. Never mix lookup with other tool calls. '
 brief=instruction+'\n\n'+task['prompt']
 (dest/'TASK.md').write_text(brief)
 (dest/'check.py').write_text(answer(name)+checks[sf]+"print('FORMAT OK')\n")
 if n=='E01':(dest/'logs.json').write_bytes((ext/'logs.json').read_bytes())
 assert set(catalog.tree(dest))==({'TASK.md','check.py','logs.json'} if n=='E01' else {'TASK.md','check.py'})
 out[n]=dict(family=family,brief=brief,tree=catalog.tree(dest),scope=[name],public=['python3','-B','check.py'],title=task['title'],**({'lookup':{'task':n,'max':task['max_rounds'],'spec':task['tools'][0]}} if family=='tools' else {}))
for name,lookup in [('dummy',False),('dummylookup',True)]:
 ds=d/'projects'/name;ds.mkdir(exist_ok=True)
 (ds/'TASK.md').write_text("Create answer.md containing OK. Run python3 -B check.py.")
 (ds/'check.py').write_text(answer('answer.md')+"assert x.strip()=='OK'\n")
 out[name]=dict(family='dummy',brief=(ds/'TASK.md').read_text(),tree=catalog.tree(ds),scope=['answer.md'],public=['python3','-B','check.py'])
 if lookup:out[name]['lookup']={**out['T01']['lookup'],'task':'dummylookup','max':3}
doc=dict(fixtures=out,image=ref['image'],commit=commit)
p=w/'fixtures.json';s=json.dumps(doc,ensure_ascii=False,indent=2)+'\n'
if p.exists():assert p.read_text()==s
else:p.write_text(s)
print('frozen public task files ready',len(tasks),'first+last',tasks[0]['id'],tasks[-1]['id'],'longest',max(len(f['brief']) for f in out.values()))
