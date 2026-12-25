# -*- coding: utf-8 -*-
"""Re-run deterministic classification over stored articles after lexicon/feed edits."""
import json, sys, time
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db
from classify import get_classifier
from cluster import assign_clusters
from ingest import load_feeds
from regions import resolve_region

conn = db.connect()
clf = get_classifier()
feeds = {f["id"]: f for f in load_feeds()}
rows = conn.execute("SELECT id, title, summary, feed_id, desk, topics, content_type, entities, filtered, country, region FROM articles").fetchall()
changed = 0
t0 = time.time()
for r in rows:
    f = feeds.get(r["feed_id"]) or {"id": r["feed_id"], "desk": r["desk"], "language": "en"}
    c = clf.classify(r["title"], r["summary"], f)
    region = f.get("region") or resolve_region(r["country"] or f.get("country"), None)
    new_vals = (c["desk"], json.dumps(c["topics"], ensure_ascii=False), c["content_type"],
                json.dumps(c["entities"], ensure_ascii=False), 1 if c["filtered"] else 0, region)
    old_vals = (r["desk"], r["topics"], r["content_type"], r["entities"], r["filtered"], r["region"])
    if new_vals != old_vals:
        changed += 1
        conn.execute("UPDATE articles SET desk=?, topics=?, content_type=?, entities=?, filtered=?, region=? WHERE id=?", new_vals + (r["id"],))
conn.commit()
cs = assign_clusters(conn, stopwords=clf.stopwords)
conn.commit()
print("reclassified", len(rows), "changed", changed, "sec", round(time.time() - t0, 2), "clusters", cs)
print("desk counts:", dict(conn.execute("SELECT desk, COUNT(*) FROM articles WHERE filtered=0 GROUP BY desk").fetchall()))
print("filtered:", conn.execute("SELECT COUNT(*) FROM articles WHERE filtered=1").fetchone()[0])
conn.close()
