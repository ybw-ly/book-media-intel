# -*- coding: utf-8 -*-
"""Append verified international feeds to config/feeds.json (idempotent)."""
import json
from pathlib import Path

path = Path(r"<WORKSPACE>\agentworkplace3\bookscreen-intel\config\feeds.json")
data = json.loads(path.read_text(encoding="utf-8"))
existing_ids = {f["id"] for f in data["feeds"]}

NEW = [
    # ---------------- Europe ----------------
    {"id": "elpais-cultura", "name": "El País · Cultura", "publisher": "El País", "desk": "books", "language": "es", "country": "ES",
     "beat": "西语文化·图书", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/cultura/portada", "homepage": "https://elpais.com/cultura/",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    {"id": "abc-cultura", "name": "ABC · Cultura", "publisher": "ABC", "desk": "books", "language": "es", "country": "ES",
     "beat": "西语文化", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.abc.es/rss/feeds/abc_Cultura.xml", "homepage": "https://www.abc.es/cultura/",
     "refresh_minutes": 90, "max_items": 15, "enabled": True},
    {"id": "eldiario-libros", "name": "elDiario.es · Libros", "publisher": "elDiario.es", "desk": "books", "language": "es", "country": "ES",
     "beat": "西语图书", "kind": "rss", "proxy": True,
     "url": "https://www.eldiario.es/rss/cultura/libros/", "homepage": "https://www.eldiario.es/cultura/libros/",
     "refresh_minutes": 90, "max_items": 15, "enabled": True},
    {"id": "ansa-cultura", "name": "ANSA · Cultura", "publisher": "ANSA", "desk": "books", "language": "it", "country": "IT",
     "beat": "意大利文化·图书", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.ansa.it/sito/notizie/cultura/cultura_rss.xml", "homepage": "https://www.ansa.it/sito/notizie/cultura/cultura.shtml",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    {"id": "repubblica-cultura", "name": "la Repubblica · Cultura", "publisher": "la Repubblica", "desk": "books", "language": "it", "country": "IT",
     "beat": "意大利文化", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.repubblica.it/rss/cultura/rss2.0.xml", "homepage": "https://www.repubblica.it/cultura/",
     "refresh_minutes": 90, "max_items": 15, "enabled": True},
    {"id": "lemonde-livres", "name": "Le Monde · Livres", "publisher": "Le Monde", "desk": "books", "language": "fr", "country": "FR",
     "beat": "法国图书", "kind": "rss", "proxy": True,
     "url": "https://www.lemonde.fr/livres/rss_full.xml", "homepage": "https://www.lemonde.fr/livres/",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    {"id": "lefigaro-livres", "name": "Le Figaro · Livres", "publisher": "Le Figaro", "desk": "books", "language": "fr", "country": "FR",
     "beat": "法国图书", "kind": "rss", "proxy": True,
     "url": "https://www.lefigaro.fr/rss/figaro_livres.xml", "homepage": "https://www.lefigaro.fr/livres",
     "refresh_minutes": 90, "max_items": 15, "enabled": True},
    {"id": "booklips", "name": "Booklips.pl", "publisher": "Booklips.pl", "desk": "books", "language": "pl", "country": "PL",
     "beat": "波兰图书", "kind": "rss", "proxy": True,
     "url": "https://booklips.pl/feed/", "homepage": "https://booklips.pl/",
     "refresh_minutes": 180, "max_items": 10, "enabled": True},
    {"id": "kommersant-culture", "name": "Kommersant · Culture", "publisher": "Kommersant", "desk": "books", "language": "ru", "country": "RU",
     "beat": "俄语文化", "kind": "rss", "proxy": True,
     "url": "https://www.kommersant.ru/RSS/section-culture.xml", "homepage": "https://www.kommersant.ru/kultura",
     "refresh_minutes": 120, "max_items": 12, "enabled": True},
    {"id": "wipo-news", "name": "WIPO News", "publisher": "World Intellectual Property Organization", "desk": "publishing", "language": "en", "country": "INTL",
     "beat": "国际知识产权", "kind": "rss", "proxy": True,
     "url": "https://www.wipo.int/pressroom/en/rss.xml", "homepage": "https://www.wipo.int/pressroom/en/",
     "refresh_minutes": 720, "max_items": 10, "enabled": True},
    # ---------------- North America ----------------
    {"id": "cbc-books", "name": "CBC Books", "publisher": "CBC", "desk": "books", "language": "en", "country": "CA",
     "beat": "加拿大图书", "kind": "rss", "proxy": True,
     "url": "https://www.cbc.ca/webfeed/rss/rss-arts", "homepage": "https://www.cbc.ca/books",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    # ---------------- East Asia ----------------
    {"id": "hani-culture", "name": "The Hankyoreh · Culture", "publisher": "The Hankyoreh", "desk": "books", "language": "ko", "country": "KR",
     "beat": "韩国文化·文学", "kind": "rss", "proxy": True,
     "url": "https://english.hani.co.kr/rss/culture", "homepage": "https://english.hani.co.kr/",
     "refresh_minutes": 120, "max_items": 15, "enabled": True},
    {"id": "soompi", "name": "Soompi", "publisher": "Soompi", "desk": "screen", "language": "en", "country": "KR",
     "beat": "韩剧动态", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.soompi.com/feed", "homepage": "https://www.soompi.com/",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    # ---------------- South Asia ----------------
    {"id": "thehindu-books", "name": "The Hindu · Books", "publisher": "The Hindu", "desk": "books", "language": "en", "country": "IN",
     "beat": "印度书评", "kind": "rss", "proxy": True,
     "url": "https://www.thehindu.com/books/?service=rss", "homepage": "https://www.thehindu.com/books/",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    {"id": "thehindu-ent", "name": "The Hindu · Entertainment", "publisher": "The Hindu", "desk": "screen", "language": "en", "country": "IN",
     "beat": "印度影视", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.thehindu.com/entertainment/?service=rss", "homepage": "https://www.thehindu.com/entertainment/",
     "refresh_minutes": 60, "max_items": 20, "enabled": True},
    {"id": "ht-books", "name": "Hindustan Times · Books", "publisher": "Hindustan Times", "desk": "books", "language": "en", "country": "IN",
     "beat": "印度新书", "kind": "rss", "proxy": True,
     "url": "https://www.hindustantimes.com/feeds/rss/books/rssfeed.xml", "homepage": "https://www.hindustantimes.com/books",
     "refresh_minutes": 180, "max_items": 8, "enabled": True},
    # ---------------- Middle East & North Africa ----------------
    {"id": "arablit", "name": "ArabLit", "publisher": "ArabLit", "desk": "books", "language": "en", "country": "MENA",
     "beat": "阿拉伯文学·翻译", "kind": "rss", "proxy": True,
     "url": "https://arablit.org/feed/", "homepage": "https://arablit.org/",
     "refresh_minutes": 120, "max_items": 15, "enabled": True},
    # ---------------- Africa ----------------
    {"id": "brittlepaper", "name": "Brittle Paper", "publisher": "Brittle Paper", "desk": "books", "language": "en", "country": "NG",
     "beat": "非洲文学", "kind": "rss", "proxy": True,
     "url": "https://brittlepaper.com/feed/", "homepage": "https://brittlepaper.com/",
     "refresh_minutes": 120, "max_items": 15, "enabled": True},
    {"id": "afrocritik", "name": "Afrocritik", "publisher": "Afrocritik", "desk": "books", "language": "en", "country": "NG",
     "beat": "非洲文艺评论", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.afrocritik.com/feed/", "homepage": "https://www.afrocritik.com/",
     "refresh_minutes": 120, "max_items": 12, "enabled": True},
    # ---------------- Latin America ----------------
    {"id": "letraslibres", "name": "Letras Libres", "publisher": "Letras Libres", "desk": "books", "language": "es", "country": "MX",
     "beat": "拉美文学", "kind": "rss", "proxy": True,
     "url": "https://www.letraslibres.com/feed", "homepage": "https://www.letraslibres.com/",
     "refresh_minutes": 120, "max_items": 15, "enabled": True},
    {"id": "eltiempo-cultura", "name": "El Tiempo · Cultura", "publisher": "El Tiempo", "desk": "books", "language": "es", "country": "CO",
     "beat": "哥伦比亚文化", "kind": "rss", "proxy": True, "gate": True,
     "url": "https://www.eltiempo.com/rss/cultura.xml", "homepage": "https://www.eltiempo.com/cultura",
     "refresh_minutes": 120, "max_items": 10, "enabled": True},
]

added = 0
for f in NEW:
    if f["id"] not in existing_ids:
        data["feeds"].append(f)
        existing_ids.add(f["id"])
        added += 1
path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
print("added feeds", added, "total", len(data["feeds"]), "enabled", sum(1 for f in data["feeds"] if f.get("enabled", True)))
