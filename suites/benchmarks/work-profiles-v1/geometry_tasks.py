"""Small actual glTF 2.0 scenes. Grades measure world geometry or decoded animation."""
import base64
import itertools
import json
import math
import struct
NAMES=('place-crates','aim-camera','animate-carriage')
def asset():
    points=list(itertools.product((-.5,.5),repeat=3))
    idx=[0,1,3,0,3,2,4,6,7,4,7,5,0,4,5,0,5,1,2,3,7,2,7,6,0,2,6,0,6,4,1,5,7,1,7,3]
    b=struct.pack('<24f',*(n for p in points for n in p))+struct.pack('<36H',*idx)
    return dict(asset={'version':'2.0'},scene=0,scenes=[{'nodes':[0]}],nodes=[dict(name='Assembly',translation=[3,0,4],children=[1,2]),dict(name='Platform',mesh=0,scale=[4,.5,3],translation=[0,.25,0]),dict(name='Payload',mesh=0,translation=[.5,2,.75])],meshes=[{'primitives':[{'attributes':{'POSITION':0},'indices':1}]}],buffers=[{'uri':'data:application/octet-stream;base64,'+base64.b64encode(b).decode(),'byteLength':len(b)}],bufferViews=[dict(buffer=0,byteOffset=0,byteLength=96,target=34962),dict(buffer=0,byteOffset=96,byteLength=72,target=34963)],accessors=[dict(bufferView=0,componentType=5126,count=8,type='VEC3',min=[-.5]*3,max=[.5]*3),dict(bufferView=1,componentType=5123,count=36,type='SCALAR',min=[0],max=[7])])
def start(n):
    s=asset()
    if n=='place-crates':s['nodes'][0]['children'].append(3);s['nodes'].append(dict(name='TopCrate',mesh=0,scale=[.6,.6,.6],translation=[-3,1,2]))
    if n=='aim-camera':
        s['nodes'][0]['children'].append(3);s['nodes'].append(dict(name='InspectionCamera',camera=0,translation=[0,2,5]))
        s['cameras']=[dict(type='perspective',perspective=dict(yfov=.6,znear=.1,zfar=50))]
    return s
BRIEFS={
 'place-crates':'Stack Payload on Platform and TopCrate on Payload without gaps or intersections. Align the horizontal centers of both crates with the platform center. Preserve the platform, assembly transform, crate dimensions and original meshes.',
 'aim-camera':'Aim InspectionCamera at the midpoint of the Payload mesh with the horizon level (camera up is closest to world +Y). Use a 50 degree vertical field of view, preserve camera position, near/far clipping planes, scene objects and all mesh data.',
 'animate-carriage':'Add a single LINEAR glTF translation animation for Payload. At times 0, 0.75, and 2.5 seconds the carriage must be at its initial position, then 2 metres farther along local +X, then back at the initial position. Keep the static scene and original mesh geometry intact. Use valid embedded buffers and accessors so a glTF player can read it.'}
def fixture(n,p):
    (p/'scene.gltf').write_text(json.dumps(start(n),indent=2)+'\n')
    return BRIEFS[n]+' Deliver scene.gltf. Only this file may change.'
def mm(a,b):return [[sum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
def matrix(n):
    if 'matrix' in n:
        assert len(n['matrix'])==16 and not any(k in n for k in ('rotation','scale','translation'))
        return [[n['matrix'][4*j+i] for j in range(4)] for i in range(4)]
    x,y,z,w=n.get('rotation',[0,0,0,1]);assert abs(x*x+y*y+z*z+w*w-1)<1e-4
    r=[[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]]
    sc=n.get('scale',[1]*3);t=n.get('translation',[0]*3)
    return [[r[i][j]*sc[j] for j in range(3)]+[t[i]] for i in range(3)]+[[0,0,0,1]]
def worlds(s):
    out={};visited=set()
    def visit(i,m):
        assert i not in visited;visited.add(i);n=s['nodes'][i];w=mm(m,matrix(n));assert n['name'] not in out
        out[n['name']]=w
        for c in n.get('children',[]):visit(c,w)
    for i in s['scenes'][s['scene']]['nodes']:visit(i,matrix({}))
    assert len(visited)==len(s['nodes'])
    return out
def values(s,i):
    a=s['accessors'][i];v=s['bufferViews'][a['bufferView']];buf=s['buffers'][v['buffer']]
    data=base64.b64decode(buf['uri'].split(',',1)[1],validate=True)
    typ={5126:'f',5123:'H',5121:'B',5125:'I'}[a['componentType']]
    fmt='<'+typ*{'SCALAR':1,'VEC3':3}[a['type']];size=struct.calcsize(fmt)
    assert 'sparse' not in a and len(data)==buf['byteLength']
    o=v.get('byteOffset',0);offset=a.get('byteOffset',0);stride=v.get('byteStride',size)
    assert a['count']>0 and offset>=0 and stride>=size and offset+(a['count']-1)*stride+size<=v['byteLength']<=len(data)-o
    return [struct.unpack_from(fmt,data,o+offset+k*stride) for k in range(a['count'])]
def unit(v):
    den=math.sqrt(sum(t*t for t in v));return [t/den for t in v]
def same(a,b):return len(a)==len(b) and all(math.isclose(x,y,rel_tol=1e-5,abs_tol=1e-5) for x,y in zip(a,b))
def grade(n,s):
    try:
        orig=start(n);w=worlds(s);wo=worlds(orig)
        if set(w)!=set(wo) or s['meshes']!=orig['meshes'] or s['asset']['version']!='2.0':return False
        for j in (0,1):
            if values(s,j)!=values(orig,j):return False
        if any(s['nodes'][i].get(k)!=o.get(k) for i,o in enumerate(orig['nodes']) for k in ('name','mesh','camera')):return False
        untouched=set(wo)-({'Payload','TopCrate'} if n=='place-crates' else {'InspectionCamera'} if n=='aim-camera' else set())
        if any(not all(same(r,t) for r,t in zip(w[k],wo[k])) for k in untouched):return False
        if n=='place-crates':
            for key,cy in [('Payload',1),('TopCrate',1.8)]:
                if not same([w[key][i][3] for i in range(3)],[3,cy,4]) or any(not same(row[:3],old[:3]) for row,old in zip(w[key],wo[key])):return False
            return True
        if n=='aim-camera':
            m=w['InspectionCamera'];eye=[r[3] for r in m[:3]];target=[r[3] for r in w['Payload'][:3]]
            fwd=unit([b-a for a,b in zip(eye,target)]);right=unit([-fwd[2],0,fwd[0]])
            c=s['cameras'][0]['perspective']
            return same(eye,[r[3] for r in wo['InspectionCamera'][:3]]) and same(unit([-m[i][2] for i in range(3)]),fwd) and same(unit([m[i][0] for i in range(3)]),right) and same([c['yfov'],c['znear'],c['zfar']],[math.radians(50),.1,50])
        a,=s['animations'];ch,=a['channels'];sam=a['samplers'][ch['sampler']]
        if ch['target']!={'node':2,'path':'translation'} or sam.get('interpolation','LINEAR')!='LINEAR':return False
        i,o=sam['input'],sam['output']
        if (s['accessors'][i]['componentType'],s['accessors'][o]['componentType'],s['accessors'][i]['type'],s['accessors'][o]['type'])!=(5126,5126,'SCALAR','VEC3'):return False
        times=[r[0] for r in values(s,i)];vecs=values(s,o)
        return same(times,[0,.75,2.5]) and len(vecs)==3 and all(same(a,b) for a,b in zip(vecs,[(.5,2,.75),(2.5,2,.75),(.5,2,.75)]))
    except (ValueError,TypeError,KeyError,IndexError,ZeroDivisionError,AssertionError,struct.error,OverflowError):return False
def reference(n):
    s=start(n)
    if n=='place-crates':s['nodes'][2]['translation']=[0,1,0];s['nodes'][3]['translation']=[0,1.8,0]
    elif n=='aim-camera':
        yaw=math.atan2(-.5,4.25);s['nodes'][3]['rotation']=[0,math.sin(yaw/2),0,math.cos(yaw/2)];s['cameras'][0]['perspective']['yfov']=math.radians(50)
    else:
        vals=[0,.75,2.5,.5,2,.75,2.5,2,.75,.5,2,.75];raw=struct.pack('<12f',*vals)
        s['buffers'].append(dict(uri='data:application/octet-stream;base64,'+base64.b64encode(raw).decode(),byteLength=len(raw)))
        for off,ln,typ in [(0,12,'SCALAR'),(12,36,'VEC3')]:
            s['bufferViews'].append(dict(buffer=1,byteOffset=off,byteLength=ln));s['accessors'].append(dict(bufferView=len(s['bufferViews'])-1,componentType=5126,count=3,type=typ))
        s['accessors'][2].update(min=[0],max=[2.5]);s['animations']=[dict(samplers=[dict(input=2,output=3)],channels=[dict(sampler=0,target=dict(node=2,path='translation'))])]
    return s
