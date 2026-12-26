"""Private reference server. Used solely to qualify the HTTP evaluator."""
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler,HTTPServer
from urllib.parse import parse_qs

def run(kind,fields):
    conn=sqlite3.connect(os.environ['APP_DB'])
    conn.execute('CREATE TABLE IF NOT EXISTS snapshot (id INTEGER PRIMARY KEY, payload TEXT)')
    def read():
        r=conn.execute('SELECT payload FROM snapshot WHERE id=1').fetchone()
        return json.loads(r[0]) if r else {'room-booking':[],'stock-transfer':{'A':8,'B':3,'C':0},'waitlist-desk':{'seated':[],'waiting':[]}}[kind]
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data):
            self.send_response(status);self.end_headers();self.wfile.write(data.encode())
        def do_GET(self):
            if self.path=='/state':return self.reply(200,json.dumps(read()))
            self.reply(200,"<form action='/action' method='POST'>"+''.join(f"<input name='{k}'>" for k in fields)+"<button>Save</button></form>")
        def do_POST(self):
            d={k:v[0] for k,v in parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode()).items()};s=read()
            try:
                a=d['action']
                if kind=='room-booking':
                    k=d['id']
                    if a=='book':
                        l,h=int(d['start']),int(d['end']);assert l<h and all(r['id']!=k and (r['end']<=l or r['start']>=h) for r in s);s.append(dict(id=k,start=l,end=h))
                    else:assert a=='cancel';s.remove(next(r for r in s if r['id']==k))
                elif kind=='stock-transfer':
                    x,y=d['source'],d['dest'];q=int(d['qty']);assert a=='transfer' and x!=y and x in s and y in s and 0<q<=s[x];s[x]-=q;s[y]+=q
                else:
                    k=d['name'];u,v=s['seated'],s['waiting']
                    if a=='join':assert k not in u+v;(u if len(u)<2 else v).append(k)
                    else:
                        assert a=='leave';(u if k in u else v).remove(k)
                        if len(u)<2 and v:u.append(v.pop(0))
                conn.execute('INSERT OR REPLACE INTO snapshot VALUES (1,?)',[json.dumps(s)]);conn.commit();self.reply(200,'ok')
            except (AssertionError,ValueError,KeyError,StopIteration):self.reply(409,'rejected')
    HTTPServer(('127.0.0.1',int(os.environ['PORT'])),Handler).serve_forever()
