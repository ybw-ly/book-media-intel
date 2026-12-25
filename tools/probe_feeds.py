# -*- coding: utf-8 -*-
"""Probe candidate RSS/Atom feeds and report status + item counts.
Usage: C:\\py\\python.exe tools\\probe_feeds.py [--out path]
"""
import concurrent.futures as cf
import json
import re
import sys
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROXY = "http://127.0.0.1:7897"

CANDIDATES = [
    # desk, id, name, language, proxy, url
    # ---- publishing trade ----
    ("publishing", "pw-rss", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/feeds/rss.xml"),
    ("publishing", "pw-home", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/rss/"),
    ("publishing", "pw-index", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/index.php/rss"),
    ("publishing", "bookseller", "The Bookseller", "en", True, "https://www.thebookseller.com/rss"),
    ("publishing", "bookseller-news", "The Bookseller", "en", True, "https://www.thebookseller.com/rss/news"),
    ("publishing", "pubpersp", "Publishing Perspectives", "en", True, "https://publishingperspectives.com/feed/"),
    ("publishing", "tnps", "The New Publishing Standard", "en", True, "https://thenewpublishingstandard.com/feed/"),
    ("publishing", "pubtrends", "Publishing Trends", "en", True, "https://www.publishingtrends.com/feed/"),
    ("publishing", "shelf-awareness", "Shelf Awareness", "en", True, "https://www.shelf-awareness.com/rss.xml"),
    ("publishing", "shelf-feed", "Shelf Awareness", "en", True, "https://shelf-awareness.com/feed/"),
    ("publishing", "janefriedman", "Jane Friedman", "en", True, "https://janefriedman.com/feed/"),
    ("publishing", "livreshebdo", "Livres Hebdo", "fr", True, "https://www.livreshebdo.fr/rss.xml"),
    ("publishing", "actualitte", "ActuaLitté", "fr", True, "https://www.actualitte.com/rss.xml"),
    ("publishing", "buchreport", "Buchreport", "de", True, "https://www.buchreport.de/feed/"),
    ("publishing", "boersenblatt", "Börsenblatt", "de", True, "https://www.boersenblatt.net/rss"),
    ("publishing", "hanmoto", "版元ドットコム", "ja", False, "https://www.hanmoto.com/rss/news.rdf"),
    ("publishing", "shinbunka", "新文化", "ja", False, "https://www.shinbunka.co.jp/rss/"),
    ("publishing", "openbook-tw", "Openbook 閱讀誌", "zh-Hant", False, "https://www.openbook.org.tw/rss.xml"),
    ("publishing", "cna-culture", "中央社 文化", "zh-Hant", False, "https://feeds.feedburner.com/rsscna/culture"),
    ("publishing", "nppa", "国家新闻出版署", "zh", False, "https://www.nppa.gov.cn/rss.xml"),
    ("publishing", "bookdao", "百道网", "zh", False, "http://www.bookdao.com/rss/"),
    ("publishing", "cptoday", "出版商务周报", "zh", False, "https://www.cptoday.cn/rss"),
    # ---- books / reviews ----
    ("books", "lithub", "Literary Hub", "en", True, "https://lithub.com/feed/"),
    ("books", "millions", "The Millions", "en", True, "https://themillions.com/feed"),
    ("books", "electriclit", "Electric Literature", "en", True, "https://electricliterature.com/feed/"),
    ("books", "bookriot", "Book Riot", "en", True, "https://bookriot.com/feed/"),
    ("books", "crimereads", "CrimeReads", "en", True, "https://crimereads.com/feed/"),
    ("books", "locus", "Locus Online", "en", True, "https://locusmag.com/feed/"),
    ("books", "reactor", "Reactor", "en", True, "https://reactormag.com/feed/"),
    ("books", "grimdark", "Grimdark Magazine", "en", True, "https://www.grimdarkmagazine.com/feed/"),
    ("books", "fantasyhive", "Fantasy Hive", "en", True, "https://fantasy-hive.co.uk/feed/"),
    ("books", "guardian-books", "The Guardian Books", "en", True, "https://www.theguardian.com/books/rss"),
    ("books", "nyt-books", "The New York Times Books", "en", True, "https://rss.nytimes.com/services/xml/rss/nyt/Books.xml"),
    ("books", "latimes-books", "Los Angeles Times Books", "en", True, "https://www.latimes.com/books/rss2.0.xml"),
    ("books", "npr-books", "NPR Books", "en", True, "https://feeds.npr.org/1008/rss.xml"),
    ("books", "wwb", "Words Without Borders", "en", True, "https://www.wordswithoutborders.org/feed/"),
    ("books", "asymptote", "Asymptote", "en", True, "https://asymptotejournal.com/feed/"),
    ("books", "parisreview", "The Paris Review", "en", True, "https://www.theparisreview.org/blog/feed/"),
    ("books", "parisreview-feed", "The Paris Review", "en", True, "https://www.theparisreview.org/feed/"),
    ("books", "tor-de", "Tor Online", "de", True, "https://www.tor-online.de/feed/"),
    ("books", "elbakin", "Elbakin.net", "fr", True, "https://www.elbakin.net/rss.xml"),
    ("books", "actu-sf", "ActuSF", "fr", True, "https://www.actusf.com/spip.php?page=backend"),
    ("books", "nocturne", "Nocturne", "hu", True, "https://nocturne.hu/feed/"),
    # ---- screen / series / adaptation ----
    ("screen", "deadline-tv", "Deadline TV", "en", True, "https://deadline.com/v/tv/feed/"),
    ("screen", "deadline", "Deadline", "en", True, "https://deadline.com/feed/"),
    ("screen", "variety-tv", "Variety TV", "en", True, "https://variety.com/v/tv/feed/"),
    ("screen", "variety", "Variety", "en", True, "https://variety.com/feed/"),
    ("screen", "thr-tv", "The Hollywood Reporter TV", "en", True, "https://www.hollywoodreporter.com/c/tv/feed/"),
    ("screen", "thr", "The Hollywood Reporter", "en", True, "https://www.hollywoodreporter.com/feed/"),
    ("screen", "tvline", "TVLine", "en", True, "https://tvline.com/feed/"),
    ("screen", "vulture", "Vulture", "en", True, "https://www.vulture.com/feed/rss/index.html"),
    ("screen", "indiewire-tv", "IndieWire TV", "en", True, "https://www.indiewire.com/c/tv/feed/"),
    ("screen", "collider", "Collider", "en", True, "https://collider.com/feed/"),
    ("screen", "thewrap", "TheWrap", "en", True, "https://www.thewrap.com/feed/"),
    ("screen", "bleedingcool", "Bleeding Cool", "en", True, "https://bleedingcool.com/feed/"),
    ("screen", "c21", "C21Media", "en", True, "https://www.c21media.net/feed/"),
    ("screen", "kidscreen", "Kidscreen", "en", True, "https://kidscreen.com/feed/"),
    ("screen", "realscreen", "Realscreen", "en", True, "https://realscreen.com/feed/"),
    ("screen", "worldscreen", "World Screen", "en", True, "https://worldscreen.com/feed/"),
    ("screen", "worldscreen-tv", "World Screen", "en", True, "https://worldscreen.com/tvinsider/feed/"),
    ("screen", "ann", "Anime News Network", "en", True, "https://www.animenewsnetwork.com/newsfeed/"),
    ("screen", "ann-rss", "Anime News Network", "en", True, "https://www.animenewsnetwork.com/all/rss.xml"),
    ("screen", "crunchyroll", "Crunchyroll News", "en", True, "https://www.crunchyroll.com/news/feed"),
    ("screen", "tvtonight", "TV Tonight", "en", True, "https://tvtonight.com.au/feed/"),
    ("screen", "denofgeek", "Den of Geek", "en", True, "https://www.denofgeek.com/feed/"),
    ("screen", "slashfilm", "/Film", "en", True, "https://www.slashfilm.com/feed/"),
    ("screen", "tvseriesfinale", "TV Series Finale", "en", True, "https://tvseriesfinale.com/feed/"),
    ("screen", "spoilertv", "SpoilerTV", "en", True, "https://www.spoilertv.com/feeds/posts/default?alt=rss"),
    ("screen", "tudum", "Netflix Tudum", "en", True, "https://www.netflix.com/tudum/feed"),
    ("screen", "natalie-comic", "Natalie Comic", "ja", True, "https://natalie.mu/comic/feed/news"),
    ("screen", "natalie-eiga", "Natalie Eiga", "ja", True, "https://natalie.mu/eiga/feed/news"),
    ("screen", "animeanime", "Anime!Anime!", "ja", True, "https://animeanime.jp/rss/index.rdf"),
    ("screen", "chinanews-culture", "中国新闻网 文化", "zh", False, "https://www.chinanews.com.cn/rss/culture.xml"),
    ("screen", "people-wenyu", "人民网 文娱", "zh", False, "http://www.people.com.cn/rss/wenyu.xml"),
    ("screen", "xinhua-ent", "新华网 娱乐", "zh", False, "http://www.xinhuanet.com/ent/news_ent.xml"),
    # ---- desktop publishing / print / typography ----
    ("dtp", "creativepro", "CreativePro", "en", True, "https://creativepro.com/feed/"),
    ("dtp", "indesignsecrets", "InDesignSecrets", "en", True, "https://indesignsecrets.com/feed"),
    ("dtp", "printmag", "PRINT Magazine", "en", True, "https://www.printmag.com/feed/"),
    ("dtp", "fontsinuse", "Fonts In Use", "en", True, "https://fontsinuse.com/feed"),
    ("dtp", "ilovetypography", "I Love Typography", "en", True, "https://ilovetypography.com/feed/"),
    ("dtp", "adobeblog", "Adobe Blog", "en", True, "https://blog.adobe.com/feed"),
    ("dtp", "affinity-blog", "Affinity Blog", "en", True, "https://affinity.serif.com/en-us/blog/feed/"),
    ("dtp", "printweek", "PrintWeek", "en", True, "https://www.printweek.com/rss"),
    ("dtp", "printingimpressions", "Printing Impressions", "en", True, "https://www.printingimpressions.com/rss"),
    ("dtp", "whatthethink", "WhatTheyThink", "en", True, "https://whatthethink.com/feed/"),
    ("dtp", "printingnews", "Printing News", "en", True, "https://www.printingnews.com/rss"),
    ("dtp", "labels-labeling", "Labels & Labeling", "en", True, "https://www.labelsandlabeling.com/rss"),
    ("dtp", "latex-news", "LaTeX Project", "en", True, "https://www.latex-project.org/feed.xml"),
    ("dtp", "overleaf", "Overleaf Blog", "en", True, "https://www.overleaf.com/blog/feed"),
    ("dtp", "scribus", "Scribus", "en", True, "https://www.scribus.net/feed/"),
    ("dtp", "publishdrive", "PublishDrive", "en", True, "https://publishdrive.com/blog/feed/"),
    ("dtp", "reedsy", "Reedsy Blog", "en", True, "https://blog.reedsy.com/feed/"),
    ("dtp", "selfpubadvice", "Self-Publishing Advice", "en", True, "https://selfpublishingadvice.org/feed/"),
    ("dtp", "kindlepreneur", "Kindlepreneur", "en", True, "https://kindlepreneur.com/feed/"),
    ("dtp", "d2d", "Draft2Digital", "en", True, "https://draft2digital.com/blog/feed/"),
    ("dtp", "bookbub", "BookBub Partners", "en", True, "https://insights.bookbub.com/feed/"),
    ("dtp", "smashing", "Smashing Magazine", "en", True, "https://www.smashingmagazine.com/feed/"),
    ("dtp", "type-together", "TypeTogether", "en", True, "https://www.type-together.com/rss"),
    ("dtp", "drupa", "drupa", "en", True, "https://www.drupa.com/en/feed"),
    ("dtp", "heidelberg", "Heidelberg", "en", True, "https://www.heidelberg.com/global/en/feed"),
    ("dtp", "designweek", "Design Week", "en", True, "https://www.designweek.co.uk/feed/"),
    ("dtp", "creativebloq", "Creative Bloq", "en", True, "https://www.creativebloq.com/feed"),
]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 BookScreenIntel/0.1"
NS = {"atom": "http://www.w3.org/2005/Atom", "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rss": "http://purl.org/rss/1.0/", "dc": "http://purl.org/dc/elements/1.1/"}


def localname(tag):
    return tag.rsplit("}", 1)[-1].lower()


def inspect(data, ctype):
    text = None
    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            text = data.decode(enc)
            break
        except Exception:
            continue
    if text is None:
        return 0, "", "decode-fail"
    head = text[:2000]
    m = re.search(r'encoding=["\']([\w-]+)["\']', head)
    if m and m.group(1).lower() not in ("utf-8", "utf8"):
        try:
            text = data.decode(m.group(1), errors="replace")
        except Exception:
            pass
    text = text.lstrip("\ufeff \t\r\n")
    try:
        root = ET.fromstring(text)
    except Exception as e:
        snippet = re.sub(r"\s+", " ", text[:120])
        return 0, "", "xml-fail: %s | %s" % (str(e)[:60], snippet)
    items = []
    if localname(root.tag) == "feed":
        items = [el for el in root if localname(el.tag) == "entry"]
    else:
        for el in root.iter():
            if localname(el.tag) == "item":
                items.append(el)
    first = ""
    for el in items[:1]:
        for ch in el:
            if localname(ch.tag) == "title":
                first = re.sub(r"\s+", " ", "".join(ch.itertext())).strip()[:90]
                break
    return len(items), first, "ok"


def probe(entry):
    desk, fid, name, lang, use_proxy, url = entry
    t0 = time.time()
    if use_proxy:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
    else:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
    })
    try:
        with opener.open(req, timeout=18) as r:
            data = r.read(4_000_000)
            ctype = r.headers.get("Content-Type", "")
            final = r.geturl()
            status = r.status
        n, first, msg = inspect(data, ctype)
        return {"desk": desk, "id": fid, "name": name, "lang": lang, "proxy": use_proxy, "url": url,
                "final_url": final, "status": status, "bytes": len(data), "ctype": ctype,
                "items": n, "first": first, "result": msg, "sec": round(time.time() - t0, 1)}
    except urllib.error.HTTPError as e:
        return {"desk": desk, "id": fid, "name": name, "lang": lang, "proxy": use_proxy, "url": url,
                "status": e.code, "items": 0, "first": "", "result": "http-%s" % e.code, "sec": round(time.time() - t0, 1)}
    except Exception as e:
        return {"desk": desk, "id": fid, "name": name, "lang": lang, "proxy": use_proxy, "url": url,
                "status": 0, "items": 0, "first": "", "result": "err: %s" % str(e)[:100], "sec": round(time.time() - t0, 1)}


def main():
    out = HERE / "probe_results.json"
    if "--out" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--out") + 1])
    results = []
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        for r in ex.map(probe, CANDIDATES):
            results.append(r)
            ok = r.get("items", 0) > 0
            print("%-4s %-20s %-9s items=%-4s %5.1fs %s | %s" % (
                "OK" if ok else "FAIL", r["id"], r["desk"], r.get("items"), r["sec"], r["result"][:60], r.get("first", "")[:60]), flush=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE", out, "OK=%d/%d" % (sum(1 for r in results if r.get("items", 0) > 0), len(results)))


if __name__ == "__main__":
    main()
