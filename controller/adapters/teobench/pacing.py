import fcntl,time,os
from pathlib import Path
def delay(deadline):
 started=time.monotonic()
 with (Path(os.environ['W'])/'last_request').open('a+') as fd:
  fcntl.flock(fd,fcntl.LOCK_EX);fd.seek(0)
  earliest=float(fd.read().strip() or 0)+4.08
  now=time.monotonic()
  if max(now,earliest)>=deadline:raise TimeoutError('trial')
  if now<earliest:time.sleep(earliest-now)
  if time.monotonic()>=deadline:raise TimeoutError('trial')
  fd.seek(0);fd.truncate();fd.write(str(time.monotonic()));fd.flush()
 return round(time.monotonic()-started,4)
