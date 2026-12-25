# -*- coding: utf-8 -*-
"""Second international probe: targeted Middle East / SEA / Korea / India / Japan / Europe feeds."""
import concurrent.futures as cf, gzip, json, re, urllib.request, urllib.error, zlib, xml.etree.ElementTree as ET
from pathlib import Path
PROXY = "http://127.0.0.1:7897"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CAND = [
    # Middle East / North Africa (literature / culture)
    ("mea", "arablit", "https://arablit.org/feed/", True),
    ("mea", "markaz", "https://themarkaz.org/feed/", True),
    ("mea", "timesofisrael-culture", "https://www.timesofisrael.com/culture/feed/", True),
    ("mea", "gulfnews-culture", "https://gulfnews.com/culture/rss", True),
    ("mea", "gulfnews-rss", "https://gulfnews.com/rss", True),
    ("mea", "khaleejtimes-rss", "https://www.khaleejtimes.com/rss", True),
    ("mea", "newarab-culture", "https://www.newarab.com/rss/culture", True),
    ("mea", "aawsat-feed", "https://english.aawsat.com/feed", True),
    ("mea", "ahram-culture", "https://english.ahram.org.eg/Rss.aspx", True),
    ("mea", "dailysabah-culture", "https://www.dailysabah.com/rss/culture", True),
    ("mea", "duvar-culture", "https://www.duvarenglish.com/culture/feed/", True),
    ("mea", "hurriyet-feed", "https://www.hurriyetdailynews.com/rss", True),
    ("mea", "jadaliyya", "https://www.jadaliyya.com/rss", True),
    ("mea", "thenational-arts", "https://www.thenationalnews.com/arts-culture/arc/outboundfeeds/rss/", True),
    # Southeast Asia
    ("sea", "cna-lifestyle", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=8395986", True),
    ("sea", "cna-culture", "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml&category=10416", True),
    ("sea", "coconuts", "https://coconuts.co/feed", True),
    ("sea", "thestar-lifestyle", "https://www.thestar.com.my/rss/lifestyle", True),
    ("sea", "nst-life", "https://www.nst.com.my/feed", True),
    ("sea", "nationthailand", "https://www.nationthailand.com/rss", True),
    ("sea", "inquirer-lifestyle", "https://lifestyle.inquirer.net/feed/", True),
    ("sea", "vietnamnews-culture", "https://vietnamnews.vn/rss/culture.rss", True),
    ("sea", "jakartapost-feed2", "https://www.thejakartapost.com/feed/", True),
    ("sea", "jakartaglobe", "https://jakartaglobe.id/feed", True),
    ("sea", "vovworld-culture", "https://vovworld.vn/en-US/rss/culture.rss", True),
    # Korea / Japan
    ("korea", "koreatimes-rss", "https://www.koreatimes.co.kr/www/rss/rss.xml", True),
    ("korea", "koreatimes-culture2", "https://www.koreatimes.co.kr/www/rss/culture.xml", True),
    ("korea", "joongang-rss", "https://koreajoongangdaily.joins.com/rss", True),
    ("korea", "joongang-culture2", "https://koreajoongangdaily.joins.com/rss/culture.xml", True),
    ("korea", "hani-culture", "https://english.hani.co.kr/rss/culture", True),
    ("korea", "hani-ent", "https://english.hani.co.kr/rss/entertainment", True),
    ("korea", "soompi", "https://www.soompi.com/feed", True),
    ("japan", "animehack", "https://anime.eiga.com/news/feed/", True),
    ("japan", "animageplus", "https://animageplus.jp/feed", True),
    ("japan", "bookwatch", "https://www.bookwatch.jp/feed", True),
    ("japan", "hon-hikidashi", "https://hon-hikidashi.jp/feed/", True),
    ("japan", "bunkanews-rdf", "https://www.bunkanews.jp/rss/news.rdf", True),
    ("japan", "bunkanews-http", "http://www.bunkanews.jp/feed/", True),
    # India
    ("india", "thewire-books", "https://thewire.in/books/feed", True),
    ("india", "thewire-rss", "https://thewire.in/rss", True),
    ("india", "scroll-feeds-culture", "https://scroll.in/feeds/culture/", True),
    ("india", "mint-lounge", "https://www.livemint.com/rss/lounge", True),
    ("india", "mint-leisure", "https://www.livemint.com/rss/leisure", True),
    ("india", "thehindu-books2", "https://www.thehindu.com/books/?service=rss", True),
    ("india", "thehindu-ent2", "https://www.thehindu.com/entertainment/?service=rss", True),
    ("india", "cinemaexpress", "https://www.cinemaexpress.com/rss", True),
    ("india", "ottplay", "https://www.ottplay.com/rss", True),
    ("india", "deccanherald-books", "https://www.deccanherald.com/feed", True),
    ("india", "thefederal-culture", "https://thefederal.com/category/culture/feed/", True),
    # Europe / other
    ("europe", "elpais-babelia2", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/cultura/portada", True),
    ("europe", "lavanguardia-cultura2", "https://www.lavanguardia.com/rss/cultura.xml", True),
    ("europe", "eldiario-libros", "https://www.eldiario.es/rss/cultura/libros/", True),
    ("europe", "ansa-libri", "https://www.ansa.it/sito/notizie/cultura/libri/libri_rss.xml", True),
    ("europe", "lemonde-books", "https://www.lemonde.fr/livres/rss_full.xml", True),
    ("europe", "thebookseller-rss", "https://www.thebookseller.com/rss/news", True),
    ("europe", "publishersweekly-uk", "https://www.publishersweekly.com/pw/feeds/section/industry-news/index.xml", True),
    ("europe", "broadbandtvnews", "https://www.broadbandtvnews.com/feed/", True),
    ("europe", "c21", "https://www.c21media.net/feed/", True),
    ("europe", "televisual", "https://www.televisual.com/feed/", True),
    ("europe", "cineuropa2", "https://cineuropa.org/en/rss/", True),
    ("europe", "screen-daily", "https://www.screendaily.com/rss/", True),
    ("europe", "festival-cannes", "https://www.festival-cannes.com/en/feed/", True),
    ("europe", "berlinale-news", "https://www.berlinale.de/en/news/rss.xml", True),
]


def fetch(url):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*", "Accept-Encoding": "gzip, deflate"})
    try:
        with op.open(req, timeout=16) as r:
            raw = r.read(3_000_000); enc = (r.headers.get("Content-Encoding") or "").lower()
            if raw[:2] == b"\x1f\x8b" or "gzip" in enc: raw = gzip.decompress(raw)
            elif "deflate" in enc:
                try: raw = zlib.decompress(raw)
                except Exception: raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            return r.status, r.headers.get("Content-Type", ""), raw
    except urllib.error.HTTPError as e:
        return e.code, "", b""
    except Exception as e:
        return 0, str(e)[:90].encode("utf-8", "replace"), b""


def decode(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    if raw[:4] == b"<\x00?\x00x\x00m\x00":
        return raw.decode("utf-16-le", "replace")
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try: return raw.decode(enc)
        except Exception: pass
    return raw.decode("utf-8", "replace")


def inspect(item):
    region, fid, url, proxy = item
    st, ct, raw = fetch(url)
    if st != 200 or not raw:
        return (fid, region, "FAIL", st, 0, "", ct[:40] if isinstance(ct, str) else "")
    text = decode(raw)
    if not re.search(r"<(rss|feed|rdf:RDF)\b", text[:4000], re.I):
        title = re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)
        return (fid, region, "HTML", st, 0, (title.group(1).strip()[:45] if title else text[:50].replace("\n", " ")), "")
    text = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)[A-Za-z][A-Za-z0-9]+;", "&amp;", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text).lstrip("\ufeff \t\r\n")
    try: root = ET.fromstring(text)
    except Exception as e: return (fid, region, "XMLFAIL", st, 0, str(e)[:55], "")
    nodes = [el for el in root.iter() if el.tag.rsplit("}", 1)[-1].lower() in ("item", "entry")]
    first = ""; date = ""
    for el in nodes[:1]:
        for ch in el:
            ln = ch.tag.rsplit("}", 1)[-1].lower()
            if ln == "title": first = "".join(ch.itertext()).strip()[:55]
            if ln in ("pubdate", "published", "updated", "date"): date = "".join(ch.itertext()).strip()[:24]
    return (fid, region, "OK", st, len(nodes), first, date)


def main():
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(inspect, CAND))
    for r in results:
        if r[2] == "OK":
            print(f"OK   {r[1]:<7} {r[0]:<24} n={r[4]:<4} {str(r[6])[:24]:<24} | {r[5]}")
    print("---- FAIL/NON-FEED ----")
    for r in results:
        if r[2] != "OK":
            print(f"{r[2]:<7} {r[1]:<7} {r[0]:<24} {str(r[3])[:12]:<12} {str(r[5])[:60]}")
    print("OK=%d/%d" % (sum(1 for r in results if r[2] == "OK"), len(results)))
    (Path(__file__).resolve().parent / "probe_intl2_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
