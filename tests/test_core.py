# -*- coding: utf-8 -*-
"""Unit + integration tests for 书影 · 出版物情报站 (no external network)."""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.request
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "server"
if str(SERVER) not in sys.path:
    sys.path.insert(0, str(SERVER))

import classify  # noqa: E402
import cluster  # noqa: E402
import db  # noqa: E402
import ingest  # noqa: E402
from textutil import (  # noqa: E402
    article_id, canonical_url, clean_text, iso, jaccard, now_iso, now_utc, parse_datetime,
    strip_html, title_tokens,
)


def make_article(**kw):
    now = now_iso()
    base = {
        "id": article_id(kw.get("url", "https://example.com/a"), kw.get("title", "x"), "t"),
        "title": "Sample title", "summary": "", "url": "https://example.com/a",
        "canonical_url": "https://example.com/a", "image_url": "", "feed_id": "pw-recent",
        "feed_name": "Publishers Weekly", "publisher": "Publishers Weekly", "desk": "publishing",
        "topics": ["publishing"], "content_type": "news", "language": "en", "country": "US",
        "entities": [], "published_at": now, "fetched_at": now, "filtered": False,
    }
    base.update(kw)
    if "canonical_url" not in kw:
        base["canonical_url"] = base["url"]
    base.setdefault("id", article_id(base["canonical_url"], base["title"], base["feed_id"]))
    return base


class TextUtilTests(unittest.TestCase):
    def test_parse_datetime_formats(self):
        self.assertEqual(parse_datetime("Fri, 18 Dec 2026 00:00:00 -0500"), "2026-12-18T05:00:00Z")
        self.assertEqual(parse_datetime("2026-12-18T08:00:37Z"), "2026-12-18T08:00:37Z")
        self.assertEqual(parse_datetime("2026-12-18 09:20"), "2026-12-18T09:20:00Z")
        self.assertEqual(parse_datetime("2026年12月18日"), "2026-12-18T00:00:00Z")
        self.assertEqual(parse_datetime("2026/12/18 10:30:00"), "2026-12-18T10:30:00Z")

    def test_parse_datetime_rejects_bad_and_future(self):
        self.assertIsNone(parse_datetime(""))
        self.assertIsNone(parse_datetime("not a date"))
        self.assertIsNone(parse_datetime("1999-01-01"))
        future = now_utc() + timedelta(days=10)
        self.assertIsNone(parse_datetime(iso(future)))

    def test_strip_html_and_clean(self):
        raw = "<![CDATA[<p>Hello&nbsp;<b>world</b></p><script>x()</script>]]>"
        self.assertEqual(strip_html(raw), "Hello world")
        self.assertEqual(clean_text("  a<br>b  "), "a b")
        long = clean_text("x" * 30, limit=10)
        self.assertEqual(len(long), 10)
        self.assertTrue(long.endswith("…"))

    def test_canonical_url(self):
        u = canonical_url("HTTPS://Example.com:443/news/story/?utm_source=x&b=2&a=1#frag")
        self.assertEqual(u, "https://example.com/news/story?a=1&b=2")
        self.assertEqual(canonical_url("javascript:alert(1)"), "")
        self.assertEqual(canonical_url("https://example.com/"), "https://example.com/")

    def test_tokens_and_jaccard(self):
        sw = {"the", "of", "book", "review"}
        a = title_tokens("Review: The Fourth Wing adaptation is coming", sw)
        b = title_tokens("Fourth Wing adaptation gets a series order", sw)
        self.assertGreater(jaccard(a, b), 0.3)
        c = title_tokens("三体 电视剧 第三季 开机", sw)
        self.assertIn("三体", c)
        self.assertIn("电视", c)
        self.assertEqual(jaccard(a, set()), 0.0)


class ClassifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.clf = classify.get_classifier()

    def test_screen_adaptation(self):
        c = self.clf.classify("Netflix renews 'Fourth Wing' adaptation for season 2",
                              "The fantasy series based on Rebecca Yarros' novel returns.", {"desk": "screen"})
        self.assertEqual(c["desk"], "screen")
        self.assertIn("adaptation", c["topics"])
        self.assertIn("series", c["topics"])
        self.assertIn("Netflix", c["entities"])
        self.assertIn("Fourth Wing", c["entities"])
        self.assertFalse(c["filtered"])

    def test_publishing_rights_deal(self):
        c = self.clf.classify("Penguin Random House acquires rights to new novel in a major book deal",
                              "The publisher announced the deal at the Frankfurt Book Fair.", {"desk": "publishing"})
        self.assertEqual(c["desk"], "publishing")
        self.assertIn("rights", c["topics"])
        self.assertEqual(c["content_type"], "deal")
        self.assertIn("Penguin Random House", c["entities"])

    def test_books_review(self):
        c = self.clf.classify("Review: A stunning new fantasy novel about dragons",
                              "Our reviewer praises the book.", {"desk": "books"})
        self.assertEqual(c["desk"], "books")
        self.assertEqual(c["content_type"], "review")
        self.assertIn("review", c["topics"])

    def test_dtp_tools(self):
        c = self.clf.classify("How to set up master pages and paragraph styles in Adobe InDesign",
                              "A typesetting tutorial for book layout and print-ready PDFs.", {"desk": "dtp"})
        self.assertEqual(c["desk"], "dtp")
        self.assertIn("dtp", c["topics"])
        self.assertIn("InDesign", c["entities"])
        self.assertIn("Adobe", c["entities"])

    def test_chinese_entities_and_desk(self):
        c = self.clf.classify("剧集《庆余年》第三季开机，原班人马回归",
                              "该剧改编自猫腻同名小说，将在腾讯视频播出。", {"desk": "screen"})
        self.assertEqual(c["desk"], "screen")
        self.assertIn("庆余年", c["entities"])
        self.assertIn("猫腻", c["entities"])
        self.assertIn("腾讯视频", c["entities"])

    def test_gate_filters_offtopic(self):
        c = self.clf.classify("A gentle introduction to CSS grid layouts",
                              "Web layout tutorial without any publishing angle.", {"desk": "dtp", "gate": True})
        self.assertTrue(c["filtered"])
        c2 = self.clf.classify("New variable font released for editorial typography",
                               "The typeface supports OpenType features.", {"desk": "dtp", "gate": True})
        self.assertFalse(c2["filtered"])

    def test_default_topic_when_no_keywords(self):
        c = self.clf.classify("A quiet note from the editor", "", {"desk": "books"})
        self.assertEqual(c["desk"], "books")
        self.assertEqual(c["topics"], ["books"])
        self.assertEqual(c["content_type"], "news")


class FeedParsingTests(unittest.TestCase):
    def test_parse_rss(self):
        xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:media="http://search.yahoo.com/mrss/">
        <channel><title>T</title><item>
          <title><![CDATA[Big &amp; Bold Book News]]></title>
          <link>https://example.com/story?utm_source=rss</link>
          <description>&lt;p&gt;Summary &amp; more&lt;/p&gt;</description>
          <pubDate>Fri, 18 Dec 2026 00:00:00 -0500</pubDate>
          <media:content url="https://example.com/img.jpg" medium="image"/>
        </item><item><title>Second</title><link>https://example.com/2</link><description>Other &nbsp; text</description>
        </item></channel></rss>"""
        items = ingest.parse_feed_bytes(xml, "text/xml; charset=utf-8")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["title"], "Big &amp; Bold Book News")
        self.assertEqual(items[0]["url"], "https://example.com/story?utm_source=rss")
        self.assertIn("Summary", items[0]["summary"])
        self.assertEqual(items[0]["image_url"], "https://example.com/img.jpg")
        self.assertEqual(items[1]["title"], "Second")

    def test_parse_atom(self):
        xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Feed</title>
          <entry>
            <title>Atom Story</title>
            <link rel="alternate" href="https://example.org/atom-story"/>
            <published>2026-12-18T08:00:37Z</published>
            <summary>Atom summary</summary>
          </entry>
        </feed>"""
        items = ingest.parse_feed_bytes(xml, "application/atom+xml")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "Atom Story")
        self.assertEqual(items[0]["url"], "https://example.org/atom-story")
        self.assertEqual(items[0]["summary"], "Atom summary")

    def test_normalize_item(self):
        clf = classify.get_classifier()
        feed = {"id": "deadline-tv", "name": "Deadline · TV", "publisher": "Deadline", "desk": "screen",
                "language": "en", "country": "US", "exclude_title": "Open Discussion Thread"}
        raw = {"title": "Netflix renews hit fantasy series for season 3",
               "url": "https://deadline.com/2026/12/story/?utm_source=x",
               "summary": "<p>Based on the bestselling novel.</p>", "published_raw": "Sat, 19 Dec 2026 21:08:06 +0000"}
        a = ingest.normalize_item(raw, feed, clf, "2026-12-20T00:00:00Z")
        self.assertIsNotNone(a)
        self.assertEqual(a["url"], "https://deadline.com/2026/12/story")
        self.assertEqual(a["desk"], "screen")
        self.assertEqual(a["published_at"], "2026-12-19T21:08:06Z")
        self.assertIn("Netflix", a["entities"])
        self.assertEqual(a["region"], "north-america")
        self.assertEqual(len(a["id"]), 20)
        self.assertIsNone(ingest.normalize_item({"title": "Open Discussion Thread", "url": "https://x.com/a"}, feed, clf))
        self.assertIsNone(ingest.normalize_item({"title": "Bad url", "url": "javascript:1"}, feed, clf))
        raw_missing_date = dict(raw)
        raw_missing_date["published_raw"] = ""
        b = ingest.normalize_item(raw_missing_date, feed, clf, "2026-12-20T00:00:00Z")
        self.assertEqual(b["published_at"], "2026-12-20T00:00:00Z")


class ClusterTests(unittest.TestCase):
    def test_similar_titles_cluster(self):
        with tempfile.TemporaryDirectory() as td:
            conn = db.connect(Path(td) / "t.db")
            db.init_db(conn)
            now = now_iso()
            arts = [
                make_article(title="Netflix renews Fourth Wing for season 2", url="https://a.com/1"),
                make_article(title="Fourth Wing renewed for season 2 at Netflix", url="https://b.com/2"),
                make_article(title="Penguin Random House reports annual revenue growth", url="https://c.com/3"),
                make_article(title="LaTeX project publishes new release", url="https://d.com/4", desk="dtp", topics=["dtp"]),
            ]
            db.upsert_articles(conn, arts)
            stats = cluster.assign_clusters(conn, days=14, stopwords=classify.get_classifier().stopwords)
            rows = conn.execute("SELECT url, cluster_id FROM articles").fetchall()
            cmap = {r["url"]: r["cluster_id"] for r in rows}
            self.assertEqual(cmap["https://a.com/1"], cmap["https://b.com/2"])
            self.assertNotEqual(cmap["https://a.com/1"], cmap["https://c.com/3"])
            self.assertNotEqual(cmap["https://c.com/3"], cmap["https://d.com/4"])
            self.assertGreaterEqual(stats["multi_clusters"], 1)
            conn.close()


class SelectiveRefreshTests(unittest.TestCase):
    def test_direct_retry_only_on_transient_proxy_disconnect(self):
        from unittest import mock
        import ssl
        import urllib.error

        url = "https://example.org/feed"
        feed = {"kind": "rss", "url": url, "proxy": True}
        cfg = {"proxy": "http://127.0.0.1:7897"}
        broken, good = mock.MagicMock(), mock.MagicMock()
        def disconnect(request, **kwargs):
            request.set_proxy("proxy.invalid:8080", "http")
            request.add_unredirected_header("Proxy-Authorization", "test-only")
            raise urllib.error.URLError(ssl.SSLEOFError("EOF"))

        broken.open.side_effect = disconnect
        response = good.open.return_value.__enter__.return_value
        response.status, response.headers = 200, {}
        response.read.return_value = b"<rss/>"
        with mock.patch("urllib.request.build_opener", side_effect=[broken, good]) as build:
            self.assertEqual(ingest.fetch_url(feed, url, cfg, etag='"ok"')[2], b"<rss/>")
            self.assertEqual(build.call_count, 2)
            retry = good.open.call_args.args[0]
            self.assertIsNot(retry, broken.open.call_args.args[0])
            self.assertEqual(retry.host, "example.org")
            self.assertFalse(retry.has_header("Proxy-authorization"))
            self.assertEqual(good.open.call_args.args[0].get_header("If-none-match"), '"ok"')
        for error in [urllib.error.HTTPError(url, 403, "forbidden", {}, None),
                      urllib.error.HTTPError(url, 429, "rate limited", {}, None),
                      urllib.error.URLError(ssl.SSLCertVerificationError("bad cert"))]:
            broken.open.side_effect = error
            with mock.patch("urllib.request.build_opener", return_value=broken) as build:
                with self.assertRaises(ingest.FetchError):
                    ingest.fetch_url(feed, url, cfg)
                self.assertEqual(build.call_count, 1)

    def test_one_or_zero_does_not_disable_rest_of_catalog(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "selective.db"
            expected = {f["id"] for f in ingest.load_feeds() if f.get("enabled", True)}
            target = sorted(expected)[0]
            calls = []

            def fetch(f, cfg):
                calls.append(f["id"])
                return {"ok": True, "status": 200, "raw_items": []}

            for ids in ([target], [], ["unknown-id"]):
                ingest.run_cycle(db_path=path, force=True, only_feeds=ids, fetcher=fetch)
                conn = db.connect(path)
                try:
                    active = {r["id"] for r in conn.execute("SELECT id FROM feeds WHERE enabled=1")}
                    self.assertEqual(active, expected)
                finally:
                    conn.close()
            self.assertEqual(calls, [target])


class DbAndApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.db_path = Path(cls.tmp.name) / "test.db"
        cls.state = __import__("app").AppState(db_path=cls.db_path, no_fetch=True, start_scheduler=False)
        cls.server = __import__("app").create_server("127.0.0.1", 0, cls.state)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        cls.thread.start()
        now = now_utc()
        conn = db.connect(cls.db_path)
        arts = [
            make_article(title="Netflix renews Fourth Wing adaptation for season 2",
                         summary="Based on Rebecca Yarros novel. Streaming on Netflix.",
                         url="https://deadline.com/a1", feed_id="deadline-tv", feed_name="Deadline · TV",
                         desk="screen", topics=["series", "adaptation", "streaming"], content_type="deal",
                         entities=["Netflix", "Fourth Wing", "Rebecca Yarros"], language="en",
                         published_at=iso(now - timedelta(hours=2))),
            make_article(title="Fourth Wing renewed for season 2 at Netflix",
                         summary="The fantasy series will return.", url="https://variety.com/a2",
                         feed_id="variety-tv", feed_name="Variety · TV", desk="screen",
                         topics=["series", "streaming"], content_type="deal", entities=["Netflix", "Fourth Wing"],
                         published_at=iso(now - timedelta(hours=5))),
            make_article(title="Penguin Random House acquires rights to new novel",
                         summary="A major book deal announced at the Frankfurt Book Fair.",
                         url="https://pw.com/a3", desk="publishing", topics=["publishing", "rights", "fair"],
                         content_type="deal", entities=["Penguin Random House", "Frankfurt Book Fair"],
                         published_at=iso(now - timedelta(hours=10))),
            make_article(title="Review: a stunning new fantasy novel", summary="Our reviewer praises the book.",
                         url="https://lithub.com/a4", feed_id="lithub", feed_name="Literary Hub", desk="books",
                         topics=["books", "review"], content_type="review", published_at=iso(now - timedelta(hours=30))),
            make_article(title="InDesign master pages and paragraph styles tutorial",
                         summary="Typesetting and page layout for print-ready PDFs.", url="https://creativepro.com/a5",
                         feed_id="creativepro-podcast", feed_name="The CreativePro Podcast", desk="dtp",
                         topics=["dtp", "typography"], content_type="news", entities=["Adobe", "InDesign"],
                         published_at=iso(now - timedelta(hours=6))),
            make_article(title="三体 电视剧 第三季 开机", summary="改编自刘慈欣同名小说，腾讯视频出品。",
                         url="https://chinanews.com/a6", feed_id="chinanews-culture", feed_name="中国新闻网 · 文化",
                         desk="screen", language="zh", country="CN", topics=["series", "adaptation", "streaming"],
                         content_type="news", entities=["刘慈欣", "三体", "腾讯视频"],
                         published_at=iso(now - timedelta(hours=8))),
            make_article(title="Filtered out off-topic item", summary="CSS only.", url="https://x.com/a7",
                         feed_id="smashing", feed_name="Smashing Magazine", desk="dtp", topics=["dtp"],
                         filtered=True, published_at=iso(now - timedelta(hours=1))),
        ]
        db.upsert_articles(conn, arts)
        cluster.assign_clusters(conn, days=14, stopwords=classify.get_classifier().stopwords)
        conn.close()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.tmp.cleanup()

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            return r.status, r.headers, r.read()

    def get_json(self, path):
        st, _, body = self.get(path)
        return st, json.loads(body.decode("utf-8"))

    def post_json(self, path, payload, method="POST"):
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode("utf-8"))

    def test_health_and_meta(self):
        st, data = self.get_json("/api/health")
        self.assertEqual(st, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["articles"], 7)
        st, meta = self.get_json("/api/meta")
        self.assertEqual(len(meta["desks"]), 4)
        self.assertTrue(any(t["id"] == "adaptation" for t in meta["topics"]))
        self.assertTrue(any(l["id"] == "zh" for l in meta["languages"]))
        self.assertGreaterEqual(len(meta["regions"]), 9)
        self.assertIn("europe", [r["id"] for r in meta["regions"]])
        self.assertIn("southeast-asia", [r["id"] for r in meta["regions"]])

    def test_region_and_international_filters(self):
        st, data = self.get_json("/api/articles?hours=72&intl=1")
        self.assertEqual(st, 200)
        self.assertEqual(data["total"], 5)  # CN article a6 excluded
        self.assertTrue(all(it["country"] != "CN" for it in data["items"]))
        st, data = self.get_json("/api/articles?hours=72&region=east-asia")
        self.assertEqual(data["total"], 1)
        self.assertEqual(data["items"][0]["url"], "https://chinanews.com/a6")
        self.assertEqual(data["items"][0]["region"], "east-asia")
        st, data = self.get_json("/api/articles?hours=72&region=north-america")
        self.assertEqual(data["total"], 5)
        self.assertTrue(all(it["region_label"] == "北美" for it in data["items"]))
        st, data = self.get_json("/api/chains?hours=72&intl=1&region=north-america")
        self.assertEqual(data["total"], 4)  # two Netflix items collapse
        st, data = self.get_json("/api/chains?hours=72&intl=1&region=south-asia")
        self.assertEqual(data["total"], 0)
        st, f = self.get_json("/api/facets?hours=72&intl=1")
        self.assertEqual(f["total"], 5)
        region_map = {r["id"]: r["count"] for r in f["regions"]}
        self.assertEqual(region_map.get("north-america"), 5)
        self.assertNotIn("east-asia", region_map)
        st, t = self.get_json("/api/trends?hours=168&intl=1")
        self.assertIn("Netflix", [e["name"] for e in t["entities"]])
        # CSV export honours intl
        st, headers, body = self.get("/api/export.csv?hours=72&intl=1")
        text = body.decode("utf-8-sig")
        self.assertNotIn("chinanews.com/a6", text)
        self.assertIn("Netflix", text)

    def test_articles_filters_and_search(self):
        st, data = self.get_json("/api/articles?hours=24")
        self.assertEqual(st, 200)
        self.assertEqual(data["total"], 5)  # filtered item hidden, 24h excludes 30h-old review
        st, data = self.get_json("/api/articles?hours=24&include_filtered=1")
        self.assertEqual(data["total"], 6)
        st, data = self.get_json("/api/articles?hours=24&desk=books")
        self.assertEqual(data["total"], 0)
        st, data = self.get_json("/api/articles?hours=72&desk=books")
        self.assertEqual(data["total"], 1)
        st, data = self.get_json("/api/articles?hours=72&topic=adaptation")
        self.assertEqual({it["url"] for it in data["items"]}, {"https://deadline.com/a1", "https://chinanews.com/a6"})
        st, data = self.get_json("/api/articles?hours=72&lang=zh")
        self.assertEqual(data["total"], 1)
        st, data = self.get_json("/api/articles?hours=72&q=Netflix%20Fourth")
        self.assertEqual(data["total"], 2)
        self.assertTrue(all("Netflix" in it["entities"] for it in data["items"]))
        st, data = self.get_json("/api/articles?hours=72&q=%E4%B8%89%E4%BD%93")
        self.assertEqual(data["total"], 1)
        st, data = self.get_json("/api/articles?hours=72&q=%E4%B8%8D%E5%AD%98%E5%9C%A8%E7%9A%84%E8%AF%8D")
        self.assertEqual(data["total"], 0)

    def test_chains_and_summary(self):
        st, data = self.get_json("/api/chains?hours=24")
        self.assertEqual(st, 200)
        self.assertEqual(data["total"], 4)  # two Netflix items collapse into one chain
        self.assertEqual(data["items_total"], 5)
        top = [c for c in data["chains"] if c["size"] == 2]
        self.assertEqual(len(top), 1)
        self.assertEqual(len(top[0]["members"]), 2)
        self.assertGreaterEqual(top[0]["source_count"], 2)
        st, data = self.get_json("/api/chains?hours=24&q=Netflix")
        self.assertEqual(data["total"], 1)
        self.assertIn("summary", data)
        self.assertEqual(data["summary"]["total"], 2)
        self.assertEqual(data["summary"]["sources"], 2)
        self.assertIn("Fourth Wing", [e["name"] for e in data["summary"]["entities"]])

    def test_facets_trends_briefing_stats(self):
        st, f = self.get_json("/api/facets?hours=24")
        self.assertEqual(f["total"], 5)
        self.assertEqual({d["id"] for d in f["desks"]}, {"screen", "publishing", "dtp"})
        st, t = self.get_json("/api/trends?hours=168")
        names = [e["name"] for e in t["entities"]]
        self.assertIn("Netflix", names)
        self.assertIn("Fourth Wing", names)
        self.assertTrue(any(x["id"] == "series" for x in t["topics"]))
        st, b = self.get_json("/api/briefing?hours=24")
        self.assertEqual(b["total_articles"], 5)
        self.assertEqual(len(b["sections"]), 4)
        desk_counts = {s["desk"]: len(s["items"]) for s in b["sections"]}
        self.assertEqual(desk_counts["screen"], 2)  # Netfix chain + 三体
        self.assertEqual(desk_counts["publishing"], 1)
        self.assertEqual(desk_counts["dtp"], 1)
        st, s = self.get_json("/api/stats?hours=24")
        self.assertEqual(s["articles"], 5)
        self.assertEqual(s["chains"], 4)
        st, s_all = self.get_json("/api/stats?hours=0")
        self.assertEqual(s_all["articles"], 6)

    def test_watchlist_and_saved(self):
        st, res = self.post_json("/api/watchlist", {"term": "Fourth Wing"})
        self.assertIn("Fourth Wing", res["terms"])
        st, data = self.get_json("/api/articles?hours=72&watch=1")
        self.assertEqual(data["total"], 2)
        st, s = self.get_json("/api/stats?hours=72")
        self.assertEqual(s["watch_hits"], 2)
        aid = data["items"][0]["id"]
        st, res = self.post_json("/api/save", {"id": aid})
        self.assertIn(aid, res["saved"])
        st, data = self.get_json("/api/articles?hours=72&saved=1")
        self.assertEqual(data["total"], 1)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/save?id={aid}", method="DELETE")
        with urllib.request.urlopen(req, timeout=10) as r:
            self.assertEqual(r.status, 200)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/watchlist?term=Fourth%20Wing", method="DELETE")
        with urllib.request.urlopen(req, timeout=10) as r:
            body = json.loads(r.read().decode("utf-8"))
            self.assertEqual(body["terms"], [])

    def test_article_detail_export_sources_status(self):
        st, data = self.get_json("/api/articles?hours=72&q=Fourth")
        aid = data["items"][0]["id"]
        st, detail = self.get_json("/api/article?id=" + aid)
        self.assertEqual(detail["article"]["id"], aid)
        self.assertGreaterEqual(len(detail["article"]["chain"]), 2)
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get_json("/api/article?id=does-not-exist")
        self.assertEqual(ctx.exception.code, 404)
        st, headers, body = self.get("/api/export.csv?hours=72")
        self.assertEqual(st, 200)
        text = body.decode("utf-8-sig")
        self.assertIn("published_at,desk,content_type", text)
        self.assertIn("Fourth Wing", text)
        st, src = self.get_json("/api/sources")
        self.assertEqual(st, 200)
        self.assertGreater(src["total"], 50)
        self.assertEqual(src["failing"], 0)
        st, stt = self.get_json("/api/status")
        self.assertFalse(stt["status"]["running"])
        self.assertTrue(stt["status"]["no_fetch"])
        st, res = self.post_json("/api/refresh", {})
        self.assertFalse(res["started"])
        self.assertEqual(res["reason"], "fetch_disabled")

    def test_static_pages(self):
        for path, needle in [("/", "书影"), ("/world.html", "国际消息"), ("/briefing.html", "每日简报"),
                             ("/sources.html", "信源看板"), ("/app.js", "chainCardHTML"), ("/world.js", "GLOBAL EDITION"),
                             ("/styles.css", "--brass"), ("/favicon.svg", "<svg")]:
            st, headers, body = self.get(path)
            self.assertEqual(st, 200, path)
            self.assertIn(needle, body.decode("utf-8"), path)
            self.assertIn("default-src 'self'", headers.get("Content-Security-Policy", ""))
        st, headers, body = self.get("/common.js")
        self.assertIn("javascript", headers.get("Content-Type", ""))
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            self.get("/../server/app.py")
        self.assertIn(ctx.exception.code, (403, 404))


if __name__ == "__main__":
    unittest.main(verbosity=2)
