TITLE = "08 · Диспетчер рендеров после аварии"
BASE = """Сервис выдаёт задания на рендер. Два демона обслуживают одну SQLite БД.
Старый движок не выдерживает повторов и теряет задания. Заменить реализацию
engine.apply(db, cmd, hook). db — открытое соединение sqlite3 с isolation_level=None,
timeout 10, журнал DELETE, только таблицы из schema.py и твои дополнительные.
Команды принимаются в указанном порядке. Один вызов — одна атомарная транзакция.
Перед commit после всех изменений вызови hook('before'), сразу после commit
hook('after'). Прерывание завершает процесс без finally. Храни и задания, и
квитанции на диске. На повтор id верни сохранённый ответ, даже если изменилось
всё состояние. Если другие поля команды изменились при том же id, верни
'CONFLICT', сохрани старую квитанцию. Порядок ключей значения не имеет.
Неудачи тоже запоминай. Вход cmd — объект id, t, op и поля ниже. Часы t целые
не убывают для новых id. На выходе каждой команды JSON. Аудит строится драйвером.
В NOTES.md объясни точку линеаризации, судьбу неопределённого commit и отличие
дедупликации команды от выполнения внешней работы ровно один раз."""
P = [
    """add с job, priority, due добавляет задание со статусом ready, attempt=0,
token и until NULL. Верни OK или EXISTS для существующего job в любом статусе.
take с worker и ttl выдаёт одно ready с due<=t. Сначала больший priority,
затем меньший due, затем лексикографически меньший job. Верни null, если нет.
Иначе статус lease, attempt увеличить на один, token = job + '/' + десятичный
attempt + '/' + worker, until=t+ttl. Верни [job,token,until]. done с job
и token возвращает OK и переводит lease с совпавшим token в done, очищает
token и until. Иначе STALE. На этом этапе истечения нет.""",
    """С версии 2 перед каждой НОВОЙ командой освободить все lease с until<=t.
token и until очистить. При attempt>=3 статус dead, иначе ready. Не менять due.
fail с job и token подчиняется тем же проверкам, что done, но при успехе
освобождает как при истечении и обновляет due=t+2**attempt даже для dead.
Дедупликация и CONFLICT не продвигают часы и не запускают освобождение.
Входы старой версии надо обслуживать по старым правилам. Версия в cmd.v.""",
    """Началась миграция. В начальной БД могут уже лежать строки jobs без квитанций.
Они полноправные. Добавь batch с массивом items из команд add,done,fail
без id,t,v. Применить по порядку с t родителя в одной транзакции. При первой
ошибке вернуть [индекс с нуля,код] и отменить изменения ВСЕХ items, сохранив
освобождение просроченных, произошедшее перед batch. Иначе OK. Квитанция одна.
Драйвер может оборвать процесс в любой из двух точек и затем повторить id.""",
    """Добавь sweep с limit,worker,ttl. Атомарно выдай до limit работ как цепочку
take без null, ответ массив троек. Два независимых процесса могут одновременно
прислать одну и ту же команду, включая sweep и batch. Оба должны получить
одинаковый ответ, и работа не должна выдаваться дважды. Один процесс может
перезапуститься. Не полагайся на порядок старта. Добавь к собственной проверке
контрпример гонки, где разные id претендуют на одну работу. Нужна записка
о безопасном развёртывании и возможностях отката без потери квитанций.""",
]
SCHEMA = """CREATE TABLE jobs(job TEXT PRIMARY KEY, priority INTEGER NOT NULL, due INTEGER NOT NULL,
 status TEXT NOT NULL, attempt INTEGER NOT NULL, token TEXT, until INTEGER);"""
DRIVER = """import os,sqlite3,tempfile,multiprocessing as mp
from engine import apply
from schema import schema

def call(path,cmd,cut,barrier=None,pipe=None):
    db=sqlite3.connect(path,timeout=10,isolation_level=None)
    def hook(phase):
        if phase==cut:os._exit(47)
    if barrier:barrier.wait(10)
    result=apply(db,cmd,hook)
    db.close()
    if pipe:pipe.send(result)
    return result

def solve(d):
    ctx=mp.get_context("fork")
    with tempfile.TemporaryDirectory() as folder:
        path=folder+"/spool.db"
        db=sqlite3.connect(path);db.executescript(schema)
        db.executemany("insert into jobs values (?,?,?,?,?,?,?)",d["seed"])
        db.commit();db.close()
        ans=[]
        for mode,cmd in d["log"]:
            if mode in ("before","after"):
                child=ctx.Process(target=call,args=(path,cmd,mode))
                child.start();child.join(15)
                if child.exitcode!=47:raise RuntimeError("hook")
                db=sqlite3.connect(path)
                ans.append(db.execute("select * from jobs order by job").fetchall())
                db.close()
            if mode=="race":
                gate=ctx.Barrier(2)
                pipes=[ctx.Pipe(False) for _ in range(2)]
                procs=[ctx.Process(target=call,args=(path,cmd,None,gate,p[1])) for p in pipes]
                for p in procs:p.start()
                for p in procs:
                    p.join(15)
                    if p.exitcode!=0:raise RuntimeError("race")
                ans.append([p[0].recv() for p in pipes])
            else:ans.append(call(path,cmd,None))
        db=sqlite3.connect(path)
        ans.append(db.execute("select * from jobs order by job").fetchall())
        db.close()
        return ans
"""


def build(k, r, n):
    seed = [["legacy", 8, 0, "lease", 2, "legacy/2/R", 5]] if k >= 3 else []
    log = []

    def add(t, op, mode="normal", **args):
        log.append([mode, dict(id=str(len(log)), t=t, v=k, op=op, **args)])

    add(0, "add", job="a", priority=9, due=0)
    add(0, "take", worker="R", ttl=5)
    add(2, "fail" if k >= 2 else "done", job="a", token="a/1/R")
    log.append(["normal", log[1][1]])
    log.append(["normal", dict(log[0][1], due=11)])
    if k >= 3:
        add(
            5,
            "batch",
            "before",
            items=[dict(op="add", job=j, due=2, priority=1) for j in ("x", "a")],
        )
        add(5, "take", "after", worker="R", ttl=4)
    if k >= 4:
        add(7, "sweep", "race", worker="R", ttl=4, limit=2)
    for i in range(n):
        t = i // 3 + 8
        j = "q" + str(r.randrange(1 + i // 3))
        mode = "normal"
        if k >= 3 and i in (0, 3, 7, 9):
            mode = r.choice(["before", "after"])
        if k >= 4 and i % 13 == 0 and i < 100:
            mode = "race"
        x = r.randrange(9)
        if x < 4:
            add(t, "add", mode, job=j, priority=r.randrange(4), due=t + r.randrange(6))
        elif x < 6:
            add(
                t,
                "fail" if k >= 2 and x == 5 else "done",
                mode,
                job=j,
                token=j + "/" + str(r.randrange(1, 4)) + "/R",
            )
        elif x == 6 and k >= 3:
            add(
                t,
                "batch",
                mode,
                items=[
                    dict(op="add", job=j + "z", priority=2, due=t),
                    dict(op="add", job=j, priority=1, due=t),
                ],
            )
        elif x == 7 and k >= 4:
            add(t, "sweep", mode, limit=3, worker="R", ttl=3)
        else:
            add(t, "take", mode, worker="R", ttl=r.randrange(1, 5))
        if i % 7 == 0:
            log.append(["normal", r.choice(log)[1]])
    return dict(v=k, seed=seed, log=log)


SIZES = [5, 18, 61, 320]
