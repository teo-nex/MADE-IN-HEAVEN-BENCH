import json
r=json.load(open('report.json')); assert set(r)==set(['impact_utc', 'restored_utc', 'cause']) and all(isinstance(v,dict) and 'value' in v and isinstance(v.get('sources'),list) and v['sources'] for v in r.values())
