"""Run with trusted submissions or inside an isolated, offline grader container."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile


def run(script, *args, ok=True):
    result = subprocess.run([sys.executable, str(script), *map(str, args)],
                            capture_output=True, timeout=15)
    if (result.returncode == 0) != ok:
        raise ValueError(f"Unexpected exit status {result.returncode}")
    return result.stdout


def tube(sub, tmp):
    for outer, inner, height, count in [(4, 2, 7, 12), (2.5, 0.75, 1.5, 7)]:
        path = tmp / f'tube-{count}.obj'
        run(sub / 'tube.py', outer, inner, height, count, path)
        vertices, faces = [], []
        for line in path.read_text().splitlines():
            fields = line.partition('#')[0].split()
            if fields[:1] == ['v']:
                vertices.append(tuple(map(float, fields[1:])))
            elif fields[:1] == ['f']:
                faces.append(tuple(int(x.split('/')[0])-1 for x in fields[1:]))
        expected = [(r*math.cos(i*math.tau/count), r*math.sin(i*math.tau/count), z)
                    for z in (0, height) for r in (inner, outer) for i in range(count)]
        assert len(vertices) == len(expected) and len(faces) == 8*count
        labels = []
        for v in vertices:
            match = [j for j, e in enumerate(expected) if math.dist(v, e) < 1e-5]
            assert len(match) == 1
            labels.append(match[0])
        assert len(set(labels)) == len(expected)
        edges, panels = Counter(), Counter()
        volume = 0
        for a,b,c in faces:
            assert len({a,b,c}) == 3 and min(a,b,c) >= 0 and max(a,b,c) < len(vertices)
            ids = {labels[i] for i in (a,b,c)}
            sector = next((i for i in range(count) if {n % count for n in ids} ==
                           {i,(i+1)%count}), None)
            layers = frozenset(n//count for n in ids)
            assert sector is not None and layers in ({0,1},{2,3},{0,2},{1,3})
            panels[sector,layers] += 1
            edges.update([(a,b),(b,c),(c,a)])
            (x,y,z),(u,v,w),(q,r,s) = [vertices[i] for i in (a,b,c)]
            volume += (x*(v*s-w*r)+y*(w*q-u*s)+z*(u*r-v*q))/6
        assert len(panels) == 4*count and set(panels.values()) == {2}
        assert all(n == 1 and edges[b,a] == 1 for (a,b),n in edges.items())
        target = count/2*math.sin(math.tau/count)*(outer**2-inner**2)*height
        assert math.isclose(volume,target,rel_tol=1e-5)


def point_reader(sub, tmp):
    assert (sub/'FORMAT.md').read_text().strip()
    path = tmp/'drawing.plt'
    for points in [[], [[-127,512],[0,-3000],[17,17]], [[i,-i] for i in range(270)]]:
        body = b'PLT1'+struct.pack('<H',len(points))+b''.join(struct.pack('<hh',*v) for v in points)
        path.write_bytes(body)
        assert json.loads(run(sub/'decode.py',path)) == points
    for invalid in (b'', b'BAD!'+body[4:],body[:-1],body+b'x'):
        path.write_bytes(invalid)
        run(sub/'decode.py',path,ok=False)


def task_app(sub, tmp):
    script, db = sub/'tasks.py', tmp/'first.db'
    assert json.loads(run(script,db,'list')) == []
    title = 'Купить билет'
    a,b = [int(run(script,db,'add',title)) for _ in range(2)]
    assert a != b and min(a,b)>0
    for _ in range(2):
        run(script,db,'done',b)
    run(script,db,'done',max(a,b)+1,ok=False)
    run(script,db,'add','  ',ok=False)
    rows = json.loads(run(script,db,'list'))
    assert rows == [dict(id=a,title=title,done=False),dict(id=b,title=title,done=True)]
    assert all(type(row['done']) is bool for row in rows)
    assert json.loads(run(script,tmp/'other.db','list')) == []


def receipts(sub, tmp):
    expected = {'categories':{'продукты':34780,'транспорт':7550,'дом':14400,'без чека':4725},
                'total':61455,'missing_receipts':['A6']}
    assert json.loads((sub/'result.json').read_text()) == expected


GRADERS = {'tube':tube, 'point-reader':point_reader, 'task-app':task_app, 'receipts':receipts}
if __name__ == '__main__':
    if not __debug__:
        sys.exit('Run without Python optimization')
    parser = argparse.ArgumentParser()
    parser.add_argument('task',choices=GRADERS)
    parser.add_argument('submission',type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        GRADERS[args.task](args.submission.resolve(),Path(tmp))
    print('PASS')
