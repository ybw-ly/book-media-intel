# -*- coding: utf-8 -*-
import urllib.request, urllib.parse, json
P = "http://127.0.0.1:7897"
op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": P, "https": P}))


def mm(pair, q):
    url = "https://api.mymemory.translated.net/get?langpair=" + urllib.parse.quote(pair) + "&q=" + urllib.parse.quote(q)
    try:
        with op.open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
            d = json.loads(r.read().decode("utf-8", "replace"))
            return d.get("responseStatus"), (d.get("responseData") or {}).get("translatedText")
    except Exception as e:
        return "ERR", str(e)[:100]


s = "「チェンソーマン 刺客篇」TVアニメとして27年夏放送！新キャストに内田雄馬ら"
for pair in ["ja|zh", "ja|zh-CN", "ja|en", "ja|zh-TW"]:
    st, out = mm(pair, s)
    print(pair, st, ascii(out)[:200])
en = mm("ja|en", s)[1]
if en:
    st, zh = mm("en|zh-CN", en)
    print("en->zh", st, ascii(zh)[:200])
