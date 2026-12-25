# -*- coding: utf-8 -*-
import json, sys
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
import db
from ingest import run_cycle

ids = sys.argv[1:]
conn = db.connect()
for fid in ids:
    conn.execute("UPDATE feeds SET last_fetch_at=NULL, fail_count=0 WHERE id=?", (fid,))
conn.commit(); conn.close()
s = run_cycle(force=True, only_feeds=ids)
print(json.dumps({k: v for k, v in s.items() if k != "errors"}, ensure_ascii=False))
for e in s.get("errors", []):
    print("ERR", e)
conn = db.connect()
for fid in ids:
    r = conn.execute("SELECT id, last_status, last_error, total_items, last_success_at FROM feeds WHERE id=?", (fid,)).fetchone()
    print(dict(r))
conn.close()
