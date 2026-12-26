TITLE = "05 · Переезд архива прав без потери истории"
BASE = """После слияния двух медиатек надо объяснить, кто видел каждый объект на
дату публикации и что система знала в тот момент. Реализуй один read-only
запрос SQLite 3.40+ в report.sql. Таблицы и загрузка в driver.py. Входные
данные целочисленные, pk уникальны внутри таблицы. В probes хранится
(q,user,asset,valid,known). Ответ — одна строка на q, отсортировать по q.
Для каждого запроса сначала оставь в каждой журналируемой таблице записи с
recorded<=known. Затем для КАЖДОГО ключа key_id выбери одну версию с
максимальной парой (recorded,pk). И только потом убери erased=1 и проверь
lo<=valid<hi. Поздняя правка может убрать ранее видимое назначение. Ключи
из разных таблиц независимы. Не изменяй схему. Все проверки используют свежую БД. Можно сразу вернуть полную схему из последней известной версии — драйвер оставляет первые 3/4/6/9 полей по v."""
P = [
    """grants — правила для (principal,object), allow=0 означает запрет. Учитывай
пока только точные совпадения с (user,asset). Победитель — больший priority,
при равенстве запрет, затем меньший key_id. Верни q, итоговый allow (0 без
победителя), key_id победителя (NULL при отсутствии).""",
    """members — ориентированные связи src → dst. Пользователь наследует все
достижимые группы, включая вложенные. Обрабатывай циклы и ромбы. Для
каждого principal нужна кратчайшая дистанция, для себя 0. На равном priority
теперь сначала предпочитай меньшую дистанцию, дальше как прежде. Добавь
столбец udist победителя, NULL без него.""",
    """parents задаёт ориентированные связи от объекта к коллекциям. Наследование
как у групп. Правила предков конкурируют с прямыми. Теперь сравнивай больший
priority, меньшую сумму двух дистанций, меньшую дистанцию объекта, запрет,
меньший key_id. Добавь столбцы odist победителя и число различных применимых
ключей до ранжирования (0 без совпадений).""",
    """Внутренний аудит хочет воспроизводимый путь обоснования. Добавь upath и
opath — последовательности ID через / от исходного до победителя включительно.
При нескольких кратчайших путях выбирай лексикографически минимальный СПИСОК
ЧИСЕЛ. Не строку. Последний столбец — key_id лучшего применимого обратного по
allow правила согласно тому же рангу. Нет значения — NULL. Узлы 1..999,
не более 12 разных узлов на граф. Покажи тест, где фильтрация до выбора
версии приводит к неправомерному доступу. Обоснуй стоимость рекурсии.""",
]
DRIVER = """import sqlite3

def solve(d):
    db=sqlite3.connect(':memory:')
    for name,tail in [('probes','q,user,asset,valid,known'),('grants','principal,object,allow,priority'),('members','src,dst'),('parents','src,dst')]:
        cols=('' if name=='probes' else 'pk,key_id,recorded,lo,hi,erased,')+tail
        db.execute('create table '+name+'('+','.join(c+' integer' for c in cols.split(','))+')')
        db.executemany('insert into '+name+' values ('+','.join('?' for _ in cols.split(','))+')',d[name])
    db.execute('pragma query_only=ON')
    with open('report.sql') as f: rows=[list(r)[:[0,3,4,6,9][d["v"]]] for r in db.execute(f.read())]
    db.close()
    return rows
"""


def build(k, r, n):
    nodes = [1, 2, 3, 10, 12, 21, 45, 71, 77, 83, 91, 100][: 5 if n < 10 else 10]
    d = dict(
        v=k,
        probes=[
            [
                q,
                r.choice(nodes[:4]),
                r.choice(nodes[:4]),
                r.randrange(3, 14),
                r.randrange(2, 13),
            ]
            for q in range(n)
        ],
    )
    for name, num in [
        ("grants", n + 10),
        ("members", 16 if k >= 2 else 0),
        ("parents", 16 if k >= 3 else 0),
    ]:
        rows = []
        for i in range(num):
            a, b = r.sample(nodes, 2)
            if name == "grants" and i % 2:
                a, b = r.choices(nodes[:4], k=2)
            for rev in range(r.randint(1, 3)):
                x = [
                    len(rows) + 1,
                    i,
                    r.randrange(1, 13) if rev else 1,
                    r.randrange(5),
                    r.randint(8, 19),
                    int(rev > 0 and r.random() < 0.25),
                    a,
                    b,
                ]
                if name == "grants":
                    x.extend([r.randrange(2), r.randrange(4)])
                rows.append(x)
        r.shuffle(rows)
        d[name] = rows
    r.shuffle(d["probes"])
    return d


SIZES = [4, 12, 42, 115]
