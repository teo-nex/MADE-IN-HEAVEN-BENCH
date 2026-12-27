import contextlib,time,uuid,threading,os,json,secrets,sys,hashlib,traceback,re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import wire,trusted
from pathlib import Path
from frozen import private_marker
profile={'skills': 'DISALLOWED_PROFILE_SENTINEL'}
kbody='DISALLOWED_KISA_SENTINEL'
def email_like(visible):
 # The JSON boundary can nest a tool result inside a serialized event. Scan
 # string values, with escaped whitespace represented by actual boundaries.
 pattern=r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
 # A literal backslash is not a valid unquoted mailbox character. Only split
 # at escaped line breaks that precede an at sign. Never edit outbound bytes.
 return bool(re.search(pattern,re.sub(r'\\+[nrt](?=@)','\n',visible)))

def tag(value):
 return hashlib.sha256(value.encode()).digest()
def record_sealed(raw,known):
 def collect(v):
  if isinstance(v,dict):
   if v.get('type')=='reasoning' and isinstance(v.get('encrypted_content'),str):
    known.add(tag(v['encrypted_content']))
   for k in ('response','item','output'):
    if k in v:collect(v[k])
  elif isinstance(v,list):
   for k in v:collect(k)
 for line in raw.splitlines():
  if line.startswith(b'data:'):line=line[5:].strip()
  if not line.startswith(b'{'):continue
  try:collect(json.loads(line))
  except ValueError:pass

def scan(req,known):
 # Ignore only exact server-returned encrypted reasoning blobs from this slot
 # for text pattern matching. All local paths and tickets are always checked.
 clean=req.copy();removed=0
 if isinstance(req.get('input'),list):
  clean['input']=[]
  for item in req['input']:
   if isinstance(item,dict) and item.get('type')=='reasoning':
    val=item.get('encrypted_content')
    if isinstance(val,str) and tag(val) in known:
     item=item.copy();item.pop('encrypted_content');removed+=1
   clean['input'].append(item)
 return json.dumps(clean,ensure_ascii=False),removed

def persist(p,v):
 with p.open('a') as w:print(json.dumps(v,ensure_ascii=False),file=w,flush=True)

@contextlib.contextmanager
def meter(slot,role,mock=False):
 ticket=secrets.token_hex(24)
 seq=0
 phase=wire.MODELS[role];known=set()
 class Rpc(BaseHTTPRequestHandler):
  def log_message(self,*a):pass
  def do_POST(self):
   nonlocal seq
   if self.headers.get('Authorization')!='Bearer '+ticket:return self.send_error(403)
   seen=False;deadline=time.monotonic()+235
   use_lookup=role=='worker' and (slot/'lookup-settings.json').is_file()
   while True:
    more=False
    seq+=1
    t0=time.monotonic()
    row=dict(id=uuid.uuid4().hex,role=role,seq=seq,time=time.time(),expected=phase[0],effort=phase[1],path=self.path,sent=False,mock=mock)
    try:
     if not seen:
      n=int(self.headers.get('Content-Length',0));assert 0<n<=wire.MAX
      body=wire.decode(self.rfile.read(n));req=wire.source(role,self.path,body)
      # Do not advertise delegated sessions in the two isolated Codex profiles.
      spaces=[]
      for item in req.get('input',[]):
       if isinstance(item,dict) and item.get('type')=='additional_tools':
        item['tools']=[x for x in item['tools'] if x.get('name')!='collaboration']
        spaces.extend(x.get('name') for x in item['tools'])
      if use_lookup:
       assert self.path.endswith('/chat/completions')
       cfg=trusted.read(slot/'lookup-settings.json')
       req=trusted.decorate(slot,req)
      seen=True
     else:
      n=len(json.dumps(req,ensure_ascii=False).encode())
      assert 0<n<=wire.MAX
     row.update(input_bytes=n,tool_count=len(req.get('tools',[])),source_model=body['model'],spaces=spaces)
     if isinstance(req.get('client_metadata'),dict):
      req['client_metadata'].pop('x-codex-installation-id',None)
     if seq>(22 if role=='parent' else 64):raise RuntimeError('request limit reached')
     request_all=json.dumps(req,ensure_ascii=False)
     from_string=lambda s:json.dumps(s,ensure_ascii=False)[1:-1]
     row['cards']=125 if from_string(profile['skills'].strip()) in request_all else 0
     row['rules']=from_string(kbody) in request_all
     expected=role=='parent' and slot.name.endswith('-bloated')
     if expected!=bool(row['cards']) or expected!=row['rules']:
      if mock:(slot/'probe-shape.json').write_text(json.dumps(body,ensure_ascii=False))
      raise RuntimeError('profile-integrity')
     if mock:
      from offline import reply
      status,ct,raw=reply(slot,role,seq,req)
     else:
      # Remove paths unique to the local workstation. Only the ephemeral
      # benchmark and task assets are needed by the isolated inference client.
      s=json.dumps(req,ensure_ascii=False)
      for path,repl in [(str(slot/'repo'),'/work'),(str(slot),'/bench/slot'),(os.environ['D'],'/bench'),(os.environ['W'],'/study'),(str(os.path.expanduser('~')),'/home/study')]:
       s=s.replace(path,repl)
      visible,row['sealed_fields']=scan(json.loads(s),known)
      if private_marker(s) and not private_marker(visible):row['sealed_pattern']=True
      reason=next((k for k,bad in (('credential',ticket in s or wire.key() in s),('local_path',any(q in s for q in ('/Users/','/Volumes/','/private/var/folders/'))),('marker',bool(private_marker(visible))),('mail',email_like(visible))) if bad),None)
      if reason:row['guard']=reason;raise RuntimeError('sensitive input rejected')
      req=json.loads(s)
      from pacing import delay
      if (slot/'deadline').exists():deadline=min(deadline,float((slot/'deadline').read_text())-.5)
      row['pacing_s']=delay(deadline)
      row['time']=time.time()
      if deadline<=time.monotonic():raise TimeoutError('trial')
      if role=='parent':req['max_output_tokens']=min(req.get('max_output_tokens') or 16384,16384)
      else:
       key='max_completion_tokens' if 'max_completion_tokens' in req else 'max_tokens'
       req[key]=min(req.get(key) or 16384,16384)
      row['sent']=None
      persist(slot/'forward.jsonl',row)
      status,ct,raw=wire.fetch(req,20128,wire.key(),{'meter_id':row['id']},self.path,deadline=deadline)
      row['sent']=True
     if role=='parent' and status==200:record_sealed(raw,known)
     row['http']=status
     r=wire.parse_chat(raw) if self.path.endswith('/chat/completions') else wire.parse(raw)
     model=str(r.get('model',''))
     error=r.get('error') or {}
     code=error.get('code') if isinstance(error,dict) else None
     row.update(model=model[:80],state=r.get('status'),error=str(code)[:90] if code else None,usage=wire.safe_usage(r.get('usage') or {},r.get('raw_chat_usage')))
     if r.get('service_tier') is not None:row['tier']=str(r['service_tier'])[:25]
     if r.get('id'):row['response_hash']=hashlib.sha256(r['id'].encode()).hexdigest()
     if not mock and (status!=200 or row['error'] or not wire.model_ok(role,model)):
      row['unexpected']=True
     if use_lookup and not row.get('unexpected') and row.get('state')=='completed':
      msg=trusted.tool_calls(raw)
      if msg:
       row['lookup_intermediate']=True
       row['lookup_calls']=len(msg['tool_calls'])
       req['messages']+=trusted.capture(slot,msg,seq)
       if len(trusted.rows(slot/'lookups.jsonl'))>=cfg['max']:
        req['tools']=[x for x in req['tools'] if x['function']['name']!='lookup']
       more=True
    except Exception as e:
     row['exception']=type(e).__name__
     if isinstance(e,(ValueError,RuntimeError)):row['why']=str(e)[:85]
     status,ct,raw=502,'application/json',b'{"error":{"message":"study relay failure"}}'
     with (slot/'relay.err').open('a') as f:traceback.print_exc(file=f)
    finally:
     row['finished']=time.time()
     row['seconds']=round(time.monotonic()-t0,4)
     persist(slot/'calls.jsonl',row)
    if not more:break
   self.send_response(status);self.send_header('Content-Type',ct);self.send_header('Content-Length',str(len(raw)));self.end_headers()
   try:self.wfile.write(raw)
   except OSError:pass
 with ThreadingHTTPServer(('127.0.0.1',0),Rpc) as srv:
  srv.daemon_threads=False
  thread=threading.Thread(target=srv.serve_forever,args=(.05,),daemon=True);thread.start()
  try:yield srv.server_port,ticket
  finally:srv.shutdown();thread.join()
