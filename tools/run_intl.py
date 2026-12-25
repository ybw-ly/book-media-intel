# -*- coding: utf-8 -*-
import json, sys, time
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db
from ingest import run_cycle, load_feeds

IDS = ["elpais-cultura", "abc-cultura", "eldiario-libros", "ansa-cultura", "repubblica-cultura", "lemonde-livres",
       "lefigaro-livres", "booklips", "kommersant-culture", "wipo-news", "cbc-books", "hani-culture", "soompi",
       "thehindu-books", "thehindu-ent", "ht-books", "arablit", "brittlepaper", "afrocritik", "letraslibres",
       "eltiempo-cultura"]
t0 = time.time()
s = run_cycle(force=True, only_feeds=IDS)
print(json.dumps({k: v for k, v in s.items() if k != "errors"}, ensure_ascii=False))
for e in s.get("errors", []):
    print("ERR", e)
conn = db.connect()
for r in conn.execute("SELECT f.id, f.name, f.desk, f.country, f.last_status, f.last_error, f.total_items, "
                      "(SELECT COUNT(*) FROM articles a WHERE a.feed_id=f.id AND a.filtered=0) AS visible "
                      "FROM feeds f WHERE f.id IN ({}) ORDER BY f.id".format(",".join("?" * len(IDS))), IDS):
    print(f"{r['id']:<20} {r['desk']:<10} {r['country']:<5} total={r['total_items']:<3} visible={r['visible']:<3} status={r['last_status']} {r['last_error'] or ''}")
conn.close()
print("wall", round(time.time() - t0, 1))
