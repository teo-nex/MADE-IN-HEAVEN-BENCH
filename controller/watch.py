"""Follow the existing local study, never call a model. Optional private round1 snapshots."""
import argparse,contextlib,fcntl,io,json,os,subprocess,sys,time,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import heaven as h
def command(*args):
    return subprocess.check_output(args,cwd=h.BASE,timeout=120,text=True,stderr=subprocess.STDOUT).strip()
def git(*args):return command('git',*args)
def busy(path):
    if not path.exists():return False
    with path.open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return True
    return False
def count(summary):
    counts=summary['counts']
    return sum(counts.get(k,0) for k in ('pass','fail','review','infra'))
def publish(folder,expected,done):
    repo='teo-nex/MADE-IN-HEAVEN-BENCH'
    h.require(git('remote','get-url','origin')=='https://github.com/'+repo+'.git','unexpected remote')
    h.require(command('gh','api','repos/'+repo,'--jq','.private')=='true','private repository required')
    h.require(git('branch','--show-current')=='feature/heaven' and git('rev-parse','HEAD')==expected,'checkout changed')
    remote=git('ls-remote','origin','refs/heads/main').split()[0]
    h.require(remote==expected,'upstream changed')
    root=h.BASE/'Results/round1'
    h.require(not git('status','--porcelain','--','Results/round1'),'report has manual edits')
    files=[]
    for name in ['README.md','attempts.csv','summary.json']:
        p=root/name
        h.require(p.resolve()==p and p.is_file(),'unsafe path')
        text=(folder/name).read_text()
        h.require(not any(k in text for k in ('/Users/','/Volumes/','Bearer ','api_key','prompt.txt','SECRET','ticket','/private/')),'unexpected report field')
        h.write(p,text)
        files.append(str(p.relative_to(h.BASE)))
    git('commit','--only','-m',f'Update paired evidence · {done}/200 local attempts','--',*files)
    new=git('rev-parse','HEAD')
    h.require(git('rev-parse','HEAD^')==expected,'checkout moved')
    git('push','origin',new+':refs/heads/main')
    h.require(git('ls-remote','origin','refs/heads/main').split()[0]==new,'push not confirmed')
    print('published',done,new,flush=True)
    return new
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--publish-round1',action='store_true')
    args=parser.parse_args()
    folder=h.ROOT/'overview'
    h.require(h.ROOT.is_dir(),'missing existing run')
    with (h.ROOT/'report.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return observe(args,folder)
def observe(args,folder):
    expected=git('rev-parse','HEAD')
    marker=h.BASE/'Results/round1/summary.json'
    last=count(h.read(marker)) if marker.exists() else 0
    if args.publish_round1:
        h.require(h.ROOT==Path.home()/'.heaven-bench/round1','only round1 can be published')
    end=time.monotonic()+86400
    previous=-1
    while time.monotonic()<end:
        with contextlib.redirect_stdout(io.StringIO()):h.report(folder)
        stats=h.read(folder/'summary.json')
        done=count(stats)
        active=any(busy(p) for p in [h.ROOT/'long/lock',*h.ROOT.glob('core/*/lock')])
        if done!=previous:
            print(stats['utc'],done,stats['pairs'],stats['counts'],flush=True)
            previous=done
        complete=done==200
        if complete and not active and not (h.ROOT/'blind').exists():
            from campaign import packet
            packet(h.ROOT/'long',h.ROOT/'blind')
        if args.publish_round1 and done>last and (done//20>last//20 or not active):
            try:
                expected=publish(folder,expected,done)
                last=done
            except Exception:
                traceback.print_exc()
                if git('rev-parse','HEAD')!=expected:args.publish_round1=False
        if not active:
            if not complete:
                print(f'PAUSED · {done}/200 · no active runner · unresolved slots preserved',flush=True)
                return 2
            break
        time.sleep(60)
    print('observer finished',flush=True)
if __name__=='__main__':sys.exit(main())
