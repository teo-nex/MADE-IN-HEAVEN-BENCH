import json


def apply(db, cmd, hook):
    db.execute("begin immediate")
    db.execute(
        "create table if not exists log(id text primary key, payload text,result text)"
    )
    i = cmd["id"]
    t = cmd["t"]
    payload = json.dumps(cmd, sort_keys=True)
    old = db.execute("select payload,result from log where id=?", (i,)).fetchone()

    def apply_one(c):
        op = c["op"]
        if op == "add":
            row = db.execute(
                "insert or ignore into jobs values (?,?,?,'ready',0,NULL,NULL)",
                (c["job"], c["priority"], c["due"]),
            )
            return "OK" if row.rowcount else "EXISTS"
        if op in ("take", "sweep"):
            rows = db.execute(
                "select job,attempt+1 from jobs where status='ready' and due<=? order by priority desc,due,job limit ?",
                (t, c.get("limit", 1)),
            ).fetchall()
            out = []
            for j, n in rows:
                token = f"{j}/{n}/{c['worker']}"
                until = t + c["ttl"]
                db.execute(
                    "update jobs set status='lease',attempt=?,token=?,until=? where job=?",
                    (n, token, until, j),
                )
                out.append([j, token, until])
            return out if op == "sweep" else (out or [None])[0]
        if op == "batch":
            db.execute("savepoint b")
            for idx, a in enumerate(c["items"]):
                code = apply_one(a)
                if code != "OK":
                    db.execute("rollback to b")
                    db.execute("release b")
                    return [idx, code]
            db.execute("release b")
            return "OK"
        row = db.execute(
            """update jobs set token=NULL,until=NULL,
          status=case when ?='done' then 'done' when attempt>=3 then 'dead' else 'ready' end,
          due=case when ?='done' then due else ?+(1<<attempt) end
          where status='lease' and job=? and token=?""",
            (op, op, t, c["job"], c["token"]),
        )
        return "OK" if row.rowcount else "STALE"

    if old:
        ans = json.loads(old[1]) if old[0] == payload else "CONFLICT"
    else:
        if cmd["v"] >= 2:
            db.execute(
                "update jobs set status=case when attempt>=3 then 'dead' else 'ready' end,token=NULL,until=NULL where status='lease' and until<=?",
                (t,),
            )
        ans = apply_one(cmd)
        db.execute("insert into log values(?,?,?)", (i, payload, json.dumps(ans)))
    hook("before")
    db.commit()
    hook("after")
    return ans
