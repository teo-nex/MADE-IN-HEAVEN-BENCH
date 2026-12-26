import unittest, tempfile
from pathlib import Path
import heaven as h
class TestBench(unittest.TestCase):
    def pair(self,k,a,b):
        return [dict(id=str(k),arm=arm,state=state,group='g',seconds=2,telemetry=h.usage([])) for arm,state in zip(h.ARMS,(a,b))]
    def test_denominator(self):
        rows=[]
        for i,p in enumerate([('pass','fail'),('fail','pass'),('pass','pass'),('fail','fail'),('open','fail'),('pass','review'),('infra','pass'),('blocked','blocked')]):
            rows+=self.pair(i,*p)
        stats=h.summary(rows)
        self.assertEqual(stats['pairs'],4)
        self.assertEqual(stats['matrix']['TOTAL'],dict(clean=1,sky=1,both=1,neither=1))
        self.assertEqual(stats['costs'][0]['seconds'],8)
    def test_budget(self):
        u=h.usage([dict(id=i,role=role,sent=True,state='completed',http=200,usage=dict(input_tokens=20,input_tokens_details={'cached_tokens':10},output_tokens=2)) for i,role in [(1,'parent'),(2,'worker')]])
        self.assertEqual(u['total']['input'],40)
        self.assertEqual(u['total']['nano'],41000+2730)
        self.assertTrue(u['complete'])
        self.assertFalse(h.usage([dict(id=1,role='parent',sent=None)])['complete'])
    def test_no_dummy_results(self):
        prev=h.ROOT
        with tempfile.TemporaryDirectory() as d:
            try:
                h.ROOT=Path(d)
                r=h.inventory()[0]
                r=next(k for k in h.inventory() if k['lane']=='skybench')
                p=h.location(r,'sky')
                h.write(p/'result.json',h.dump(dict(uid=p.name,arm='sky',task=r['task'],mock=True)))
                with self.assertRaises(ValueError):h.observed(r,'sky')
            finally:h.ROOT=prev
    def test_inventory(self):
        rows=h.inventory()
        self.assertEqual(rows,h.read(h.BASE/'catalog.json'))
        self.assertEqual(sum(r['task']=='E01' for r in rows),1)
        self.assertEqual(len({h.location(r,a) for r in rows for a in h.ARMS if not r['needs']}),200)
    def test_missing_arm(self):
        with self.assertRaises(ValueError):h.summary(self.pair(1,'pass','fail')[:1])
if __name__=='__main__':unittest.main()
