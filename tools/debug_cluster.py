# -*- coding: utf-8 -*-
import sys, tempfile
from pathlib import Path
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db, cluster, classify
from textutil import now_iso, title_tokens, article_id
clf = classify.get_classifier()
a = "Netflix renews Fourth Wing adaptation for season 2"
b = "Fourth Wing renewed for season 2 at Netflix"
ta = title_tokens(a, clf.stopwords); tb = title_tokens(b, clf.stopwords)
print("tokens a", sorted(ta)); print("tokens b", sorted(tb)); print("shared", sorted(ta & tb))
print("new words present?", "renew" in clf.stopwords, "renews" in clf.stopwords, "netflix" in clf.stopwords)
with tempfile.TemporaryDirectory() as td:
    conn = db.connect(Path(td) / "t.db"); db.init_db(conn)
    now = now_iso()
    for i, (t, u, h) in enumerate([(a, "https://a.com/1", 2), (b, "https://b.com/2", 5)]):
        db.upsert_articles(conn, [{"id": article_id(u, t, "x"), "title": t, "summary": "", "url": u, "canonical_url": u,
            "feed_id": "x", "feed_name": "x", "publisher": "x", "desk": "screen", "topics": ["series"], "content_type": "news",
            "language": "en", "country": "US", "entities": [], "published_at": now, "fetched_at": now, "filtered": False}])
    print("before", conn.execute("select id,title,filtered,published_at from articles").fetchall())
    print(cluster.assign_clusters(conn, stopwords=clf.stopwords))
    print("after", [(r["title"], r["cluster_id"]) for r in conn.execute("select title,cluster_id from articles").fetchall()])
