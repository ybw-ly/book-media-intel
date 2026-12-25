# -*- coding: utf-8 -*-
import sys, json, time
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
from translate import Translator
import db
settings = json.load(open(r"<WORKSPACE>\agentworkplace3\bookscreen-intel\config\settings.json", encoding="utf-8"))
conn = db.connect()
t = Translator(conn, settings)
s = "「チェンソーマン 刺客篇」TVアニメとして27年夏放送！新キャストに内田雄馬ら"
for label, fn in [("mymemory-ja", lambda: t._mymemory(s, "zh-CN", "ja")), ("google", lambda: t._google(s, "zh-CN")), ("translate", lambda: t.translate(s, "zh-CN", "ja")["translated"])]:
    t0 = time.time()
    try:
        r = fn()
        print(label, round(time.time() - t0, 2), ascii(r)[:260])
    except Exception as e:
        print(label, "ERR", str(e)[:120])
conn.close()
