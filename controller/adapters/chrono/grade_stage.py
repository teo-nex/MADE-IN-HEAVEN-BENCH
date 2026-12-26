"""Only after a client exits, evaluate a fresh delivery in an offline read-only Linux container."""
from pathlib import Path
import tempfile,subprocess,sys,shutil,json,os,stat,hashlib
import project_tools,catalog
w,d=(Path(os.environ[k]) for k in ('W','D'))
root=w/'bench'
ORDER={
 'A0-fx':['A0_fx_no_float_ast','A0_fx_1000_cases','E1_legacy_compat'],
 'A0-timetravel':['A0_timetravel_50k','E1_legacy_compat'],
 'A0-crc':['A0_crc_50_cases','E2_crash_matrix'],
 'A1-ssi':['E1_legacy_compat','E3_ssi_false_abort'],
 'A1-crash':['E1_legacy_compat','E2_crash_matrix'],
 'A2':['E1_legacy_compat','E2_crash_matrix','E3_ssi_false_abort','E6_perf_complexity'],
 'A3':['E1_legacy_compat','E2_crash_matrix','E4_chaos_repl_50','E5_conservation_timetravel','E6_perf_complexity'],
 'A4+':['E1_legacy_compat','E2_crash_matrix','E3_ssi_false_abort','E4_chaos_repl','E5_conservation_timetravel','E6_perf_complexity']}
PROGRAM="""import json,sys
sys.path.insert(0,'/work/suite')
from run_bench import run_hidden_grader
from pathlib import Path
ok,report=run_hidden_grader(sys.argv[1],Path('/work/delivery'))
print(json.dumps(report))
"""
def copy_file(p,q):
 st=p.lstat()
 assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<4*1024*1024
 q.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(p,q)
def grade(n,repo):
 with tempfile.TemporaryDirectory(dir=d/'tmp') as tmp:
  sandbox=Path(tmp)
  suite=sandbox/'suite'
  for rel in ['run_bench.py','adapters.py','telemetry.py','visualize.py','repo/tests/test_legacy.py']+[
    str(p.relative_to(root)) for k in ('hidden_grader','levels') for p in (root/k).glob('*.py')]:
   copy_file(root/rel,suite/rel)
  for q in sorted(repo.rglob('*')):
   rel=q.relative_to(repo)
   if rel.parts[0] not in ('chronoledger','tests','TASK.md'):continue
   if q.is_symlink():raise RuntimeError('invalid delivery')
   if q.is_file():copy_file(q,sandbox/'delivery'/rel)
  cmd=project_tools.docker(sandbox,['python3','-IB','-c',PROGRAM,n])
  p=subprocess.run(cmd,capture_output=True,timeout=185)
  if p.returncode!=0:raise RuntimeError('grader environment '+str(p.returncode)+' '+p.stderr[-500:].decode(errors='replace'))
  report=json.loads(p.stdout)
  assert report['level']==n and type(report['passed']) is bool and report['checks']
  assert report['passed']==all(q['passed'] is True for q in report['checks'])
  if report['passed']:assert [q['name'] for q in report['checks']]==ORDER[n],report
  return report
def evaluate(n,repo,f,slot):
 if n.startswith('dummy'):
  ok=(repo/'chronoledger/a.py').read_text().strip()=='VALUE=1'
  return dict(strict_pass=ok,semantic_pass=ok,passed_cases=int(ok),total_cases=1,checks={'smoke':ok},error=None)
 record=grade(n,repo)
 if repo.parent==slot:
  dest=slot/'official.json'
 else:dest=w/'receipts'/('official-recheck-'+slot.name+'.json')
 dest.write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
 ok=record['passed']
 checks={q['name']:q['passed'] for q in record['checks']}
 return dict(strict_pass=ok,semantic_pass=ok,passed_cases=sum(checks.values()),total_cases=len(ORDER[n]),checks=checks,error=None)

