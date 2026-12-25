# -*- coding: utf-8 -*-
import sys, sqlite3, json
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db
from datetime import timedelta
from textutil import now_utc, iso

conn = db.connect()
print("total articles:", conn.execute("select count(*) from articles").fetchone()[0])
print("filtered:", conn.execute("select count(*) from articles where filtered=1").fetchone()[0])
now = now_utc()
for h in (24, 72, 168, 720):
    cut = iso(now - timedelta(hours=h))
    r = conn.execute("select count(*) n, count(distinct feed_id) src from articles where filtered=0 and published_at>=?", (cut,)).fetchone()
    print(f"window {h}h: {r['n']} articles, {r['src']} sources")
print("\nby desk (all):")
for r in conn.execute("select desk, count(*) n from articles group by desk order by n desc"):
    print("  ", r["desk"], r["n"])
print("\nby desk (72h):")
cut = iso(now - timedelta(hours=72))
for r in conn.execute("select desk, count(*) n from articles where filtered=0 and published_at>=? group by desk order by n desc", (cut,)):
    print("  ", r["desk"], r["n"])
print("\nby source (top 25):")
for r in conn.execute("select feed_id, feed_name, desk, count(*) n, max(published_at) latest from articles where filtered=0 group by feed_id order by n desc limit 25"):
    print(f"  {r['feed_id']:<22} {r['desk']:<10} {r['n']:>4}  latest={r['latest']}  {r['feed_name']}")
print("\nsources with 0 articles:")
for r in conn.execute("select id, name, kind, last_status, last_error, last_success_at from feeds where total_items=0 order by id"):
    print("  ", dict(r))
print("\nwindow 72h articles per desk samples:")
for desk in ("publishing", "books", "screen", "dtp"):
    print("====", desk)
    for r in conn.execute("select title, feed_name, published_at, content_type, topics, entities from articles where filtered=0 and desk=? and published_at>=? order by published_at desc limit 6", (desk, cut)):
        print(f"  [{r['published_at']}] {r['feed_name']} | {r['title'][:78]} | {r['content_type']} | {r['topics']} | {r['entities']}")
print("\nclusters multi (top 10):")
for r in conn.execute("select cluster_id, count(*) n, group_concat(distinct feed_name) srcs, max(published_at) latest from articles where filtered=0 and cluster_id is not null group by cluster_id having n>1 order by n desc, latest desc limit 10"):
    print(f"  {r['n']}x [{r['latest']}] {r['srcs'][:70]}")
    for a in conn.execute("select title, feed_name from articles where cluster_id=? limit 4", (r["cluster_id"],)):
        print("       -", a["feed_name"], "|", a["title"][:80])
