WITH RECURSIVE
alive AS (
 SELECT *,row_number() over(partition by q,key_id order by recorded desc,pk desc) rn
 FROM probes JOIN grants ON recorded<=known
),
edges AS (
 SELECT 0 kind,* FROM members UNION ALL SELECT 1,* FROM parents
),
ranked AS (
 SELECT *,row_number() over(partition by q,kind,key_id order by recorded desc,pk desc) rn
 FROM probes JOIN edges ON recorded<=known
),
live AS (SELECT * FROM ranked WHERE rn=1 AND erased=0 AND valid>=lo AND valid<hi),
paths(q,kind,x,d,p,k) AS (
 SELECT q,0,user,0,cast(user as text),printf('/%03d/',user) FROM probes
 UNION ALL SELECT q,1,asset,0,cast(asset as text),printf('/%03d/',asset) FROM probes
 UNION ALL SELECT p.q,p.kind,e.dst,d+1,p||'/'||e.dst,k||printf('%03d/',e.dst)
 FROM paths p JOIN live e ON p.q=e.q AND p.kind=e.kind AND p.x=e.src
 WHERE instr(k,printf('/%03d/',e.dst))=0
),
best AS (SELECT *,row_number() over(partition by q,kind,x order by d,k) seq FROM paths),
possible AS (
 SELECT g.q,g.allow,g.key_id,g.priority,u.d ud,o.d od,u.p up,o.p op
 FROM alive g JOIN best u ON u.q=g.q AND u.kind=0 AND u.x=g.principal AND u.seq=1
 JOIN best o ON o.q=g.q AND o.kind=1 AND o.x=g.object AND o.seq=1
 WHERE g.rn=1 AND g.erased=0 AND valid>=lo AND valid<hi
),
results AS (
 SELECT *,row_number() over(partition by q order by priority desc,ud+od,od,allow,key_id) pos,
 count(*) over(partition by q) total FROM possible
)
SELECT p.q,coalesce(r.allow,0),r.key_id,r.ud,r.od,coalesce(r.total,0),r.up,r.op,
 (SELECT b.key_id FROM results b WHERE b.q=p.q AND b.allow!=r.allow ORDER BY b.pos LIMIT 1)
FROM probes p LEFT JOIN results r ON r.q=p.q AND r.pos=1 ORDER BY p.q
