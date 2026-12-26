from pathlib import Path
import sys
def receipt(run,sha):
 base=Path(__file__).resolve().parents[1]/'materials/sky-0.1.0-beta.5.0.9-macos-arm64'
 sys.path[:0]=[str(base),str(base/'runtime')]
 import sky
 return sky.candidate_receipt(run,sha)
