# -*- coding: utf-8 -*-
import urllib.request, gzip, re, xml.etree.ElementTree as ET
P = "http://127.0.0.1:7897"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def get(url, proxy=True):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": P, "https": P} if proxy else {}))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/xml, text/xml, */*", "Accept-Encoding": "gzip, deflate"})
    try:
        with op.open(req, timeout=15) as r:
            raw = r.read(2_000_000)
            if raw[:2] == b"\x1f\x8b" or "gzip" in (r.headers.get("Content-Encoding") or "").lower():
                raw = gzip.decompress(raw)
            return r.status, r.headers.get("Content-Type", ""), raw
    except Exception as e:
        return 0, str(e)[:80], b""


def test(fid, url, proxy=True):
    st, ct, raw = get(url, proxy)
    if st != 200 or not raw:
        print("FAIL", fid, st, str(ct)[:70]); return
    text = None
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        text = raw.decode("utf-16", "replace")
    elif raw.count(b"\x00") > len(raw) * 0.2:
        text = raw.decode("utf-16-le" if raw[1:2] == b"\x00" else "utf-16-be", "replace")
    if text is None:
        for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
            try: text = raw.decode(enc); break
            except Exception: pass
    text = text.lstrip("\ufeff \t\r\n")
    m = re.search(r"<(rss|feed|rdf:RDF)\b", text[:3000], re.I)
    if not m:
        print("HTML", fid, "head=", ascii(text[:120])); return
    text = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)[A-Za-z][A-Za-z0-9]+;", "&amp;", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    try: root = ET.fromstring(text)
    except Exception as e:
        print("XMLFAIL", fid, str(e)[:70]); return
    nodes = [el for el in root.iter() if el.tag.rsplit("}", 1)[-1].lower() in ("item", "entry")]
    first = ""; date = ""
    for el in nodes[:1]:
        for ch in el:
            ln = ch.tag.rsplit("}", 1)[-1].lower()
            if ln == "title": first = "".join(ch.itertext()).strip()[:60]
            if ln in ("pubdate", "published", "updated", "date"): date = "".join(ch.itertext()).strip()[:26]
    print("OK  ", fid, "n=", len(nodes), "date=", date, "first=", ascii(first)[:100], "ct=", ct[:30])


for fid, url, px in [
    ("vietnamnews-culture", "https://vietnamnews.vn/rss/culture.rss", True),
    ("vietnamnews-books", "https://vietnamnews.vn/rss/books.rss", True),
    ("vnexpress-intl-life", "https://e.vnexpress.net/rss/life.rss", True),
    ("bangkokpost-arts", "https://www.bangkokpost.com/rss/data/arts.xml", True),
    ("bangkokpost-ent", "https://www.bangkokpost.com/rss/data/entertainment.xml", True),
    ("malaymail", "https://www.malaymail.com/feed", True),
    ("jakartapost-rss", "https://www.thejakartapost.com/rss", True),
    ("jakartapost-culture2", "https://www.thejakartapost.com/rss/culture.xml", True),
    ("cna-culture2", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=10416", True),
    ("cna-ent", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=8395986", True),
    ("scmp-culture", "https://www.scmp.com/rss/322290/feed", True),
    ("scmp-books", "https://www.scmp.com/rss/322292/feed", True),
    ("tatler-asia", "https://www.tatlerasia.com/feed", True),
]:
    test(fid, url, px)
