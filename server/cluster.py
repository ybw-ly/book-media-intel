# -*- coding: utf-8 -*-
"""Deterministic story-chain clustering (same event across sources)."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from typing import Any

from textutil import iso, now_utc, parse_iso, title_tokens
from classify import get_classifier


class _UnionFind:
    def __init__(self):
        self.parent: dict[str, str] = {}
        self.size: dict[str, int] = defaultdict(lambda: 1)

    def find(self, x: str) -> str:
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str, max_size: int = 12) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return True
        if self.size[ra] + self.size[rb] > max_size:
            return False
        if self.size[ra] < self.size[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.size[ra] += self.size[rb]
        return True


def assign_clusters(conn, days: int = 14, now=None, stopwords: set[str] | None = None) -> dict[str, Any]:
    """Recompute cluster ids for recent non-filtered articles; returns stats."""
    now = now or now_utc()
    cutoff = iso(now - timedelta(days=days))
    if stopwords is None:
        try:
            stopwords = get_classifier().stopwords
        except Exception:
            stopwords = set()
    rows = conn.execute(
        "SELECT id, title, published_at FROM articles WHERE published_at >= ? AND filtered = 0",
        (cutoff,),
    ).fetchall()
    if not rows:
        return {"articles": 0, "clusters": 0}
    tokens = {r["id"]: title_tokens(r["title"], stopwords) for r in rows}
    titles_norm = {}
    for r in rows:
        titles_norm[r["id"]] = " ".join("".join(ch.lower() if ch.isalnum() else " " for ch in r["title"]).split())

    uf = _UnionFind()
    for rid in tokens:
        uf.find(rid)

    # 1) identical normalized titles
    by_title: dict[str, list[str]] = defaultdict(list)
    for rid, tn in titles_norm.items():
        if tn:
            by_title[tn].append(rid)
    for title, ids in by_title.items():
        limit = max(12, len(ids)) if len(title.replace(" ", "")) >= 12 else 12
        for other in ids[1:]:
            uf.union(ids[0], other, max_size=limit)

    # 2) token similarity over pairs sharing at least 2 distinctive tokens
    inverted: dict[str, list[str]] = defaultdict(list)
    for rid, toks in tokens.items():
        for t in toks:
            inverted[t].append(rid)
    pair_shared: dict[tuple[str, str], int] = defaultdict(int)
    for tok, ids in inverted.items():
        if len(ids) < 2 or len(ids) > 80:
            continue
        ids = sorted(ids)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                pair_shared[(ids[i], ids[j])] += 1
    for (a, b), shared in pair_shared.items():
        if shared < 2:
            continue
        ta, tb = tokens[a], tokens[b]
        union_size = len(ta) + len(tb) - shared
        jac = shared / float(union_size) if union_size else 0.0
        smaller = min(len(ta), len(tb))
        subset = smaller >= 3 and shared == smaller
        if jac >= 0.45 or (shared >= 3 and jac >= 0.33) or subset:
            uf.union(a, b)

    comps: dict[str, list[str]] = defaultdict(list)
    for rid in tokens:
        comps[uf.find(rid)].append(rid)
    cluster_map: dict[str, str] = {}
    multi = 0
    for members in comps.values():
        cid = min(members)
        if len(members) > 1:
            multi += 1
        for rid in members:
            cluster_map[rid] = cid
    # write changes
    updates = []
    old = {r["id"]: None for r in rows}
    for r in conn.execute(
        "SELECT id, cluster_id FROM articles WHERE published_at >= ?", (cutoff,)
    ).fetchall():
        old[r["id"]] = r["cluster_id"]
    for rid, cid in cluster_map.items():
        if old.get(rid) != cid:
            updates.append((cid, rid))
    if updates:
        conn.executemany("UPDATE articles SET cluster_id = ? WHERE id = ?", updates)
        conn.commit()
    return {"articles": len(cluster_map), "clusters": len(comps), "multi_clusters": multi, "updated": len(updates)}
