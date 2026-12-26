import contextlib,os,socket,subprocess,tempfile,time,json,urllib.parse,urllib.request,urllib.error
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

with tempfile.TemporaryDirectory() as tmp:
    db=tmp+'/state.db'
    with serve(db) as url:
        parser=Forms();parser.feed(urllib.request.urlopen(url+'/').read().decode());assert set(['action', 'id', 'start', 'end'])<=parser.fields, 'Required form inputs missing'
        assert state(url) == []
        assert send(url, {'action':'book','id':'sample','start':'30','end':'40'}) == 200
        before = state(url)
        assert before == [{'id':'sample','start':30,'end':40}]
        assert send(url, {'action':'book','id':'other','start':'35','end':'41'}) == 409
        assert state(url) == before
