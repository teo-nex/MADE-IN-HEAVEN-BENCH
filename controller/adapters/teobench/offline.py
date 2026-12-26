import json
def reply(slot,role,seq,body):
 def sse(frames):
  return 200,'text/event-stream',(''.join('data: '+json.dumps(k)+'\n\n' for k in frames)+'data: [DONE]\n\n').encode()
 if role=='worker':
  names={tool['function']['name'] for tool in body['tools']}
  (slot/f'mock-worker-{seq}.json').write_text(json.dumps(sorted(names)))
  if (slot/'lookup-settings.json').exists():
   if seq in (1,2):
    assert 'lookup' in names
    key='start' if seq==1 else 'end'
    if seq==2:assert body['messages'][-1]['role']=='tool' and 'end' in body['messages'][-1]['content']
    fc=dict(index=0,id='func'+str(seq),type='function',function=dict(name='lookup',arguments='{"id":'))
    return sse([dict(choices=[dict(index=0,delta=dict(role='assistant',tool_calls=[fc]))]),dict(choices=[dict(index=0,delta=dict(tool_calls=[dict(index=0,function=dict(arguments=json.dumps(key)+'}'))]),finish_reason='tool_calls')]),dict(choices=[],usage=dict(prompt_tokens=103,completion_tokens=12))])
   seq-=2
  assert seq<=2
  name,args=('code_write' if 'code_write' in names else 'write',dict(path='answer.md',content='OK\n')) if seq==1 else ('code_verify',dict(complete=True))
  c=dict(index=0,id='func'+str(seq),type='function',function=dict(name=name,arguments=json.dumps(args)))
  return sse([dict(choices=[dict(index=0,delta=dict(role='assistant',tool_calls=[c]),finish_reason='tool_calls')]),dict(choices=[],usage=dict(prompt_tokens=100,completion_tokens=20))])
 (slot/f'mock-request-{seq}.json').write_text(json.dumps(body,indent=2))
 isfh=slot.name.endswith('-saas')
 isclean=slot.name.endswith(('-clean','-bloated'))
 msg=dict(id='msg'+str(seq),type='message',role='assistant',status='completed',content=[dict(type='output_text',text='Draft verified.',annotations=[])])
 if isfh and seq==1:msg=dict(id='fc0',type='function_call',name='bash',arguments=json.dumps(dict(command='sky_run',**({'task':'Follow TASK.md. Create answer.md containing OK.'} if 'task' in body['tools'][0]['parameters']['required'] else {}))),call_id='call_1')
 if not isfh:
  script=['project.run '+json.dumps({'command':"printf 'OK\\n' > answer.md && python3 -B check.py"})] if isclean else ['sky.sky_run '+json.dumps({'request_id':'job','task':'Follow TASK.md. Create answer.md containing OK.'}),'project.deliver_candidate {}','project.public_check {}']
  if isclean and (slot/'lookup-settings.json').exists():
   script=['project.lookup '+json.dumps({'id':k}) for k in ('start','end')]+script
  if seq<=len(script):
   verb,args=script[seq-1].split(' ',1)
   msg=dict(id='fc'+str(seq),type='custom_tool_call',namespace='functions',name='exec',input='text(await tools.mcp__'+verb.replace('.','__')+'('+args+'));',call_id='call_'+str(seq))
 response=dict(id='resp_'+str(seq),object='response',status='completed',model=body['model'],output=[msg],usage=dict(input_tokens=200,output_tokens=30,input_tokens_details=dict(cached_tokens=4),total_tokens=230))
 return sse([dict(type='response.created',response=dict(id=response['id'],status='in_progress',output=[])),dict(type='response.output_item.added',output_index=0,item=msg),dict(type='response.output_item.done',output_index=0,item=msg),dict(type='response.completed',response=response)])
