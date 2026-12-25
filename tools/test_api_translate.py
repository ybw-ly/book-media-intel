# -*- coding: utf-8 -*-
import urllib.request, json, time
def tr(text, source=""):
    req = urllib.request.Request("http://127.0.0.1:8792/api/translate",
                                 data=json.dumps({"text": text, "source": source}).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=25) as r:
        d = json.loads(r.read().decode("utf-8")); d["sec"] = round(time.time() - t0, 2); return d
for t, s in [("「結界師」アニメの配信はどこで見れる？全52話を見放題で楽しめるサブスクを調査", "ja"),
             ("Buchmarkt und Verlag: neue Zahlen", "de"),
             ("Le marché du livre en France progresse", "fr")]:
    print(ascii(tr(t, s))[:300], flush=True)
