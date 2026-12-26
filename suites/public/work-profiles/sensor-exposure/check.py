import json,csv
r=json.load(open('result.json'));names={x['station'] for x in csv.DictReader(open('records.csv'))};assert set(r)==names and all(type(v) is int for v in r.values())
