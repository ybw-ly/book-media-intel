# -*- coding: utf-8 -*-
import urllib.request, json
B = "http://127.0.0.1:8793"
B = "http://127.0.0.1:8792"
def get(p):
    return json.loads(urllib.request.urlopen(B + p, timeout=15).read().decode("utf-8"))
print("health", get("/api/health"))
for h in (24, 72, 168, 720, 0):
    s = get("/api/stats?hours=%d" % h)
    f = get("/api/facets?hours=%d&intl=1" % h)
    print("stats", h, {k: s[k] for k in ("articles", "chains", "sources", "total_all", "filtered")},
          "| intl", f["total"], "sources", len(f["sources"]), "regions", [(r["id"], r["count"]) for r in f["regions"]])
f = get("/api/facets?hours=72")
print("desks72", f["desks"])
print("types72", f["content_types"])
print("langs72", f["languages"])
f = get("/api/facets?hours=168&intl=1")
print("intl7d desks?", get("/api/facets?hours=168&intl=1")["total"])
src = get("/api/sources")
print("sources", {k: src[k] for k in ("total", "enabled", "ok", "failing")})
print("disabled", [s["id"] for s in src["sources"] if not s["enabled"]])
print("failing", [(s["id"], s["last_error"]) for s in src["sources"] if s["enabled"] and s.get("last_error") and (not s.get("last_success_at") or (s.get("last_fetch_at") or "") > (s.get("last_success_at") or ""))])
print("by region 7d intl:", [(r["id"], r["count"]) for r in f["regions"]])
print("watchlist", get("/api/watchlist"))
print("running", get("/api/status")["status"].get("running"))
