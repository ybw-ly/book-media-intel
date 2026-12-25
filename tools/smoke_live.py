# -*- coding: utf-8 -*-
import sys, time
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
from classify import get_classifier
from ingest import load_feeds, load_settings, fetch_one, normalize_item

clf = get_classifier()
tests = [
    ("Netflix renews 'Fourth Wing' adaptation for season 2", "The fantasy series based on Rebecca Yarros' novel returns.", "screen"),
    ("Penguin Random House acquires rights to new novel in a major book deal", "The publisher announced the deal at the Frankfurt Book Fair.", "publishing"),
    ("Review: A stunning new fantasy novel about dragons", "Our reviewer praises the book.", "books"),
    ("How to set up master pages and paragraph styles in Adobe InDesign", "A typesetting tutorial for book layout and print-ready PDFs.", "dtp"),
    ("2026年11月“中国好书”推荐书目发布", "国家新闻出版署发布推荐书目。", "publishing"),
    ("剧集《庆余年》第三季开机，原班人马回归", "该剧改编自猫腻同名小说。", "screen"),
]
for t, s, d in tests:
    c = clf.classify(t, s, {"desk": d})
    print(d, "=>", c["desk"], "| topics:", c["topics"], "| type:", c["content_type"], "| ents:", c["entities"], "| filtered:", c["filtered"])

feeds = {f["id"]: f for f in load_feeds()}
settings = load_settings()
for fid in ["pw-recent", "pubpersp", "cbbr", "chinaxwcb", "nppa-news", "lithub", "deadline-tv", "latex-news"]:
    f = feeds[fid]
    t0 = time.time()
    res = fetch_one(f, settings)
    print("FETCH", fid, "ok=", res["ok"], "status=", res["status"], "n=", len(res.get("raw_items", [])), "err=", res.get("error", ""), "sec=%.1f" % (time.time() - t0))
    if res["ok"] and res.get("raw_items"):
        norm = [normalize_item(r, f, clf) for r in res["raw_items"][:3]]
        for a in norm:
            if a:
                print("   ", a["published_at"], "|", a["title"][:70], "| desk:", a["desk"], "| filtered:", a["filtered"], "| ents:", a["entities"][:3])
