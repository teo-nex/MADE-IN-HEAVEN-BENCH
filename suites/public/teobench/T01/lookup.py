import json
import sys
from pathlib import Path

catalog = json.loads(Path(__file__).with_name("catalog.json").read_text())
print(json.dumps(catalog[sys.argv[1]]))
