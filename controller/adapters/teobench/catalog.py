from pathlib import Path
import hashlib
def tree(p):
 out={}
 for f in sorted(p.rglob('*')):
  path=f.relative_to(p)
  if any(k in ('.sky-agent','.codex','__pycache__','.pytest_cache') for k in path.parts):continue
  if f.is_symlink():out[path.as_posix()]='invalid-symlink';continue
  if f.is_file():out[path.as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
 return out
