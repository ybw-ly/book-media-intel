# -*- coding: utf-8 -*-
"""Cleanup stored rows: apply feed exclude_title rules and drop garbled translation cache."""
import re, sys
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db
from ingest import load_feeds

conn = db.connect()
feeds = {f["id"]: f for f in load_feeds()}
removed_articles = 0
for fid, f in feeds.items():
    pat = f.get("exclude_title")
    if not pat:
        continue
    rx = re.compile(pat, re.I)
    rows = conn.execute("SELECT id, title FROM articles WHERE feed_id=?", (fid,)).fetchall()
    for r in rows:
        if rx.search(r["title"]):
            conn.execute("DELETE FROM articles WHERE id=?", (r["id"],))
            conn.execute("DELETE FROM saved_articles WHERE article_id=?", (r["id"],))
            removed_articles += 1
            print("removed article:", fid, "|", r["title"][:80])
bad_tr = conn.execute("SELECT COUNT(*) AS n FROM translations WHERE translated LIKE '%??%'").fetchone()["n"]
conn.execute("DELETE FROM translations WHERE translated LIKE '%??%'")
# remove articles from disabled feeds
disabled = [fid for fid, f in feeds.items() if not f.get("enabled", True)]
removed_disabled = 0
for fid in disabled:
    cur = conn.execute("DELETE FROM articles WHERE feed_id=?", (fid,))
    removed_disabled += cur.rowcount
conn.commit()
print("removed_articles", removed_articles, "removed_disabled_feed_articles", removed_disabled, "bad_translations", bad_tr)
print("total_articles", conn.execute("SELECT COUNT(*) FROM articles").fetchone()[0])
conn.close()
