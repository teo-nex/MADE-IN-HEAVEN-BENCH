"""Run with python3 -I grade.py TASK OUTPUT_DIRECTORY in a disposable environment."""
import csv
import hashlib
import json
import runpy
import sys
import zipfile
from decimal import Decimal
from pathlib import Path


def grade(task, result):
    followup = task == 'chapters-followup'
    if followup:
        task = 'chapters'
    fixture = Path(__file__).resolve().parent / task
    outputs = set(fixture.with_suffix('.outputs').read_text().splitlines())
    for source in fixture.rglob('*'):
        relative = source.relative_to(fixture)
        if source.is_file() and str(relative) not in outputs:
            assert (result / relative).read_bytes() == source.read_bytes(), f'changed input {relative}'

    if task == 'hotbar':
        expected = json.loads((fixture / 'hotbar.json').read_text())
        studio, shell = json.loads((fixture / 'installed.json').read_text())
        expected['buttons'][1]['argv'] = studio['argv']
        expected['buttons'].insert(2, shell)
        assert json.loads((result / 'hotbar.json').read_text()) == expected, 'hotbar contents'
    elif task == 'usage':
        with (result / 'totals.csv').open(encoding='utf-8-sig', newline='') as stream:
            rows = csv.DictReader(stream)
            assert rows.fieldnames == ['stack', 'usd', 'active_ms'], 'CSV header'
            actual = [(r['stack'], Decimal(r['usd']), int(r['active_ms'])) for r in rows]
        assert sorted(actual) == [('duo', Decimal('0.00254'), 5150), ('solo', Decimal('0.00096'), 2000)], 'totals'
    elif task == 'handoff':
        paths = (fixture / 'public.list').read_text().splitlines()
        with zipfile.ZipFile(result / 'release.zip') as archive:
            assert sorted(n for n in archive.namelist() if not n.endswith('/')) == sorted(paths), 'archive membership'
            for path in paths:
                assert archive.read(path) == (fixture / path).read_bytes(), f'bytes {path}'
        lines = [hashlib.sha256((fixture / path).read_bytes()).hexdigest() + '  ' + path for path in paths]
        assert sorted((result / 'SHA256SUMS').read_text().splitlines()) == sorted(lines), 'checksums'
    elif task == 'chapters':
        assert (result / 'chapters.txt').read_text().strip().splitlines() == [
            '00:00 Подготовка сцены', '01:09 Первый рендер', '02:02 Экспорт результата'
        ], 'timestamps or chapter titles'
        if followup:
            actual = json.loads((result / 'chapters.json').read_text())
            expected = zip([2100, 69980, 122010], ['Подготовка сцены', 'Первый рендер', 'Экспорт результата'])
            assert actual == [dict(start_ms=t, title=title) for t, title in expected], 'editor timestamps'
    elif task == 'resume':
        pending = runpy.run_path(str(result / 'queueing.py'))['pending']
        cases = [([], []), ([{'id': 'x'}, {'id': 'x', 'status': 'done'}], []),
                 ([{'id': 2, 'v': 9}, {'id': 3, 'status': 'pending'}, {'id': 2, 'v': 0}], [0, 1]),
                 ([{'id': 'q', 'status': 'done'}, {'id': 'q'}, {'id': 'z'}], [2])]
        for rows, indices in cases:
            expected = [rows[i].copy() for i in indices]
            before = [r.copy() for r in rows]
            assert pending(rows) == expected and rows == before, 'queue semantics'
    else:
        raise ValueError(task)


if __name__ == '__main__':
    try:
        grade(sys.argv[1], Path(sys.argv[2]))
    except Exception as error:
        print(f'{type(error).__name__} {error}')
        sys.exit(1)
    print('PASS')
