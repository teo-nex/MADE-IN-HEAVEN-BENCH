import os,json,pathlib,subprocess,sys,hashlib,time,contextlib,shutil,shlex,tempfile,traceback,re
from pathlib import Path
w,d,t=(Path(os.environ[k]) for k in ('W','D','T'))
sys.path.insert(0,str(w/'bench/benchmarks/work-profiles-v1'))
import catalog, evaluate, project_tools, meter, public48
from project_tools import sha
os.environ['PATH']=str(d/'bin')+':'+os.environ['PATH']
read=lambda p: json.loads(p.read_bytes())
def rows(p):return list(map(json.loads,p.read_text().splitlines())) if p.is_file() else []
def save(p,v):
 tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n');tmp.replace(p)
doc=read(w/'fixtures.json');image=doc['image']
codex=Path(shutil.which('codex')).resolve()
package=w/'materials/sky-0.1.0-beta.5.0.9-macos-arm64'
sys.path.insert(0,str(w/'materials/bridge'))
import routing,workspace
from meter import profile,kbody
import wire
def payload(a):
 assert a in ('sky','saas')
 return w/'materials/stock' if a=='sky' else package
def route(f,repo):
 tree=f['tree'];scope=f['scope'];pins=['check.py'] if 'check.py' in tree else []
 raw={'read':[k for k in tree if k not in scope+pins],'write':[k for k in scope if k in tree], 'create':[k for k in scope if k not in tree], 'check_inputs':pins,'check':shlex.join(f['public'])}
 try:r,active=workspace.validate_scope(str(repo),raw)
 except workspace.StudioError:
  assert 'edge.plt' in tree
  active=raw # native Skybench headless adapter permits binary inputs
 return routing.decide(active,f['brief'],'auto',economy=True)
def private_check(n,repo,f):
 if n!='room-booking':return True
 # A different check.py is public. Re-evaluate the exact private copy in a fresh directory, out of model view.
 with tempfile.TemporaryDirectory(dir=d/'tmp') as tmp:
  dest=Path(tmp)/'repo';shutil.copytree(repo,dest,symlinks=True)
  chk=dest/'check.py'
  if not chk.is_file() or chk.is_symlink():return False
  chk.unlink()
  shutil.copyfile(w/'materials/room.original.py',chk)
  return public(dest,f)
def binary(a):
 return payload(a)/('sky-rs' if a=='sky' else 'bin/sky-rs')
def env_for(slot):
 home=slot/'home';home.mkdir(exist_ok=True);(home/'codex').mkdir(exist_ok=True)
 return dict(HOME=str(home),CODEX_HOME=str(home/'codex'),PATH=f'{d}/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:{codex.parent}',LANG='en_US.UTF-8',USER='benchmark',SKY_TELEMETRY='off',SKY_CONTEXT_CACHE='1',DO_NOT_TRACK='1',PYTHONDONTWRITEBYTECODE='1',OTEL_SDK_DISABLED='true',NO_PROXY='127.0.0.1,localhost')
def invoke(argv,env,slot):
 r=subprocess.run(list(map(str,argv)),cwd=slot,env=env,capture_output=True,timeout=100)
 if r.returncode:raise RuntimeError('setup '+str(argv[1])+': '+str((r.stderr or r.stdout)[-600:]))
 return json.loads(r.stdout)
def setup(slot,a,f,port,env):
 p=slot/'install';exe=p/'bin/sky-rs';repo=slot/'repo'
 if a=='sky':invoke([binary(a),'install','--prefix',p,'--no-telemetry','--sha256',sha(binary(a))],env,slot)
 else:invoke([sys.executable,'-IB',payload(a)/'install.py','--prefix',p],env,slot)
 assert sha(exe)==sha(binary(a))
 cmd=lambda *args:invoke([exe,*args],env,slot)
 assert cmd('verify')['ok']
 assert not cmd('telemetry','status')['enabled']
 endpoint='unix://'+str(Path(json.loads(subprocess.check_output(['podman','machine','inspect','sky-m3b']))[0]['ConnectionInfo']['PodmanSocket']['Path']).resolve())
 cmd('setup','--engine','podman','--engine-endpoint',endpoint,'--image',image,'--provider','custom','--base-url',f'http://127.0.0.1:{port}/v1','--key-env','SKY_WORKER','--model',wire.MODELS['worker'][0],'--reasoning-effort','high')
 flags=['--project',repo,'--check',shlex.join(f['public']),'--max-jobs','1','--check-timeout','60']
 if 'check.py' in f['tree']:flags+=['--check-input','check.py']
 for k in f['scope']:flags+=['--write' if k in f['tree'] else '--create',k]
 v=cmd('agent-init',*flags)
 assert sha(Path(v['policy']))==v['policy_sha256']
 return ['--policy',v['policy'],'--policy-sha256',v['policy_sha256']]
def parent(slot,a,env,port,policy,q,f):
 repo=slot/'repo';exe=slot/'install/bin/sky-rs'
 if a=='saas' and route(f,repo)['selected']=='direct':
  cmd=[sys.executable,'-IB',w/'materials/bridge/direct.py',policy[-1],'study-'+slot.name];env=env.copy();env.pop('SKY_PARENT_API_KEY',None)
 elif a=='saas':
  cmd=[exe,'saas','freehand','--economy','--parent','sol','--parent-port',str(port),*policy,'--request-id','study-'+slot.name,'--task','-']
 else:
  servers={'project':[sys.executable,'-IB',str(t/'project_tools.py'),str(slot)]}
  if a=='sky':servers['sky']=[str(exe),'serve','--standalone',*policy]
  save(slot/'servers.json',servers)
  opts=['approval_policy="never"','model_provider="study"','model_providers.study.name="OmniRoute"',f'model_providers.study.base_url="http://127.0.0.1:{port}/v1"','model_providers.study.wire_api="responses"','model_providers.study.env_key="SKY_PARENT_API_KEY"','model_providers.study.supports_websockets=false','model_providers.study.request_max_retries=0','model_providers.study.stream_max_retries=0','skills.include_instructions=false','skills.bundled.enabled=false','analytics.enabled=false','feedback.enabled=false','check_for_update_on_startup=false','features.code_mode_host=true','features.skip_host_skill_discovery=true']
  opts.extend(f'features.{k}=false' for k in 'multi_agent multi_agent_v2 memories hooks plugins apps shell_tool unified_exec browser_use computer_use image_generation skill_search goals'.split())
  if a=='bloated':
   (Path(env['CODEX_HOME'])/'AGENTS.md').write_text(kbody)
   opts+=['developer_instructions='+json.dumps(profile['skills'],ensure_ascii=False)]
  for n in servers:
   opts.extend([f'mcp_servers.{n}.{key}='+json.dumps(value) for key,value in dict(command=sys.executable,args=['-IB',str(t/'bridge.py'),str(slot),n],env_vars=['SKY_WORKER','SKY_TELEMETRY','PATH','HOME','SKY_CONTEXT_CACHE'],default_tools_approval_mode='approve',tool_timeout_sec=720).items()])
  cmd=[codex,'exec','--effort','xhigh','--web-search','disabled','--ignore-user-config','--ignore-rules','--ephemeral','--skip-git-repo-check','--json','-m','gpt-6.2-sol','-s','read-only','-C',repo]
  for opt in opts:cmd+=['-c',opt]
  cmd+=['-']
 (slot/'prompt.txt').write_text(q)
 with (slot/'stdout').open('wb') as stdout,(slot/'stderr').open('wb') as stderr:
  try:return subprocess.run(cmd,cwd=(slot/'install' if a=='saas' and route(f,repo)['selected']=='direct' else repo),input=q.encode(),stdout=stdout,stderr=stderr,env=env,timeout=900).returncode
  except subprocess.TimeoutExpired:return 124
def hidden(n,repo):
 if n=='click':
  from click_grade import grade
  return grade(repo)
 if n=='dummy':return (repo/'answer.md').read_text().strip()=='OK' if (repo/'answer.md').is_file() else False
 if n in catalog.SUITE:return evaluate.evaluate(n,repo,image)[0]
 argv=project_tools.docker(repo,['python3','-IB','/grader.py',n,'/work'])
 pos=argv.index('--entrypoint');argv[pos:pos]=['-v',str(d/'grader.py')+':/grader.py:ro']
 r=subprocess.run(argv,capture_output=True,timeout=90)
 if r.returncode in (125,126,127):raise RuntimeError('grade infrastructure error '+str(r.stderr[-300:]))
 return r.returncode==0 and r.stdout.strip()==b'PASS'
def public(repo,f):
 r=project_tools.run(repo,f['public'])
 if r['exit'] in (125,126,127):raise RuntimeError('public check unavailable')
 return r['exit']==0
def question(f,a):
 q=f['brief']
 if a=='saas':return q
 q+='\nAllowed deliverables: '+', '.join(f['scope'])+'. Use only the provided project tools in the isolated benchmark. Do not access personal files, external services, connectors, or prior answers. '
 if a=='sky':q+='Delegate through the installed Sky MCP. Start with sky_run directly, once. Use request_id job and a short task (at most 1000 Unicode characters) referencing TASK.md and the public tests. Only sky and project tools are permitted. Do not list MCP resources or templates. The project inputs and TASK.md are available to the worker. After success use project.deliver_candidate and project.public_check, then report the observed result in one sentence.'
 else:q+='Use project.run with python3, grep or sed. The shell lacks rg and git. Save the deliverables to disk, verify the files and run the public check. Inspect the exit status and fix failures before reporting the observed result in one sentence.'
 if f['family']=='practical':q+=' The public check is '+shlex.join(f['public'])+'.'
 return q
def run(uid,n,a,mock=False):
 start=time.monotonic();slot=d/'slots'/uid;slot.mkdir(mode=0o700,exist_ok=False)
 assert a in ('clean','sky') and uid.endswith('-'+a)
 repo=slot/'repo';shutil.copytree(d/'projects'/n,repo)
 f=doc['fixtures'][n];before=catalog.tree(repo);assert before==f['tree']
 save(slot/'files.json',{k:before.get(k) for k in f['scope']});save(slot/'public.json',f['public'])
 env=env_for(slot);protocol=False;receipt=None;delivery=None;extra={}
 with meter.meter(slot,'parent',mock) as (port,ticket),meter.meter(slot,'worker',mock) as (wp,wt):
  policy=None if a in ('clean','bloated') else setup(slot,a,f,wp,env)
  env.update(SKY_PARENT_API_KEY=ticket,SKY_WORKER=wt)
  assert catalog.tree(repo)==before
  t0=time.monotonic();rc=parent(slot,a,env,port,policy,question(f,a),f)
  if a=='saas':
   choice=route(f,repo);extra.update(route=choice['selected'],reason=choice['reason'])
   try: initial=read(slot/'stdout')
   except ValueError:initial={}
   if initial.get('state')=='SUCCEEDED' or initial.get('accepted_flow'):
    local={k:v for k,v in env.items() if k not in ('SKY_PARENT_API_KEY','SKY_WORKER')}
    # Same read-only sky_result check as the packaged bridge, no new model request.
    result=invoke([slot/'install/bin/sky-rs','saas','freehand',*policy,'--request-id','study-'+slot.name,'--parent-port',str(port),'--result'],local,slot)
    save(slot/'verified.json',result)
    extra['verified_result']=bool(result['verified'] and result.get('parent_requests')==0 and result.get('applied') is False and result.get('receipt')==initial.get('candidate_receipt_sha256',initial.get('receipt')) and result['request_id']=='study-'+slot.name and result['state']=='SUCCEEDED')
  seconds=time.monotonic()-t0
 start_eval=time.monotonic()
 tools=rows(slot/'tools.jsonl');verbs={(k['server'],k['tool']) for k in tools if not k['error']}
 if a=='saas':
  try:r=read(slot/'stdout')
  except ValueError:r={}
  extra.update({k:r.get(k) for k in ('stage','accepted_flow','parent_requests','parent_requests_after_verification','transfer','worker_started','parent_usage_complete')})
  protocol=bool(rc==0 and r.get('accepted_flow') and r.get('parent_requests_after_verification',0)>0 and r.get('applied') is False and r.get('receipt'))
  if extra['route']=='direct':
   protocol=bool(rc==0 and r.get('state')=='SUCCEEDED' and r.get('request_id')=='study-'+slot.name and r.get('candidate_receipt_sha256') and not any(k['role']=='parent' for k in rows(slot/'calls.jsonl')))
  protocol=bool(protocol and extra.get('verified_result'))
  if protocol:
   assert catalog.tree(repo)==before
   delivery=project_tools.promote(slot)
   extra['import_seconds']=round(time.monotonic()-start_eval,4)
   protocol=delivery['receipt']==r.get('candidate_receipt_sha256',r.get('receipt'))
 else:
  ev=rows(slot/'stdout')
  forbidden=any((item.get('item') or {}).get('type') in ('file_change','command_execution','web_search','collab_tool_call') for item in ev)
  final=any(x.get('type')=='item.completed' and x['item'].get('type')=='agent_message' and x['item'].get('text') for x in ev)
  protocol=rc==0 and final and not forbidden and any(e['type']=='turn.completed' for e in ev)
  if a=='sky':
   delivery=read(slot/'delivery.json') if (slot/'delivery.json').exists() else None
   protocol=protocol and {('sky','sky_run'),('project','deliver_candidate'),('project','public_check')}<=verbs and any(k.get('tool')=='public_check' and k.get('exit')==0 for k in tools)
  else:protocol=protocol and verbs=={('project','run')}
 dicts=[v for v in tools if v.get('tool')=='sky_run' and v.get('state')=='SUCCEEDED']
 if a=='sky':protocol=bool(protocol and delivery and any(k.get('candidate_receipt_sha256')==delivery['receipt'] for k in dicts))
 after=catalog.tree(repo)
 changed={k:after.get(k) for k in set(before)|set(after) if before.get(k)!=after.get(k)}
 within=bool(changed) and changed.keys()<=set(f['scope']) and all(changed.values()) and not any(p.is_symlink() for p in repo.rglob('*'))
 if f['family']=='practical':within=within and set(changed)==set(f['scope'])
 if a in ('sky','saas'):
  attempts=list((slot/'install/runs').glob('run-*/RESULT.json'))
  for rp in attempts:
   result=read(rp);extra['worker_status']=result['status'];extra['worker_checks']=result.get('checks');extra['cache_record']=(rp.parent/'CACHE.json').exists()
   if result['ok'] and delivery and delivery['receipt']==result['candidate_receipt_sha256'] and delivery['changed_files']==changed:
    digest,candidate=public48.receipt(rp.parent.resolve(),delivery['receipt'])
    if result.get('source_changed_without_apply') is False and result.get('checks') and all(k.get('passed') is True for k in result['checks']) and all(candidate['files'].get(k)==v for k,v in changed.items()):receipt=digest
  protocol=bool(protocol and receipt and len(attempts)==1)
 checks_at=time.monotonic()
 passed=public(repo,f);grade=hidden(n,repo)
 extra['original_pass']=private_check(n,repo,f) if n=='room-booking' else passed
 extra.update(grading_seconds=round(time.monotonic()-checks_at,4),setup_seconds=round(t0-start,4),eval_seconds=round(time.monotonic()-start_eval,4))
 calls=rows(slot/'calls.jsonl')
 counts={r:sum(c['role']==r for c in calls) for r in ('parent','worker')}
 strict=bool(within and protocol and grade and passed and extra['original_pass'])
 row=dict(uid=uid,task=n,arm=a,mock=mock,rc=rc,strict=strict,protocol=protocol,within=within,public=passed,hidden=grade,receipt=receipt,changed=changed,requests=counts,seconds=round(seconds,3),total_seconds=round(time.monotonic()-start,3),**extra)
 save(slot/'result.json',row);print(json.dumps(row),flush=True)
 return row
if __name__=='__main__':run(*sys.argv[1:4],mock=len(sys.argv)>4)
