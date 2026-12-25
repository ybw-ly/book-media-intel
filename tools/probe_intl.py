# -*- coding: utf-8 -*-
"""Probe international candidate feeds (gzip aware)."""
import concurrent.futures as cf
import gzip, json, re, time, urllib.request, urllib.error, zlib
import xml.etree.ElementTree as ET

PROXY = "http://127.0.0.1:7897"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
CAND = [
    # Europe - Spain / Italy / France / Germany / NL / Nordics / Poland / Russia
    ("europe", "elpais-cultura", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/cultura/portada", True),
    ("europe", "elpais-babelia", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/cultura/babelia/portada", True),
    ("europe", "lavanguardia-cultura", "https://www.lavanguardia.com/rss/cultura.xml", True),
    ("europe", "abc-cultura", "https://www.abc.es/rss/feeds/abc_Cultura.xml", True),
    ("europe", "elmundo-cultura", "https://www.elmundo.es/rss/feeds/cultura.xml", True),
    ("europe", "eldiario-cultura", "https://www.eldiario.es/rss/cultura/", True),
    ("europe", "ansa-cultura", "https://www.ansa.it/sito/notizie/cultura/cultura_rss.xml", True),
    ("europe", "ansa-cultura2", "https://www.ansa.it/sito/notizie/cultura_rss.xml", True),
    ("europe", "repubblica-libri", "https://www.repubblica.it/rss/libri/rss2.0.xml", True),
    ("europe", "repubblica-cultura", "https://www.repubblica.it/rss/cultura/rss2.0.xml", True),
    ("europe", "corriere-cultura", "https://xml2.corriereobjects.it/rss/cultura.xml", True),
    ("europe", "lemonde-livres", "https://www.lemonde.fr/livres/rss_full.xml", True),
    ("europe", "lemonde-culture", "https://www.lemonde.fr/culture/rss_full.xml", True),
    ("europe", "lefigaro-livres", "https://www.lefigaro.fr/rss/figaro_livres.xml", True),
    ("europe", "lefigaro-culture", "https://www.lefigaro.fr/rss/figaro_culture.xml", True),
    ("europe", "telerama-livres", "https://www.telerama.fr/rss/livres.xml", True),
    ("europe", "nrc-boeken", "https://www.nrc.nl/rss/boeken", True),
    ("europe", "boekblad", "https://www.boekblad.nl/rss", True),
    ("europe", "standaard-boeken", "https://www.standaard.be/rss/boeken.xml", True),
    ("europe", "svb", "https://www.svb.se/feed", True),
    ("europe", "svd-kultur", "https://www.svd.se/feed/articles.kultur.xml", True),
    ("europe", "dn-kultur", "https://www.dn.se/arkiv/kultur/rss", True),
    ("europe", "nrk-kultur", "https://www.nrk.no/kultur/rss", True),
    ("europe", "aftenposten-kultur", "https://www.aftenposten.no/rss/kultur", True),
    ("europe", "politiken-boger", "https://politiken.dk/rss/boger", True),
    ("europe", "wyborcza-kultura", "https://wyborcza.pl/rss/wyborcza_kultura.xml", True),
    ("europe", "booklips", "https://booklips.pl/feed/", True),
    ("europe", "kommersant-culture", "https://www.kommersant.ru/RSS/section-culture.xml", True),
    ("europe", "moscowtimes-arts", "https://www.themoscowtimes.com/rss/arts", True),
    ("europe", "kyivindependent-culture", "https://kyivindependent.com/culture/rss/", True),
    ("europe", "thestage", "https://www.thestage.co.uk/rss", True),
    ("europe", "broadcastnow", "https://www.broadcastnow.co.uk/rss", True),
    ("europe", "screendaily", "https://www.screendaily.com/rss", True),
    ("europe", "cineuropa", "https://cineuropa.org/en/rss/", True),
    ("europe", "filmneweurope", "https://www.filmneweurope.com/feed", True),
    ("europe", "euronews-culture", "https://www.euronews.com/rss?level=theme&name=culture", True),
    ("europe", "dw-culture", "https://rss.dw.com/rdf/rss-en-cul", True),
    # Asia
    ("asia", "koreaherald-culture", "https://www.koreaherald.com/rss/020200000000.xml", True),
    ("asia", "koreaherald-arts", "https://www.koreaherald.com/rss/020100000000.xml", True),
    ("asia", "joongang-culture", "https://koreajoongangdaily.joins.com/rss/culture", True),
    ("asia", "yna-culture", "https://en.yna.co.kr/RSS/culture.xml", True),
    ("asia", "koreatimes-culture", "https://www.koreatimes.co.kr/www/rss/culture.xml", True),
    ("asia", "soompi", "https://www.soompi.com/feed", True),
    ("asia", "bunkanews", "https://www.bunkanews.jp/feed/", True),
    ("asia", "hon-hikidashi", "https://hon-hikidashi.jp/feed/", True),
    ("asia", "shuppannews", "https://www.shuppannews.co.jp/feed/", True),
    ("asia", "eiga-rss", "https://eiga.com/rss/news/", True),
    ("asia", "cinematoday", "https://www.cinematoday.jp/rss/news.xml", True),
    ("asia", "natalie-comic", "https://natalie.mu/comic/feed/news", True),
    ("asia", "natalie-eiga", "https://natalie.mu/eiga/feed/news", True),
    ("asia", "animatetimes", "https://www.animatetimes.com/rss/news.xml", True),
    ("asia", "mantan", "https://mantan-web.jp/rss/index.rdf", True),
    ("asia", "realsound-movie", "https://realsound.jp/feed", True),
    ("asia", "thehindu-books", "https://www.thehindu.com/books/feed/", True),
    ("asia", "thehindu-ent", "https://www.thehindu.com/entertainment/feed/", True),
    ("asia", "indianexpress-ent", "https://indianexpress.com/section/entertainment/feed/", True),
    ("asia", "scroll-culture", "https://scroll.in/culture/feed", True),
    ("asia", "scroll-main", "https://scroll.in/feed", True),
    ("asia", "filmcompanion", "https://www.filmcompanion.in/rss", True),
    ("asia", "ht-books", "https://www.hindustantimes.com/feeds/rss/books/rssfeed.xml", True),
    ("asia", "ht-ent", "https://www.hindustantimes.com/feeds/rss/entertainment/rssfeed.xml", True),
    ("asia", "livemint-books", "https://www.livemint.com/rss/books", True),
    ("asia", "frontline-books", "https://frontline.thehindu.com/books/feed/", True),
    ("asia", "jakartapost-culture", "https://www.thejakartapost.com/rss/culture", True),
    ("asia", "jakartapost-feed", "https://www.thejakartapost.com/feed", True),
    ("asia", "straitstimes-books", "https://www.straitstimes.com/news/life/books/rss.xml", True),
    ("asia", "straitstimes-life", "https://www.straitstimes.com/news/life/rss.xml", True),
    ("asia", "vnexpress-giaitri", "https://vnexpress.net/rss/giai-tri.rss", True),
    ("asia", "vnexpress-vanhoa", "https://vnexpress.net/rss/van-hoa.rss", True),
    ("asia", "rappler-books", "https://www.rappler.com/life-and-style/books/rss/", True),
    ("asia", "rappler-feed", "https://www.rappler.com/rss", True),
    ("asia", "bangkokpost-life", "https://www.bangkokpost.com/rss/data/life.xml", True),
    ("asia", "vietnamnews-culture", "https://vietnamnews.vn/rss/culture.rss", True),
    ("asia", "inquirer-ent", "https://entertainment.inquirer.net/feed", True),
    # Middle East
    ("mea", "arabnews-culture", "https://www.arabnews.com/rss/culture.xml", True),
    ("mea", "arabnews-culture2", "https://www.arabnews.com/culture/rss", True),
    ("mea", "thenational-arts", "https://www.thenationalnews.com/arts-culture/rss/", True),
    ("mea", "alfanar", "https://www.al-fanarmedia.org/feed/", True),
    ("mea", "middleeasteye", "https://www.middleeasteye.net/rss", True),
    ("mea", "newarab", "https://www.newarab.com/rss", True),
    ("mea", "aawsat-culture", "https://english.aawsat.com/rss/culture", True),
    ("mea", "tehrantimes-culture", "https://www.tehrantimes.com/rss", True),
    ("mea", "hurriyet-culture", "https://www.hurriyetdailynews.com/rss/culture.xml", True),
    # Africa
    ("africa", "brittlepaper", "https://brittlepaper.com/feed/", True),
    ("africa", "republic-ng", "https://republic.com.ng/feed/", True),
    ("africa", "afrocritik", "https://www.afrocritik.com/feed/", True),
    ("africa", "africanarguments", "https://africanarguments.org/feed/", True),
    ("africa", "thecontinent", "https://www.thecontinent.org/feed", True),
    ("africa", "mg-co-za", "https://mg.co.za/feed/", True),
    ("africa", "premiumtimes-ent", "https://www.premiumtimesng.com/category/entertainment/feed", True),
    ("africa", "eastafrican", "https://www.theeastafrican.co.ke/tea/feed", True),
    # Latin America
    ("latam", "letraslibres", "https://www.letraslibres.com/feed", True),
    ("latam", "eltiempo-cultura", "https://www.eltiempo.com/rss/cultura.xml", True),
    ("latam", "elespectador-cultura", "https://www.elespectador.com/rss/cultura/", True),
    ("latam", "gatopardo", "https://gatopardo.com/feed/", True),
    ("latam", "elcomercio-luces", "https://elcomercio.pe/feed/luces/", True),
    ("latam", "latercera-cultura", "https://www.latercera.com/arc/outboundfeeds/rss/categoria/cultura/", True),
    ("latam", "estadao-cultura", "https://www.estadao.com.br/rss/cultura/", True),
    # North America / Oceania / Intl orgs
    ("na", "cbc-books", "https://www.cbc.ca/webfeed/rss/rss-arts", True),
    ("na", "globeandmail-books", "https://www.theglobeandmail.com/arc/outboundfeeds/rss/category/books/", True),
    ("oceania", "smh-books", "https://www.smh.com.au/rss/books.xml", True),
    ("oceania", "smh-ent", "https://www.smh.com.au/rss/entertainment.xml", True),
    ("intlorg", "ipa-news", "https://www.internationalpublishers.org/news/rss", True),
    ("intlorg", "wipo-news", "https://www.wipo.int/pressroom/en/rss.xml", True),
    ("intlorg", "pen-international", "https://www.pen-international.org/feed/", True),
    ("intlorg", "unesco-culture", "https://www.unesco.org/en/rss/culture", True),
]


def fetch(url, proxy=True):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY} if proxy else {}))
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*", "Accept-Encoding": "gzip, deflate"})
    try:
        with op.open(req, timeout=16) as r:
            raw = r.read(3_000_000)
            enc = (r.headers.get("Content-Encoding") or "").lower()
            if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
                raw = gzip.decompress(raw)
            elif "deflate" in enc:
                try: raw = zlib.decompress(raw)
                except Exception: raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            return r.status, r.headers.get("Content-Type", ""), raw
    except urllib.error.HTTPError as e:
        return e.code, "", b""
    except Exception as e:
        return 0, str(e)[:100].encode("utf-8", "replace"), b""


def inspect(item):
    region, fid, url, proxy = item
    st, ct, raw = fetch(url, proxy)
    if st != 200 or not raw:
        return (fid, region, "FAIL", st, 0, "", ct if isinstance(ct, str) else "")
    text = None
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            text = raw.decode(enc); break
        except Exception:
            continue
    if text is None:
        text = raw.decode("utf-8", "replace")
    if not re.search(r"<(rss|feed|rdf:RDF)\b", text[:4000], re.I):
        title = re.search(r"<title[^>]*>(.*?)</title>", text, re.S | re.I)
        return (fid, region, "HTML", st, 0, (title.group(1).strip()[:45] if title else text[:50].replace("\n", " ")), "")
    text = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)[A-Za-z][A-Za-z0-9]+;", "&amp;", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text).lstrip("\ufeff \t\r\n")
    try:
        root = ET.fromstring(text)
    except Exception as e:
        return (fid, region, "XMLFAIL", st, 0, str(e)[:55], "")
    nodes = [el for el in root.iter() if el.tag.rsplit("}", 1)[-1].lower() in ("item", "entry")]
    dates = []
    first = ""
    for el in nodes[:1]:
        for ch in el:
            ln = ch.tag.rsplit("}", 1)[-1].lower()
            if ln == "title":
                first = "".join(ch.itertext()).strip()[:55]
            if ln in ("pubdate", "published", "updated", "date"):
                dates.append("".join(ch.itertext()).strip()[:24])
    return (fid, region, "OK", st, len(nodes), first, dates[0] if dates else "")


def main():
    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(inspect, CAND))
    for r in results:
        if r[2] == "OK":
            print(f"OK   {r[1]:<8} {r[0]:<24} n={r[4]:<4} {str(r[6])[:24]:<24} | {r[5]}")
    print("---- FAIL/NON-FEED ----")
    for r in results:
        if r[2] != "OK":
            print(f"{r[2]:<7} {r[1]:<8} {r[0]:<24} {str(r[3])[:12]:<12} {str(r[5])[:60]}")
    print("OK=%d/%d" % (sum(1 for r in results if r[2] == "OK"), len(results)))
    out = __import__("pathlib").Path(__file__).resolve().parent / "probe_intl_results.json"
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
