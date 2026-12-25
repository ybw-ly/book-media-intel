# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db
from collections import Counter

conn = db.connect()
print("total", conn.execute("select count(*) from articles").fetchone()[0])
print("by region (all visible):")
for r in conn.execute("select region, count(*) n from articles where filtered=0 group by region order by n desc"):
    print(f"  {r['region']:<16} {r['n']}")
print("by region (72h visible):")
for r in conn.execute("select region, count(*) n from articles where filtered=0 and published_at>=datetime('now','-72 hours') group by region order by n desc"):
    print(f"  {r['region']:<16} {r['n']}")
print("intl 72h by country:")
for r in conn.execute("select country, count(*) n from articles where filtered=0 and country!='CN' and published_at>=datetime('now','-72 hours') group by country order by n desc limit 20"):
    print(f"  {r['country']:<6} {r['n']}")
print("intl 72h by desk:")
for r in conn.execute("select desk, count(*) n from articles where filtered=0 and country!='CN' and published_at>=datetime('now','-72 hours') group by desk order by n desc"):
    print(f"  {r['desk']:<12} {r['n']}")
ids = ["elpais-cultura", "abc-cultura", "eldiario-libros", "ansa-cultura", "repubblica-cultura", "lemonde-livres",
       "booklips", "kommersant-culture", "cbc-books", "hani-culture", "soompi", "thehindu-books", "thehindu-ent",
       "ht-books", "arablit", "brittlepaper", "afrocritik", "letraslibres", "eltiempo-cultura", "wipo-news"]
for fid in ids:
    print("====", fid)
    for r in conn.execute("select title, desk, topics, content_type, filtered, country from articles where feed_id=? order by published_at desc limit 4", (fid,)):
        print("  ", "F" if r["filtered"] else " ", r["country"], "|", r["desk"], "|", r["topics"], "|", r["title"][:85])
conn.close()
