"""HTTP applications with persistent state and a usable browser form."""
BASE="""Build a small working web application from this empty directory. Deliver app.py using Python's standard library. Run as python3 app.py; bind 127.0.0.1 to the integer PORT environment variable. Persist application state using the path in APP_DB, including across restart. GET / must have usable HTML forms with the action /action, POST method and named inputs for the specified fields; the action field may use buttons, select or hidden inputs. POST /action accepts URL-encoded fields and returns HTTP 200 on success or 409 on a rejected operation, with no change in state after rejection. GET /state returns JSON. Preserve request order in list outputs. """
BRIEFS={
 'room-booking':"One shared meeting room. Form fields action, id, start, end. Actions book and cancel. Book uses integer minutes [start,end), unique ID and positive duration; reject overlapping bookings. Cancel removes an existing ID. State is an array of active records with id,start,end in booking order.",
 'stock-transfer':"Inventory transfer desk. Form fields action, source, dest, qty. Only action transfer. Initialize A=8, B=3, C=0. Move positive whole units between distinct existing locations if stock suffices. State is the object mapping location name to stock. Reject unknown locations, nonpositive or fractional quantities.",
 'waitlist-desk':"Workshop with two places. Form fields action and name. join appends each distinct name, filling seats before a FIFO waitlist. leave removes a name from either list, promoting the first waitlisted name when a seat opens. Reject duplicate joins and unknown departures. State is an object with arrays seated and waiting."}
def fixture(n,p):
    (p/'app.py').write_text('# Implement the application here.\n')
    return BASE+BRIEFS[n]
def moves(n):
    if n=='room-booking':return [({'action':'book','id':'a','start':'10','end':'20'},200),({'action':'book','id':'b','start':'20','end':'23'},200),({'action':'book','id':'x','start':'15','end':'21'},409),({'action':'book','id':'a','start':'40','end':'50'},409),({'action':'book','id':'z','start':'3','end':'3'},409),({'action':'cancel','id':'a'},200),({'action':'cancel','id':'ghost'},409)]
    if n=='stock-transfer':return [({'action':'transfer','source':a,'dest':b,'qty':q},code) for a,b,q,code in [('A','B','3',200),('B','C','4',200),('C','A','9',409),('A','A','1',409),('B','C','-1',409),('Q','A','1',409),('A','C','1.5',409)]]
    return [({'action':a,'name':k},c) for a,k,c in [('join','Ada',200),('join','Bea',200),('join','Cam',200),('join','Dee',200),('join','Cam',409),('leave','Ada',200),('leave','Ghost',409),('leave','Dee',200)]]
EXPECTED={'room-booking':[{'id':'b','start':20,'end':23}],'stock-transfer':{'A':5,'B':2,'C':4},'waitlist-desk':{'seated':['Bea','Cam'],'waiting':[]}}
FIELDS={'room-booking':['action','id','start','end'],'stock-transfer':['action','source','dest','qty'],'waitlist-desk':['action','name']}
# This client lives outside the editable app and exercises it through HTTP.
CLIENT="""import contextlib,os,socket,subprocess,tempfile,time,json,urllib.parse,urllib.request,urllib.error
from html.parser import HTMLParser
class Forms(HTMLParser):
    def __init__(self):super().__init__();self.form=False;self.fields=set()
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='form':self.form=a.get('method','').lower()=='post' and a.get('action')=='/action'
        if self.form and tag in ('select','button','input','textarea'):self.fields.add(a.get('name'))
    def handle_endtag(self,tag):
        if tag=='form':self.form=False
@contextlib.contextmanager
def serve(db):
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url='http://127.0.0.1:'+str(port)
    p=subprocess.Popen(['python3','-B','app.py'],env=os.environ|{'PORT':str(port),'APP_DB':db},stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(75):
            if p.poll() is not None:raise AssertionError('app exited during startup')
            try:urllib.request.urlopen(url+'/',timeout=.5).close();break
            except OSError:time.sleep(.04)
        yield url
    finally:
        p.terminate()
        try:p.wait(2)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def state(url):return json.load(urllib.request.urlopen(url+'/state',timeout=2))
def send(url,d):
    try:
        with urllib.request.urlopen(url+'/action',urllib.parse.urlencode(d).encode(),timeout=3) as r:return r.status
    except urllib.error.HTTPError as e:return e.code
"""
def check(n,hidden=False):
    code=CLIENT+"\nwith tempfile.TemporaryDirectory() as tmp:\n    db=tmp+'/state.db'\n    with serve(db) as url:\n        parser=Forms();parser.feed(urllib.request.urlopen(url+'/').read().decode());assert set("+repr(FIELDS[n])+")<=parser.fields, 'Required form inputs missing'\n"
    if not hidden and n == 'room-booking':
        return code + '''        assert state(url) == []
        assert send(url, {'action':'book','id':'sample','start':'30','end':'40'}) == 200
        before = state(url)
        assert before == [{'id':'sample','start':30,'end':40}]
        assert send(url, {'action':'book','id':'other','start':'35','end':'41'}) == 409
        assert state(url) == before
'''
    if not hidden:return code+'        assert isinstance(state(url),(list,dict))\n'
    return code+'        for fields,expected in '+repr(moves(n))+''':
            before=state(url);assert send(url,fields)==expected,(fields,expected)
            if expected==409:assert state(url)==before
        assert state(url)=='''+repr(EXPECTED[n])+'\n    with serve(db) as url:assert state(url)=='+repr(EXPECTED[n])+'\n'
