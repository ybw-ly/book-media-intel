# -*- coding: utf-8 -*-
import sys, re, concurrent.futures as cf
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
from ingest import load_feeds, load_settings, fetch_url, _decode_bytes, FetchError

feeds = {f["id"]: f for f in load_feeds()}
feed = feeds["cbbr"]
settings = load_settings()
_, headers, raw = fetch_url(feed, feed["url"], settings, accept="text/html,*/*")
text = _decode_bytes(raw, "utf-8")
pat = re.compile(feed["item_regex"], re.S | re.I)
entries = []
seen = set()
for m in pat.finditer(text):
    url = m.group(1)
    if url in seen: continue
    seen.add(url)
    title = re.sub(r"<[^>]+>", "", m.group(2)).strip()
    entries.append((url, title))
print("total links", len(entries))
date_re = re.compile(feed["detail_date_regex"], re.S | re.I)
def get(e):
    url, title = e
    try:
        _, h, r = fetch_url(feed, url, settings, accept="text/html,*/*")
        t = _decode_bytes(r, "utf-8")
        m = date_re.search(t)
        d = ""
        if m:
            d3 = re.search(r"(20\d\d)-(\d\d)-(\d\d)", m.group(1))
            d = d3.group(0) if d3 else ""
        return (d, title[:40], url)
    except Exception as ex:
        return ("ERR:" + str(ex)[:30], title[:40], url)
with cf.ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(get, entries[:80]))
for d, t, u in sorted(res, reverse=True)[:30]:
    print(d, "|", t, "|", u)
print("within60:", sum(1 for d,_,_ in res if d >= "2026-10-21"))
