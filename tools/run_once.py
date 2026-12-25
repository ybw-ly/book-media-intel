# -*- coding: utf-8 -*-
import json, sys, time
sys.path.insert(0, r"<WORKSPACE>\agentworkplace3\bookscreen-intel\server")
from ingest import run_cycle

t0 = time.time()
summary = run_cycle(force=True)
print(json.dumps({k: v for k, v in summary.items() if k != "errors"}, ensure_ascii=False, indent=1))
if summary.get("errors"):
    print("ERRORS:")
    for e in summary["errors"]:
        print("  ", e["id"], "->", e["error"][:140])
print("wall", round(time.time() - t0, 1))
