#!/usr/bin/env python3
"""MADE IN HEAVEN BENCH. No model traffic without an explicit run."""
import argparse, csv, json, os, sys, subprocess, hashlib, io
from pathlib import Path
from collections import Counter,defaultdict
from datetime import datetime, timezone
BASE=Path(__file__).resolve().parent
S=BASE/'suites'
sys.path.insert(0,str(S/'longhaul'))
from suite import NAMES
from metrics import usage,decision
ROOT=Path(os.environ.get('HEAVEN_RUN',Path.home()/'.heaven-bench/round1')).resolve()
ARMS=('clean','sky')
LABELS={'clean':'Codex Solo','sky':'Sky 5.0.10'}
LANES=['teobench','skybench','chrono','workflows','long']
EXTERNAL={'terminal-bench':'Harbor + Docker','featurebench-lite':'FeatureBench v1.1 + образ задания','swe-multilingual':'SWE-bench + Docker','swe-fficiency':'SWE-fficiency + выделенный Linux'}
def require(b,msg):
    if not b: raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def write(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_name(p.name+f'.{os.getpid()}.part')
    t.write_text(s)
    t.replace(p)
def inventory():
    rows=[]
    for p in sorted((S/'public').glob('*/*/TASK.md')):
        group=p.parent.parent.name
        n=p.parent.name
        if group=='teobench' and n=='event-timeline':n='E01'
        if group=='click':n='click'
        lane='external' if group in EXTERNAL else 'teobench' if group=='teobench' else 'skybench'
        rows.append((lane,group,n,0,p))
    for p in sorted((S/'benchmarks/personal-workflows-v1').glob('*/TASK.md')):
        rows.append(('workflows','workflows',p.parent.name,0,p))
    sys.path.insert(0,str(S/'chronoledger'))
    from levels.specs import LEVEL_SPECS
    for level in sorted(LEVEL_SPECS):rows.append(('chrono','ChronoLedger',level,0,S/'chronoledger/levels/specs.py'))
    for n in NAMES:
        for i in range(1,5):rows.append(('long','Longhaul',n,i,S/f'longhaul/cases/{n}.py'))
    out=[]
    for lane,group,n,stage,p in rows:
        key=group+'/'+n+('/'+str(stage) if stage else '')
        out.append(dict(id=key,lane=lane,group=group,task=n,stage=stage,source=str(p.relative_to(BASE)),needs=EXTERNAL.get(group,'')))
    require(len(out)==len({r['id'] for r in out})==140,'unexpected inventory')
    require(Counter(r['lane'] for r in out)=={'long':36,'chrono':8,'skybench':20,'teobench':31,'workflows':5,'external':40},'lane count')
    return out
def dump(v):return json.dumps(v,ensure_ascii=False,indent=2)+'\n'
def verify():
    rows=inventory()
    require(rows==read(BASE/'catalog.json'),'stale catalog')
    for src in read(BASE/'sources.json'):
        path=src['path']
        sha=subprocess.check_output(['git','-C',BASE,'rev-parse','HEAD:'+path],text=True).strip()
        require(src['tree']==sha,'wrong source tree '+path)
        subprocess.run(['git','-C',BASE,'diff','--exit-code','HEAD','--',path],check=True)
    for name in ['featurebench-lite','swe-fficiency','swe-multilingual','teobench']:
        key='id' if name=='teobench' else 'instance_id'
        p=S/'benchmarks'/('TeoBench/Easy-Bench/tasks' if name=='teobench' else name)/'tasks.jsonl'
        ids={json.loads(v)[key] for v in p.read_text().splitlines()}
        if name=='teobench':ids.add('E01')
        require(ids=={r['task'] for r in rows if r['group']==name},'public/private task mismatch '+name)
    print('OK · 140 unique units · 100 local · 40 external · source tree pins and public IDs match')
def location(r,a):
    n=r['task'];lane=r['lane']
    if lane=='long':return ROOT/'long/slots'/f"37-{n}-{r['stage']}-{a}"
    return ROOT/'core'/lane/'run/slots'/f'{lane}-{n}-{a}'
def observed(r,a):
    row=dict(id=r['id'],group=r['group'],arm=a,state='blocked' if r['needs'] else 'queued',reason=r['needs'])
    if r['needs']:return row
    folder=location(r,a)
    if not folder.exists():return row
    row.update(state='open')
    long=r['lane']=='long'
    result=folder/('assessment.json' if long else 'result.json')
    if not result.is_file():
        if long and (folder/'result.json').is_file():
            row['reason']='engine_outage' if (folder/'engine-outage').exists() else 'awaiting_assessment'
        return row
    data=read(result)
    require(data['uid']==folder.name and data['arm']==a and data['task']==r['task'] and not data.get('mock'),'mismatched receipt')
    if long:require(data['stage']==r['stage'] and data['seed']==37,'stage mismatch')
    calls=folder/'calls.jsonl'
    traffic=[json.loads(line) for line in calls.read_text().splitlines()] if calls.is_file() else []
    require(not any(c.get('mock') for c in traffic),'mock traffic')
    u=usage(traffic)
    if long:
        from suite import digest,dump as canonical
        require(digest(canonical(traffic).encode())==data['calls_sha'],'ledger changed')
    folders=[folder] if 'turns' not in data else [folder.with_name(pre+folder.name) for pre in ('first-','second-')][:data['turns']]
    forwards=[json.loads(line)['id'] for q in folders if (q/'forward.jsonl').is_file() for line in (q/'forward.jsonl').read_text().splitlines()]
    if sorted(forwards)!=sorted(c['id'] for c in traffic if c.get('sent') is True):u['complete']=False
    if long:require(u==data['usage'],'traffic drift')
    valid=any(c.get('sent') is True and c['role']=='parent' for c in traffic)
    ratings=None
    if long and r['task'] in NAMES[:2]:
        from campaign import blind_id,read_plan
        ticket=blind_id(read_plan(ROOT/'long'),data)
        sheets=[ROOT/'long'/name for name in ('judge1.json','judge2.json')]
        if all(p.is_file() for p in sheets):
            votes=[read(p).get(ticket) for p in sheets]
            if all(votes):ratings=votes
    passed=decision(data,ratings) if long else data['strict']
    artifact=all(data['marks'].values()) if long else all(data[k] for k in ('within','hidden','public','original_pass') if k in data)
    guard=any(c.get('guard') for c in traffic)
    if passed and r['task']=='point-reader':
        f=folder/'repo/FORMAT.md'
        sha=hashlib.sha256(f.read_bytes()).hexdigest()
        require(data['changed'].get('FORMAT.md')==sha,'changed description')
        review=BASE/'reviews'/('point-reader-'+sha+'.json')
        if review.is_file():
            assessment=read(review)
            require(type(assessment['accepted']) is bool and assessment['reason'].strip(),'review missing')
            passed=assessment['accepted']
        else:passed=None
    state='infra' if not valid else 'review' if passed is None else 'pass' if passed else 'fail'
    reason=''
    if state=='fail':
        reason='timeout' if data.get('rc')==124 else 'protocol' if not data['protocol'] else 'grader'
        for f in folder.glob('install/runs/*/RESULT.json'):
            err=read(f).get('error')
            if isinstance(err,str) and err.replace('_','').isalnum() and len(err)<=50:reason=err
    if state=='fail' and reason=='protocol' and any(c.get('exception') in ('TimeoutError','IncompleteRead') for c in traffic):reason='transport'
    if state=='fail' and guard:reason='local_filter'
    if state=='fail' and reason=='protocol' and a=='sky' and not any(c.get('role')=='worker' for c in traffic):reason='no_worker'
    if state=='review':reason='manual'
    if state=='infra':reason='parent not observed'
    if long and (data.get('infrastructure')=='engine_outage' or (folder/'engine-outage').exists()):
        state,reason='infra','engine_outage'
    elif state=='fail' and reason=='grader' and not long and not data.get('within',True) and data.get('changed')=={}:
        reason='no_submission'
    if state=='pass':
        require(data['protocol'] and (long or all(data[k] for k in ('within','hidden','public'))),'invalid pass')
        if a=='sky':require(any(c.get('sent') and c['role']=='worker' for c in traffic),'worker missing')
    return dict(row,state=state,reason=reason,seconds=round(data['seconds'],4),telemetry=u,
                artifact=artifact,protocol=data['protocol'],guard=guard,rc=data['rc'],
                receipt_sha256=hashlib.sha256(result.read_bytes()).hexdigest())
def summary(rows):
    by=defaultdict(list)
    for row in rows:by[row['id']].append(row)
    paired=[];matrix=defaultdict(Counter)
    for k,p in by.items():
        require([r['arm'] for r in p]==list(ARMS),'incomplete pair record')
        if not all(r['state'] in ('pass','fail') for r in p):continue
        paired.extend(p)
        key=('both','clean','sky','neither')[(p[0]['state']=='fail')*2+(p[1]['state']=='fail')]
        for g in (p[0]['group'],'TOTAL'):matrix[g][key]+=1
    costs=[]
    for a in ARMS:
        sel=[r for r in paired if r['arm']==a]
        for role in (['parent'] if a=='clean' else ['parent','worker','total']):
            c=Counter()
            for r in sel:
                u=r['telemetry']
                c.update(u['total'] if role=='total' else u['roles'].get(role,{}))
            costs.append(dict(arm=a,role=role,**dict(c),missing=sum(not x['telemetry']['complete'] for x in sel),
                   seconds=round(sum(x['seconds'] for x in sel),2) if role=='total' or a=='clean' else None))
    filtered={r['id'] for r in paired if r.get('guard')}
    subset=[r for r in paired if r['id'] not in filtered]
    incomplete={r['id'] for r in paired if not r['telemetry']['complete']}
    full=[r for r in paired if r['id'] not in incomplete]
    clean_budget={a:sum(r['telemetry']['total'].get('nano',0) for r in full if r['arm']==a) for a in ARMS}
    return dict(pairs=len(paired)//2,matrix=matrix,costs=costs,counts=Counter(r['state'] for r in rows),
                metered_pairs=len(full)//2,metered_nano=clean_budget,
                metered_pass={a:sum(r['state']=='pass' for r in full if r['arm']==a) for a in ARMS},
                failures={a:Counter(r.get('reason') or 'unknown' for r in paired if r['arm']==a and r['state']=='fail') for a in ARMS},
                filtered=sorted(filtered),sensitivity={a:sum(r['state']=='pass' for r in subset if r['arm']==a) for a in ARMS},
                artifacts={a:sum(bool(r.get('artifact')) for r in paired if r['arm']==a) for a in ARMS})
def markdown(report,stamp,rows):
    m=report['matrix'];p=report['pairs'];c=report['counts']
    status='Завершён локальный прогон' if c['open']+c['queued']==0 else 'Промежуточный срез'
    lines=['# MADE IN HEAVEN BENCH','',f'**{status}** · {stamp} UTC','',
           f"Завершено {sum(c[k] for k in ['pass','fail','review','infra'])}/200 локальных попыток. Для сравнения готовы **{p}/100 пар**. На проверке вручную {c['review']}, сбоев инфраструктуры {c['infra']}, начато без результата {c['open']}, в очереди {c['queued']}. Ещё 40 пар требуют внешних сред.",'',
           '| Набор | Пар | Solo прошёл | Sky прошёл | Только Solo | Только Sky | Оба провалили |','|---|---:|---:|---:|---:|---:|---:|']
    for group in sorted(m,key=lambda k:(k=='TOTAL',k)):
        t=m[group]
        lines.append(f"| {group} | {sum(t.values())} | {t['clean']+t['both']} | {t['sky']+t['both']} | {t['clean']} | {t['sky']} | {t['neither']} |")
    files=report['artifacts'];filt=report['filtered'];sens=report['sensitivity']
    lines+=['',f"Отдельно на этих же парах файлы прошли автоматические проверки у Solo {files['clean']}/{p}, у Sky {files['sky']}/{p}. Строгий зачёт дополнительно требует завершения клиентского протокола."]
    if filt:
        n=p-len(filt)
        lines+=['',f"Локальный фильтр остановил запросы на {len(filt)} парах. После исключения этих пар у обеих систем результат Solo {sens['clean']}/{n}, Sky {sens['sky']}/{n}. Затронутые задания — "+', '.join(filt)+'.']
    lines+=['','## Расход на тех же парах','', '| Стек | Роль | Вызовы | Вход | Из него кэш | Выход | Кэш % | API $ | Без кэша $ | Сумма секунд |','|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in report['costs']:
        u=Counter(r);hit=100*u['cached']/max(u['input'],1)
        lines.append(f"| {LABELS[r['arm']]} | {u['role']} | {u['calls']} | {u['input']} | {u['cached']} | {u['output']} | {hit:.1f} | {u['nano']/1e9:.4f} | {u['uncached_nano']/1e9:.4f} | {u['seconds'] or '—'} |")
    incomplete={r['arm']:r['missing'] for r in report['costs']}
    lines+=['',f"Попыток с неполным учётом у Solo {incomplete['clean']}, у Sky {incomplete['sky']}. В этом случае сумма охватывает только измеренные вызовы. API-эквивалент по зафиксированному сценарию цен. Секунды суммируют работу клиентов, параллельные запуски пересекаются.",'','## Все локальные позиции','', '| Задача | Codex Solo | Sky 5.0.10 |','|---|---|---|']
    def fmt(x):return x['state']+(' · '+x['reason'] if x['reason'] else '')+(f" · {x['seconds']:.1f}s" if 'seconds' in x else '')
    full=report['metered_pairs'];nano=report['metered_nano'];ok=report['metered_pass']
    lines[-4:-4]=[f"**Полная телеметрия с обеих сторон** · {full} пар. Solo — {ok['clean']}/{full}, ${nano['clean']/1e9:.4f}. Sky — {ok['sky']}/{full}, ${nano['sky']/1e9:.4f}. Включены все провалы этих пар.",'','## Причины незачёта на сопоставимых парах','']
    for a in ARMS:
        fail=report['failures'][a]
        lines.insert(-4,'* '+LABELS[a]+' — '+(', '.join(f'{k} × {v}' for k,v in sorted(fail.items())) or 'нет'))
    lines.insert(-4,'')
    for i in range(0,len(rows),2):
        a,b=rows[i:i+2]
        if a['state']!='blocked':lines.append(f"| {a['id']} | {fmt(a)} | {fmt(b)} |")
    return '\n'.join(lines)+'\n'
def report(out):
    rows=[observed(r,a) for r in inventory() for a in ARMS]
    stats=summary(rows);stamp=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')
    text=markdown(stats,stamp,rows)
    if out:
        out=Path(out)
        s=io.StringIO();csvout=csv.writer(s)
        fields=['calls','input','cached','output','errors','nano','uncached_nano']
        csvout.writerow(['id','arm','state','reason','seconds','artifact','protocol','guard','rc','receipt_sha256','complete']+[f'{role}_{k}' for role in ('parent','worker') for k in fields])
        for r in rows:
            u=r.get('telemetry',{})
            csvout.writerow([r.get(k,'') for k in ('id','arm','state','reason','seconds','artifact','protocol','guard','rc','receipt_sha256')]+[u.get('complete','')]+[u.get('roles',{}).get(role,{}).get(k,'') for role in ('parent','worker') for k in fields])
        write(out/'attempts.csv',s.getvalue())
        write(out/'summary.json',dump(dict(utc=stamp,**stats,attempts=rows)))
        write(out/'README.md',text)
    print(text.split('## Все локальные')[0])
if __name__=='__main__':
    cli=argparse.ArgumentParser()
    sub=cli.add_subparsers(dest='operation',required=True)
    sub.add_parser('catalog');sub.add_parser('verify')
    sub.add_parser('recover').add_argument('lane',choices=['long'])
    sub.add_parser('audit').add_argument('--out',type=Path,required=True)
    sub.add_parser('review').add_argument('directory',type=Path)
    for cmd in ('check','run'):
        sub.add_parser(cmd).add_argument('lane',choices=LANES)
    sub.add_parser('status').add_argument('--out',type=Path)
    args=cli.parse_args()
    if args.operation=='catalog':write(BASE/'catalog.json',dump(inventory()))
    elif args.operation=='verify':verify()
    elif args.operation=='status':report(args.out)
    elif args.operation=='audit':
        from controller.audit import audit
        audit(sys.modules[__name__],args.out)
    elif args.operation=='review':
        from campaign import packet
        require(not args.directory.resolve().is_relative_to(BASE),'keep reviews outside the repository')
        packet(ROOT/'long',args.directory)
    else:
        cmd=['/bin/bash',str(BASE/'controller/run.sh'),args.lane]
        if args.operation=='run':cmd+=['--measure']
        elif args.operation=='recover':cmd+=['--recover']
        elif args.lane!='long':cmd+=['--smoke']
        sys.exit(subprocess.call(cmd))
