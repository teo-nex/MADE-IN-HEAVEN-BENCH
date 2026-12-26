"""Paired first attempts on the Longhaul suite. Study artifacts stay outside the checkout."""
import os, sys, json, fcntl, shutil, secrets
from pathlib import Path
src=Path(__file__).resolve().parents[1]/"suites/longhaul"
sys.path.insert(0,str(src))
import campaign as c
from suite import NAMES,adapter,release,digest,require,load,hashes

root=Path(os.environ["D"])/"long"
root.mkdir(exist_ok=True)
lock=(root/"lock").open("a")
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
arms=("clean","sky")
steps=[]
for v in range(1,5):
    for i,n in enumerate(["meter","dispatch","access","brief","formula","spool","prompt","replica","night"]):
        for a in (arms if (i+v)%2 else arms[::-1]):
            steps.append(dict(task=n,stage=v,seed=37,arm=a,uid=f"37-{n}-{v}-{a}",seconds_limit=7200 if n=="night" else 3600))
version=c.fingerprint()
if not (root/"plan.json").exists():
    c.save(root/"plan.json",dict(version=version,secret=secrets.randbits(96),limit_usd=100,steps=steps))
    (root/"plan.sha256").write_text(digest((root/"plan.json").read_bytes())+"\n")
    (root/"slots").mkdir()
plan=c.read_plan(root)
require(plan["version"]==version and plan["steps"]==steps,"trial drift")
engine=adapter()
from runner import clients,meter,wire
import subprocess
actual=load(subprocess.check_output([clients.STOCK/"sky-rs","--version"]))
require(actual["version"]=="0.1.0-beta.5.0.10" and actual["source_commit"]=="59f5abea5bfe7caa036142738d0e2de910d56d2b","Sky pin")
require(engine.invoke({"probe":b"ok"},["cat","probe"])[:2]==(0,b"ok"),"Podman preflight")
meter.LIMIT.update(parent=180,worker=180)
print("PREPARED",actual["version"],wire.models(),len(steps),flush=True)
if sys.argv[1:]==["--measure"]:
    for r in steps:
        if c.receiver(root,r).exists():continue
        prior=c.collect(root,plan)
        total=sum(x["usage"]["total"].get("nano",0) for x in prior)
        require(total<plan["limit_usd"]*10**9,"review cost before continuing")
        if len(prior)>=3 and all(not x["usage"]["total"].get("input") for x in prior[-3:]):raise RuntimeError("three missing traffic receipts")
        slot=c.slotpath(root,r)
        before,outputs=release(r["task"],r["stage"],r["seed"],c.carry(root,r))
        print("START",r["uid"],flush=True)
        if slot.exists():
            require((slot/"result.json").exists(),"preserved incomplete client, no resubmit")
            result=load((slot/"result.json").read_bytes())
            require(load((slot/"before.json").read_bytes())==hashes(before),"baseline drift")
            calls=clients.lines(slot/"calls.jsonl")
        else:
            clients.TIMEOUT=r["seconds_limit"]
            result,_,calls=clients.execute(slot,r["arm"],before["TASK.md"].decode(),before,outputs)
        row=c.assess(slot,r,before,result,calls,plan["secret"])
        c.save(c.receiver(root,r),row)
        print("DONE",r["uid"],row["protocol"],row["marks"],row["usage"]["complete"],flush=True)
    print("END",flush=True)

