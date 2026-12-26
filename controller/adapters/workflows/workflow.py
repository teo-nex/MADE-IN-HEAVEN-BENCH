"""Synthetic tasks. Chapters uses a real two-turn thread, two policies and a byte comparison."""
import runner as r
import os,sys,json,shutil,tempfile,subprocess,time
from pathlib import Path
cases=r.w/'bench/benchmarks/personal-workflows-v1'
def hidden(n,repo):
    with tempfile.TemporaryDirectory(dir=r.d/'tmp') as tmp:
        p=Path(tmp)
        shutil.copytree(cases,p/'suite')
        shutil.copytree(repo,p/'delivery')
        result=r.project_tools.run(p,['python3','-IB','suite/grade.py',n,'/work/delivery'])
        if result['exit'] not in (0,1):raise RuntimeError('workflow grader unavailable')
        return result['exit']==0 and result['output'].strip()=='PASS'
r.hidden=hidden
parent=r.parent
def chapter_parent(slot,a,env,port,policy,q,f):
    """Reuse the normal parent's flags, loopback meter and MCP setup."""
    orig=subprocess.run
    def execute(cmd,*args,**kw):
        if cmd[:2]==[r.codex,'exec']:
            cmd=list(cmd)
            cmd.remove('--ephemeral')
            if 'thread' in f:
                kw['env']['CODEX_HOME']=f['home']
                cmd[-1:]=['resume',f['thread'],'-']
        return orig(cmd,*args,**kw)
    # Only the runner's subprocess module is proxied. The meter remains unmodified.
    class Proxy:
        def __getattr__(self,k):return execute if k=='run' else getattr(subprocess,k)
    r.subprocess=Proxy()
    try:return parent(slot,a,env,port,policy,q,f)
    finally:r.subprocess=subprocess
def thread(slot):
    return next((e['thread_id'] for e in r.rows(slot/'stdout') if e['type']=='thread.started'),None)
def smoke():
    for a in ('clean','sky'):
        # Synthetic transport test. The answer is irrelevant, only thread continuity is checked.
        r.parent=chapter_parent
        tag='probe-'+str(time.time_ns())
        f=r.doc['fixtures']['chapters']
        for k in ('first','second'):
            uid=tag+'-'+k+'-'+a
            slot=r.d/'slots'/uid
            r.run(uid,'chapters',a,True)
            if k=='first':f.update(thread=thread(slot),home=str(slot/'home/codex'))
            else:
                assert f['thread'] and thread(slot)==f['thread'] and (slot/'calls.jsonl').is_file(),slot
                print('resumed',a)
        f.pop('thread');f.pop('home')
def main(uid,n,a):
    if n!='chapters':return r.run(uid,n,a)
    r.parent=chapter_parent
    group=r.d/'slots'/uid;group.mkdir()
    first=r.d/'slots'/('first-'+uid)
    initial=r.run(first.name,n,a)
    turns=[initial];folders=[first]
    same=False
    if initial['strict'] and thread(first):
        prev=(first/'repo/chapters.txt').read_bytes()
        dest=r.d/'projects/chapters-followup'
        dest.mkdir(exist_ok=True)
        for k in ('chapters.txt','TASK.md','talk.vtt'):shutil.copyfile(first/'repo'/k,dest/k)
        (dest/'check.py').write_text("import json,pathlib\nassert isinstance(json.loads(pathlib.Path('chapters.json').read_text()),list)\n")
        msg=(cases/'chapters.followup').read_text()+'\nThis new request extends TASK.md. Run python3 -B check.py.'
        r.doc['fixtures']['chapters-followup']=dict(family='workflows',tree=r.catalog.tree(dest),scope=['chapters.json'],public=['python3','-B','check.py'],brief=msg,thread=thread(first),home=str(first/'home/codex'))
        second=r.d/'slots'/('second-'+uid)
        turns.append(r.run(second.name,'chapters-followup',a))
        folders.append(second)
        same=thread(first)==thread(second) and (second/'repo/chapters.txt').read_bytes()==prev
    (group/'calls.jsonl').write_bytes(b''.join((p/'calls.jsonl').read_bytes() for p in folders if (p/'calls.jsonl').exists()))
    row=dict(uid=uid,task=n,arm=a,mock=False,turns=len(turns),continuity=same,strict=same and all(v['strict'] for v in turns),seconds=sum(v['seconds'] for v in turns),rc=max(v['rc'] for v in turns))
    for k in ['within','protocol','hidden','public']:row[k]=len(turns)==2 and all(v[k] for v in turns)
    r.save(group/'result.json',row)
if __name__=='__main__':
    if sys.argv[1:]==['--smoke']:smoke()
    else:main(*sys.argv[1:])
