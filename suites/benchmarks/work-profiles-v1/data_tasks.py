"""Reproducible business datasets; grading is exact on cents, milliseconds or counts."""
import csv
import json
import random
from collections import defaultdict
from io import StringIO

TASKS={
 'ledger-close':('Close the February payments ledger in UTC. Deduplicate identical event IDs, ignore declined payments, recognize a refund on its event date with negative sign and ignore events outside February 2026. Return net cents by store.', 'store'),
 'sensor-exposure':('Calculate each station’s time-weighted temperature over minutes [120,480) of day 0. A reading holds until the next sample. At the same station and minute keep the greatest sequence number. Emit mean in thousandths of a degree Celsius rounded half up.', 'station'),
 'support-hours':('Calculate active minutes per support queue inside the period [100,700). Intervals are half-open. Merge overlaps and touching intervals within a queue, trim to the period and count each minute once. Duplicate incident IDs represent identical data.', 'queue')
}
def build(name):
    rng=random.Random(74189+list(TASKS).index(name))
    groups=['amber','blue','cobalt','dove','elm','flint']
    rows=[];answer={}
    if name=='ledger-close':
        fields=['event_id','store','utc_date','kind','cents','status'];sums=defaultdict(int)
        for k in range(150):
            g=rng.choice(groups);month=rng.choice([1,2,2,2,2,3]);kind=rng.choice(['payment','payment','refund'])
            val=rng.randrange(9,24000);status=rng.choice(['settled','settled','settled','declined'])
            row=[f'ev{k}',g,f'2026-{month:02}-{rng.randint(1,28):02}',kind,val,status];rows.append(row)
            if k%4==0:rows.append(row)
            if month==2 and status=='settled':sums[g]+=val if kind=='payment' else -val
        answer=dict(sums)
    elif name=='sensor-exposure':
        fields=['station','minute','seq','temp_millic'];by=defaultdict(dict)
        for g in groups:
            for t in [0,*sorted(rng.sample(range(1,600),21))]:
                for seq in range(1,2+(t%3==0)):
                    v=rng.randint(4000,31000);rows.append([g,t,seq,v]);by[g][t]=v
            times=sorted(by[g]);total=sum(max(0,min(480,b)-max(120,a))*by[g][a] for a,b in zip(times,times[1:]+[600]))
            answer[g]=(total+180)//360
    else:
        fields=['incident','queue','opened_min','closed_min'];active=defaultdict(set)
        for k in range(150):
            g=rng.choice(groups);start=rng.randrange(-50,780);end=start+rng.randrange(1,65)
            row=[f'i{k}',g,start,end];rows.append(row)
            if k%5==0:rows.append(row)
            active[g].update(range(max(start,100),min(end,700)))
        answer={g:len(v) for g,v in active.items()}
    rng.shuffle(rows)
    out=StringIO();w=csv.writer(out,lineterminator='\n');w.writerow(fields);w.writerows(rows)
    return out.getvalue(),answer
def fixture(name,p):
    data,_=build(name)
    (p/'records.csv').write_text(data)
    (p/'result.json').write_text('{}\n')
    return TASKS[name][0]+' Deliver result.json as a JSON object mapping every '+TASKS[name][1]+' name to an integer. The CSV is the source of truth.'
def valid(name,value):
    expected=build(name)[1]
    return type(value) is dict and value.keys()==expected.keys() and all(type(value[k]) is int and value[k]==v for k,v in expected.items())
