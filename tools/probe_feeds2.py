# -*- coding: utf-8 -*-
"""Second probe: alternative feeds + autodiscovery."""
import concurrent.futures as cf
import re
import sys
import time
import urllib.request
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from probe_feeds import inspect, UA, PROXY

CAND = [
    ("publishing", "pw-recent", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/feeds/recent/index.xml"),
    ("publishing", "pw-industry", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/feeds/section/industry-news/index.xml"),
    ("publishing", "pw-childrens", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/feeds/section/childrens/index.xml"),
    ("publishing", "pw-digital", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/feeds/section/digital/index.xml"),
    ("publishing", "pw-bestsellers", "Publishers Weekly", "en", True, "https://www.publishersweekly.com/pw/feeds/section/bestsellers/index.xml"),
    ("publishing", "pubpersp-fb", "Publishing Perspectives", "en", True, "http://feeds.feedburner.com/PublishingPerspectives"),
    ("publishing", "bookseller-rss2", "The Bookseller", "en", True, "https://www.thebookseller.com/rss.xml"),
    ("publishing", "bookseller-feed", "The Bookseller", "en", True, "https://www.thebookseller.com/feed"),
    ("publishing", "shelf-rss2", "Shelf Awareness", "en", True, "https://shelf-awareness.com/rss/shelf-awareness.xml"),
    ("publishing", "scholarlykitchen", "The Scholarly Kitchen", "en", True, "https://scholarlykitchen.sspnet.org/feed/"),
    ("publishing", "stm", "STM Publishing News", "en", True, "https://www.stm-publishing.com/feed/"),
    ("publishing", "researchinfo", "Research Information", "en", True, "https://www.researchinformation.info/rss"),
    ("publishing", "thebookdesigner", "The Book Designer", "en", True, "https://www.thebookdesigner.com/feed/"),
    ("publishing", "writerunboxed", "Writer Unboxed", "en", True, "https://writerunboxed.com/feed/"),
    ("publishing", "writtenword", "Written Word Media", "en", True, "https://www.writtenwordmedia.com/feed/"),
    ("publishing", "nathanbransford", "Nathan Bransford", "en", True, "https://nathanbransford.com/blog/feed/"),
    ("publishing", "americanlibraries", "American Libraries", "en", True, "https://americanlibrariesmagazine.org/feed/"),
    ("publishing", "libraryjournal", "Library Journal", "en", True, "https://www.libraryjournal.com/rss"),
    ("publishing", "slj", "School Library Journal", "en", True, "https://www.slj.com/rss"),
    ("publishing", "buchmesse-rss", "Frankfurter Buchmesse", "en", True, "https://www.buchmesse.de/en/news/rss"),
    ("publishing", "openbook-feed", "Openbook 閱讀誌", "zh-Hant", False, "https://www.openbook.org.tw/feed"),
    ("publishing", "chinawriter", "中国作家网", "zh", False, "http://www.chinawriter.com.cn/rss.xml"),
    ("publishing", "people-book", "人民网 读书", "zh", False, "http://www.people.com.cn/rss/book.xml"),
    ("publishing", "xinhua-book", "新华网 读书", "zh", False, "http://www.xinhuanet.com/book/news_book.xml"),
    ("publishing", "sina-book", "新浪读书", "zh", False, "http://rss.sina.com.cn/roll/cul/book.xml"),
    ("publishing", "cbbr", "中国出版传媒商报", "zh", False, "https://cbbr.com.cn/"),
    ("publishing", "cptoday-http", "出版商务周报", "zh", False, "http://www.cptoday.cn/"),
    ("publishing", "bookdao-www", "百道网", "zh", False, "https://www.bookdao.com/"),
    ("books", "newyorker-books", "The New Yorker Books", "en", True, "https://www.newyorker.com/feed/books"),
    ("books", "rumpus", "The Rumpus", "en", True, "https://therumpus.net/feed/"),
    ("books", "publicbooks", "Public Books", "en", True, "https://www.publicbooks.org/feed/"),
    ("books", "lareviewofbooks", "LA Review of Books", "en", True, "https://lareviewofbooks.org/feed/"),
    ("books", "strangehorizons", "Strange Horizons", "en", True, "https://strangehorizons.com/rss/"),
    ("books", "clarkesworld", "Clarkesworld", "en", True, "https://clarkesworldmagazine.com/feed/"),
    ("books", "lightspeed", "Lightspeed", "en", True, "https://www.lightspeedmagazine.com/feed/"),
    ("books", "bcs", "Beneath Ceaseless Skies", "en", True, "https://beneath-ceaseless-skies.com/feed/"),
    ("books", "file770", "File 770", "en", True, "https://file770.com/feed/"),
    ("books", "theoffing", "The Offing", "en", True, "https://theoffingmag.com/feed/"),
    ("books", "bookpage", "BookPage", "en", True, "https://bookpage.com/feed/"),
    ("books", "bookforum", "Bookforum", "en", True, "https://www.bookforum.com/feed"),
    ("books", "lithub-fb", "Literary Hub", "en", True, "http://feeds.feedburner.com/lithub/hPxA"),
    ("books", "nybooks", "New York Review of Books", "en", True, "https://www.nybooks.com/feed/"),
    ("books", "bostonreview", "Boston Review", "en", True, "https://www.bostonreview.net/feed/"),
    ("books", "hanmoto2", "版元ドットコム", "ja", False, "https://www.hanmoto.com/rss/news.xml"),
    ("books", "ehon", "絵本ナビ", "ja", False, "https://www.ehonnavi.net/rss/"),
    ("books", "udn-education", "聯合新聞網 文教", "zh-Hant", False, "https://udn.com/rssfeed/news/2/7227"),
    ("books", "ltn-supplement", "自由時報 副刊", "zh-Hant", False, "https://news.ltn.com.tw/rss/supplement.xml"),
    ("screen", "bbci-ent", "BBC Entertainment & Arts", "en", True, "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"),
    ("screen", "vulture2", "Vulture", "en", True, "https://www.vulture.com/feed/index.xml"),
    ("screen", "indiewire", "IndieWire", "en", True, "https://www.indiewire.com/feed/"),
    ("screen", "tvline-tv", "TVLine", "en", True, "https://tvline.com/tag/tv/feed/"),
    ("screen", "deadline-film", "Deadline Film", "en", True, "https://deadline.com/v/film/feed/"),
    ("screen", "variety-tv2", "Variety TV", "en", True, "https://variety.com/c/tv/feed/"),
    ("screen", "thr-tv2", "The Hollywood Reporter TV", "en", True, "https://www.hollywoodreporter.com/c/tv/feed/"),
    ("screen", "netflix-newsroom", "Netflix Newsroom", "en", True, "https://about.netflix.com/en/news/rss"),
    ("screen", "itv-press", "ITV Press Centre", "en", True, "https://www.itv.com/presscentre/rss"),
    ("screen", "apple-tv-press", "Apple TV+ Press", "en", True, "https://www.apple.com/tv-pr/rss/"),
    ("screen", "disney-tv", "Disney Television Studios", "en", True, "https://www.dgepress.com/feed/"),
    ("screen", "sony-tv", "Sony Pictures Television", "en", True, "https://www.sonypictures.com/corp/rss.xml"),
    ("screen", "thetvdb", "The TVDB", "en", True, "https://thetvdb.com/news/rss"),
    ("screen", "doctorwho", "Doctor Who TV", "en", True, "https://www.doctorwhotv.co.uk/feed"),
    ("screen", "tvfanatic", "TV Fanatic", "en", True, "https://www.tvfanatic.com/rss.xml"),
    ("screen", "screenrant", "ScreenRant", "en", True, "https://screenrant.com/feed/"),
    ("screen", "movieweb", "MovieWeb", "en", True, "https://movieweb.com/feed/"),
    ("screen", "whats-on-netflix", "What's on Netflix", "en", True, "https://www.whats-on-netflix.com/feed/"),
    ("screen", "jhud", "新浪娱乐", "zh", False, "http://rss.sina.com.cn/ent/hot_roll.xml"),
    ("screen", "163-ent", "网易娱乐", "zh", False, "https://ent.163.com/special/00031K7Q/rss_toutiao.xml"),
    ("screen", "ifeng-ent", "凤凰网 娱乐", "zh", False, "https://ent.ifeng.com/rss/index.xml"),
    ("screen", "yule-sohu", "搜狐娱乐", "zh", False, "https://yule.sohu.com/rss/yulexw.xml"),
    ("screen", "chinanews-cul", "中国新闻网 文化", "zh", False, "https://www.chinanews.com.cn/rss/cul.xml"),
    ("screen", "thepaper-ent", "澎湃新闻 娱乐", "zh", False, "https://feedx.net/rss/thepaper.xml"),
    ("dtp", "creativepro-pod", "The CreativePro Podcast", "en", True, "https://indesignsecrets.libsyn.com/rss"),
    ("dtp", "creativepro-fb", "CreativePro", "en", True, "http://feeds.feedburner.com/creativepro"),
    ("dtp", "indesignsecrets-fb", "InDesignSecrets", "en", True, "http://feeds.feedburner.com/InDesignSecrets"),
    ("dtp", "googlefonts", "Google Fonts Blog", "en", True, "https://fonts.googleblog.com/feeds/posts/default?alt=rss"),
    ("dtp", "monotype", "Monotype Blog", "en", True, "https://www.monotype.com/resources/blog/feed"),
    ("dtp", "fontwerk", "Fontwerk", "en", True, "https://fontwerk.com/blog/feed/"),
    ("dtp", "pdfassociation", "PDF Association", "en", True, "https://pdfa.org/feed/"),
    ("dtp", "texblog", "TeXblog", "en", True, "https://texblog.org/feed/"),
    ("dtp", "creativeboom", "Creative Boom", "en", True, "https://www.creativeboom.com/feed/"),
    ("dtp", "designobserver", "Design Observer", "en", True, "https://designobserver.com/feed/"),
    ("dtp", "brandnew", "Brand New", "en", True, "https://www.underconsideration.com/brandnew/feed.xml"),
    ("dtp", "commarts", "Communication Arts", "en", True, "https://www.commarts.com/rss"),
    ("dtp", "whatthethink-http", "WhatTheyThink", "en", True, "http://whatthethink.com/feed/"),
    ("dtp", "printweek-news", "PrintWeek", "en", True, "https://www.printweek.com/rss/news"),
    ("dtp", "piworld", "Printing Impressions", "en", True, "https://www.piworld.com/rss"),
    ("dtp", "packagingeurope", "Packaging Europe", "en", True, "https://packagingeurope.com/rss"),
    ("dtp", "printbusiness", "Print Business", "en", True, "https://www.printbusiness.co.uk/rss"),
    ("dtp", "adobe-blog2", "Adobe Blog", "en", True, "https://blog.adobe.com/en/publish/feed"),
    ("dtp", "affinity-blog2", "Affinity Blog", "en", True, "https://affinity.serif.com/en-us/blog/rss/"),
    ("dtp", "affinity-studio", "Affinity", "en", True, "https://www.affinity.studio/blog/feed/"),
    ("dtp", "quark", "Quark", "en", True, "https://www.quark.com/feed/"),
    ("dtp", "scribus-news", "Scribus", "en", True, "https://www.scribus.net/feed/"),
    ("dtp", "scribus-news2", "Scribus", "en", True, "https://scribus.net/feed/"),
    ("dtp", "publishdrive-feed", "PublishDrive", "en", True, "https://publishdrive.com/feed/"),
]


def discover(entry):
    """Fetch HTML homepage and show RSS link candidates."""
    desk, fid, name, lang, use_proxy, url = entry
    try:
        if use_proxy:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({"http": PROXY, "https": PROXY}))
        else:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,*/*"})
        with opener.open(req, timeout=18) as r:
            raw = r.read(2_000_000)
            status = r.status
            ctype = r.headers.get("Content-Type", "")
        text = raw.decode("utf-8", errors="replace")
        links = re.findall(r'<link[^>]+(?:rss|atom)[^>]*>', text, flags=re.I)[:8]
        rss_hrefs = re.findall(r'href=["\']([^"\']*(?:rss|feed|atom)[^"\']*)["\']', text, flags=re.I)[:12]
        title = re.search(r'<title[^>]*>(.*?)</title>', text, flags=re.S | re.I)
        return {"id": fid, "status": status, "ctype": ctype, "bytes": len(raw), "title": (title.group(1).strip()[:60] if title else ""),
                "links": links, "hrefs": list(dict.fromkeys(rss_hrefs))}
    except Exception as e:
        return {"id": fid, "error": str(e)[:120]}


def run_entry(entry):
    from probe_feeds import probe
    return probe(entry)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "feeds"
    if mode == "discover":
        pages = [
            ("publishing", "bookseller-page", "The Bookseller", "en", True, "https://www.thebookseller.com/"),
            ("publishing", "shelf-page", "Shelf Awareness", "en", True, "https://shelf-awareness.com/"),
            ("dtp", "creativepro-page", "CreativePro", "en", True, "https://creativepro.com/"),
            ("dtp", "indesignsecrets-page", "InDesignSecrets", "en", True, "https://indesignsecrets.com/"),
            ("dtp", "affinity-page", "Affinity", "en", True, "https://affinity.serif.com/en-us/blog/"),
            ("dtp", "adobe-page", "Adobe Blog", "en", True, "https://blog.adobe.com/"),
            ("dtp", "quark-page", "Quark", "en", True, "https://www.quark.com/"),
            ("publishing", "cbbr-page", "中国出版传媒商报", "zh", False, "https://cbbr.com.cn/"),
            ("publishing", "cptoday-page", "出版商务周报", "zh", False, "http://www.cptoday.cn/"),
            ("publishing", "bookdao-page", "百道网", "zh", False, "https://www.bookdao.com/"),
        ]
        with cf.ThreadPoolExecutor(max_workers=6) as ex:
            for r in ex.map(discover, pages):
                print(r["id"], r.get("status"), r.get("error", ""), "bytes=", r.get("bytes"), "title=", r.get("title"))
                for l in r.get("links", [])[:5]:
                    print("   LINK", l[:220])
                for h in r.get("hrefs", [])[:10]:
                    print("   HREF", h[:160])
        return
    results = []
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        for r in ex.map(run_entry, CAND):
            results.append(r)
            ok = r.get("items", 0) > 0
            print("%-4s %-22s %-9s items=%-4s %5.1fs %s | %s" % (
                "OK" if ok else "FAIL", r["id"], r["desk"], r.get("items"), r["sec"], r["result"][:55], r.get("first", "")[:55]), flush=True)
    out = Path(__file__).resolve().parent / "probe_results2.json"
    out.write_text(__import__("json").dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print("WROTE", out, "OK=%d/%d" % (sum(1 for r in results if r.get("items", 0) > 0), len(results)))


if __name__ == "__main__":
    main()
