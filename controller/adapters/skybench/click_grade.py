"""Recreate the upstream Click test suite outside the agent workspace."""
import os,sys,shutil,tempfile,hashlib
from pathlib import Path
import project_tools
w=Path(os.environ['W'])
sys.path.insert(0,str(w/'bench/benchmarks/click-5bugs-bench'))
import bench
def grade(repo):
    with tempfile.TemporaryDirectory(dir=Path(os.environ['D'])/'tmp') as tmp:
        clone=Path(tmp)/'pristine'
        bench.prepare(clone)
        for file in (clone/'src/click').glob('*.py'):
            candidate=repo/'src/click'/file.name
            if not candidate.is_file() or candidate.is_symlink():return False
            shutil.copyfile(candidate,file)
        if project_tools.sha(repo/'tests/test_regressions.py')!=bench.PUBLIC_TESTS_SHA256:return False
        (clone/'tests/test_private_grade.py').write_text(bench.private_tests())
        res=project_tools.run(clone,['python3','-B','-m','pytest','-p','no:cacheprovider','-q','tests/test_regressions.py','tests/test_private_grade.py',*bench.BASE_SUITE])
        (repo.parent/'click-grade.log').write_text(res['output'])
        if res['exit'] not in (0,1):raise RuntimeError('Click environment: '+res['output'][-400:])
        return res['exit']==0 and '407 passed' in res['output']
