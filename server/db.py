# -*- coding: utf-8 -*-
"""SQLite storage, filtering, chains, radar, briefing and watchlist."""
from __future__ import annotations

import json
import os
import sqlite3
from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any

from textutil import iso, now_utc, now_iso, parse_iso
from regions import region_for_country, region_labels, resolve_region

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "data" / "pubintel.db"
DEFAULT_CONFIG = ROOT / "config"

_LEXICON_CACHE: dict | None = None


def _lexicon(config_dir: Path | str | None = None) -> dict:
    global _LEXICON_CACHE
    if config_dir is not None:
        return json.loads((Path(config_dir) / "lexicon.json").read_text(encoding="utf-8"))
    if _LEXICON_CACHE is None:
        _LEXICON_CACHE = json.loads((DEFAULT_CONFIG / "lexicon.json").read_text(encoding="utf-8"))
    return _LEXICON_CACHE


def desk_labels() -> dict[str, str]:
    return {d["id"]: d["label"] for d in _lexicon()["desks"]}


def topic_labels() -> dict[str, str]:
    return {t["id"]: t["label"] for t in _lexicon()["topics"]}


def type_labels() -> dict[str, str]:
    return {t["id"]: t["label"] for t in _lexicon()["content_types"]}


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    db_path = Path(path or os.environ.get("PUB_DB") or DEFAULT_DB)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS feeds (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            publisher TEXT,
            desk TEXT,
            language TEXT,
            country TEXT,
            beat TEXT,
            kind TEXT DEFAULT 'rss',
            url TEXT,
            homepage TEXT,
            enabled INTEGER DEFAULT 1,
            refresh_minutes INTEGER DEFAULT 60,
            max_items INTEGER DEFAULT 20,
            last_fetch_at TEXT,
            last_success_at TEXT,
            last_status INTEGER,
            last_error TEXT,
            etag TEXT,
            last_modified TEXT,
            fail_count INTEGER DEFAULT 0,
            total_items INTEGER DEFAULT 0,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS articles (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            summary TEXT DEFAULT '',
            url TEXT NOT NULL,
            canonical_url TEXT,
            image_url TEXT,
            feed_id TEXT NOT NULL,
            feed_name TEXT,
            publisher TEXT,
            desk TEXT NOT NULL DEFAULT 'publishing',
            topics TEXT DEFAULT '[]',
            content_type TEXT DEFAULT 'news',
            language TEXT DEFAULT 'en',
            country TEXT,
            region TEXT DEFAULT '',
            entities TEXT DEFAULT '[]',
            published_at TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            cluster_id TEXT,
            filtered INTEGER DEFAULT 0,
            translated_title TEXT DEFAULT '',
            translated_summary TEXT DEFAULT ''
        );
        CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(published_at DESC);
        CREATE INDEX IF NOT EXISTS idx_articles_feed ON articles(feed_id);
        CREATE INDEX IF NOT EXISTS idx_articles_cluster ON articles(cluster_id);
        CREATE INDEX IF NOT EXISTS idx_articles_desk ON articles(desk);
        CREATE TABLE IF NOT EXISTS translations (
            cache_key TEXT PRIMARY KEY,
            source_text TEXT,
            target TEXT,
            translated TEXT,
            provider TEXT,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS watched_terms (
            term TEXT PRIMARY KEY,
            created_at TEXT
        );
        CREATE TABLE IF NOT EXISTS saved_articles (
            article_id TEXT PRIMARY KEY,
            saved_at TEXT
        );
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        );
        CREATE TABLE IF NOT EXISTS ingest_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            started_at TEXT,
            finished_at TEXT,
            ok INTEGER DEFAULT 0,
            failed INTEGER DEFAULT 0,
            new_items INTEGER DEFAULT 0,
            total_items INTEGER DEFAULT 0,
            note TEXT
        );
        """
    )
    _migrate_articles(conn)
    conn.commit()


def _migrate_articles(conn: sqlite3.Connection) -> None:
    """Add newer columns to an existing DB and backfill article regions."""
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(articles)").fetchall()}
    if "region" not in cols:
        conn.execute("ALTER TABLE articles ADD COLUMN region TEXT DEFAULT ''")
    rows = conn.execute(
        "SELECT id, country, region FROM articles WHERE region IS NULL OR region = ''"
    ).fetchall()
    updates = [(region_for_country(r["country"]), r["id"]) for r in rows]
    if updates:
        conn.executemany("UPDATE articles SET region = ? WHERE id = ?", updates)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_articles_region ON articles(region)")


def sync_feeds(conn: sqlite3.Connection, feeds: list[dict[str, Any]]) -> None:
    now = now_iso()
    ids = []
    for f in feeds:
        fid = f.get("id")
        if not fid:
            continue
        ids.append(fid)
        conn.execute(
            """
            INSERT INTO feeds(id, name, publisher, desk, language, country, beat, kind, url, homepage,
                              enabled, refresh_minutes, max_items, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name, publisher=excluded.publisher, desk=excluded.desk,
                language=excluded.language, country=excluded.country, beat=excluded.beat,
                kind=excluded.kind, url=excluded.url, homepage=excluded.homepage,
                enabled=excluded.enabled, refresh_minutes=excluded.refresh_minutes,
                max_items=excluded.max_items, updated_at=excluded.updated_at
            """,
            (
                fid, f.get("name") or fid, f.get("publisher") or "", f.get("desk") or "publishing",
                f.get("language") or "en", f.get("country") or "", f.get("beat") or "",
                f.get("kind") or "rss", f.get("url") or "", f.get("homepage") or "",
                1 if f.get("enabled", True) else 0, int(f.get("refresh_minutes") or 60),
                int(f.get("max_items") or 20), now,
            ),
        )
    if ids:
        marks = ",".join("?" for _ in ids)
        conn.execute(f"UPDATE feeds SET enabled = 0 WHERE id NOT IN ({marks})", ids)
    conn.commit()


def meta_get(conn: sqlite3.Connection, key: str, default: Any = None) -> Any:
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    if not row:
        return default
    try:
        return json.loads(row["value"])
    except Exception:
        return row["value"]


def meta_set(conn: sqlite3.Connection, key: str, value: Any) -> None:
    conn.execute(
        "INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, json.dumps(value, ensure_ascii=False)),
    )


def watch_terms(conn: sqlite3.Connection) -> list[str]:
    return [r["term"] for r in conn.execute("SELECT term FROM watched_terms ORDER BY term").fetchall()]


def add_watch_term(conn: sqlite3.Connection, term: str) -> str:
    term = " ".join(str(term or "").split())[:60]
    if term:
        conn.execute(
            "INSERT OR IGNORE INTO watched_terms(term, created_at) VALUES (?, ?)", (term, now_iso())
        )
        conn.commit()
    return term


def remove_watch_term(conn: sqlite3.Connection, term: str) -> None:
    conn.execute("DELETE FROM watched_terms WHERE term = ?", (str(term or "").strip(),))
    conn.commit()


def saved_ids(conn: sqlite3.Connection) -> list[str]:
    return [r["article_id"] for r in conn.execute("SELECT article_id FROM saved_articles ORDER BY saved_at DESC").fetchall()]


def save_article(conn: sqlite3.Connection, article_id: str) -> None:
    conn.execute(
        "INSERT OR IGNORE INTO saved_articles(article_id, saved_at) VALUES (?, ?)",
        (str(article_id or ""), now_iso()),
    )
    conn.commit()


def unsave_article(conn: sqlite3.Connection, article_id: str) -> None:
    conn.execute("DELETE FROM saved_articles WHERE article_id = ?", (str(article_id or ""),))
    conn.commit()


def upsert_articles(conn: sqlite3.Connection, articles: list[dict[str, Any]]) -> int:
    if not articles:
        return 0
    new_count = 0
    for a in articles:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO articles(
                id, title, summary, url, canonical_url, image_url, feed_id, feed_name, publisher,
                desk, topics, content_type, language, country, region, entities, published_at, fetched_at,
                cluster_id, filtered
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                a["id"], a["title"], a.get("summary", ""), a["url"], a.get("canonical_url", ""),
                a.get("image_url") or "", a["feed_id"], a.get("feed_name", ""), a.get("publisher", ""),
                a.get("desk", "publishing"), json.dumps(a.get("topics", []), ensure_ascii=False),
                a.get("content_type", "news"), a.get("language", "en"), a.get("country", ""),
                a.get("region") or region_for_country(a.get("country", "")),
                json.dumps(a.get("entities", []), ensure_ascii=False), a["published_at"],
                a.get("fetched_at", now_iso()), a.get("cluster_id"), 1 if a.get("filtered") else 0,
            ),
        )
        if cur.rowcount > 0:
            new_count += 1
        elif (a.get("canonical_url") and a.get("feed_id") and (a.get("title") or "").strip()
              and not a.get("filtered")):
            # Only refresh an explicitly newer revision from the original feed.
            # Preserve article identity, saved links and any existing nonempty summary.
            conn.execute("""
                UPDATE articles SET title=?, summary=CASE WHEN trim(?)='' THEN summary ELSE ? END,
                    published_at=?, fetched_at=?, topics=?, entities=?, content_type=?
                WHERE id=? AND feed_id=? AND canonical_url=? AND filtered=0
                  AND julianday(?) > julianday(published_at)
            """, (a["title"], (a.get("summary") or "").strip(), a.get("summary") or "",
                  a["published_at"], a.get("fetched_at", now_iso()),
                  json.dumps(a.get("topics", []), ensure_ascii=False),
                  json.dumps(a.get("entities", []), ensure_ascii=False),
                  a.get("content_type", "news"), a["id"], a["feed_id"],
                  a["canonical_url"], a["published_at"]))
    conn.commit()
    return new_count


def _row_to_item(row: sqlite3.Row, watch: list[str] | None = None, cfg: dict | None = None) -> dict[str, Any]:
    cfg = cfg or _lexicon()
    dlabels = {d["id"]: d["label"] for d in cfg["desks"]}
    tlabels = {t["id"]: t["label"] for t in cfg["topics"]}
    clabels = {c["id"]: c["label"] for c in cfg["content_types"]}
    rlabels = region_labels()
    try:
        topics = json.loads(row["topics"] or "[]")
    except Exception:
        topics = []
    try:
        entities = json.loads(row["entities"] or "[]")
    except Exception:
        entities = []
    item = {
        "id": row["id"],
        "title": row["title"],
        "summary": row["summary"] or "",
        "url": row["url"],
        "canonical_url": row["canonical_url"] or "",
        "image_url": row["image_url"] or "",
        "feed_id": row["feed_id"],
        "feed_name": row["feed_name"] or "",
        "publisher": row["publisher"] or "",
        "desk": row["desk"],
        "desk_label": dlabels.get(row["desk"], row["desk"]),
        "topics": topics,
        "topic_labels": [tlabels.get(t, t) for t in topics],
        "content_type": row["content_type"] or "news",
        "content_type_label": clabels.get(row["content_type"] or "news", row["content_type"] or ""),
        "language": row["language"] or "",
        "country": row["country"] or "",
        "region": (row["region"] or region_for_country(row["country"] or "")),
        "region_label": rlabels.get(row["region"] or region_for_country(row["country"] or ""), ""),
        "entities": entities,
        "published_at": row["published_at"],
        "fetched_at": row["fetched_at"],
        "cluster_id": row["cluster_id"] or row["id"],
        "filtered": bool(row["filtered"]),
        "translated_title": row["translated_title"] or "",
        "translated_summary": row["translated_summary"] or "",
        "watch_hit": False,
        "watch_terms": [],
    }
    if watch:
        hay = " ".join([
            item["title"], item["summary"], item["translated_title"], item["translated_summary"],
            item["feed_name"], item["publisher"], item["desk_label"],
            " ".join(item["topic_labels"]), " ".join(entities),
        ]).casefold()
        hits = [w for w in watch if w and w.casefold() in hay]
        item["watch_hit"] = bool(hits)
        item["watch_terms"] = hits
    return item


def _load_items(
    conn: sqlite3.Connection,
    window_hours: float | None = None,
    desk: str | None = None,
    feed: str | None = None,
    lang: str | None = None,
    content_type: str | None = None,
    topic: str | None = None,
    region: str | None = None,
    intl: bool = False,
    include_filtered: bool = False,
    saved_only: bool = False,
    now=None,
    max_rows: int = 6000,
    with_watch: bool = True,
) -> list[dict[str, Any]]:
    now = now or now_utc()
    where = []
    params: list[Any] = []
    if not include_filtered:
        where.append("filtered = 0")
    if window_hours and float(window_hours) > 0:
        cutoff = iso(now - timedelta(hours=float(window_hours)))
        where.append("published_at >= ?")
        params.append(cutoff)
    if desk:
        where.append("desk = ?")
        params.append(desk)
    if feed:
        where.append("feed_id = ?")
        params.append(feed)
    if lang:
        where.append("language = ?")
        params.append(lang)
    if content_type:
        where.append("content_type = ?")
        params.append(content_type)
    if topic:
        where.append("topics LIKE ?")
        params.append(f'%"{topic}"%')
    if region:
        where.append("region = ?")
        params.append(region)
    if intl:
        where.append("country != 'CN'")
    if saved_only:
        where.append("id IN (SELECT article_id FROM saved_articles)")
    sql = "SELECT * FROM articles"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY published_at DESC LIMIT ?"
    params.append(int(max_rows))
    rows = conn.execute(sql, params).fetchall()
    watch = watch_terms(conn) if with_watch else []
    cfg = _lexicon()
    return [_row_to_item(r, watch, cfg) for r in rows]


def _match_query(item: dict[str, Any], token: str) -> float:
    t = token.casefold()
    title = (item["title"] + " " + item.get("translated_title", "")).casefold()
    summary = (item["summary"] + " " + item.get("translated_summary", "")).casefold()
    ents = " ".join(item.get("entities", [])).casefold()
    topics = " ".join(item.get("topic_labels", [])).casefold()
    feed = (item.get("feed_name", "") + " " + item.get("publisher", "") + " " + item.get("desk_label", "")).casefold()
    score = 0.0
    if t in title:
        score += 3.0
    if t in ents:
        score += 2.0
    if t in topics:
        score += 1.5
    if t in summary:
        score += 1.0
    if t in feed:
        score += 0.8
    return score


def query_articles(
    conn: sqlite3.Connection,
    window_hours: float | None = None,
    desk: str | None = None,
    feed: str | None = None,
    lang: str | None = None,
    content_type: str | None = None,
    topic: str | None = None,
    region: str | None = None,
    intl: bool = False,
    q: str | None = None,
    include_filtered: bool = False,
    saved_only: bool = False,
    watch_only: bool = False,
    sort: str | None = None,
    limit: int = 40,
    offset: int = 0,
    now=None,
    max_rows: int = 6000,
) -> dict[str, Any]:
    items = _load_items(
        conn, window_hours=window_hours, desk=desk, feed=feed, lang=lang,
        content_type=content_type, topic=topic, region=region, intl=intl,
        include_filtered=include_filtered, saved_only=saved_only, now=now, max_rows=max_rows,
    )
    if watch_only:
        items = [it for it in items if it["watch_hit"]]
    tokens = [t for t in str(q or "").split() if t.strip()]
    if tokens:
        matched = []
        for it in items:
            total = 0.0
            ok = True
            for tok in tokens:
                sc = _match_query(it, tok)
                if sc <= 0:
                    ok = False
                    break
                total += sc
            if ok:
                it["score"] = round(total, 2)
                matched.append(it)
        items = matched
    if sort is None:
        sort = "relevance" if tokens else "time"
    if tokens and sort == "relevance":
        # stable sort keeps the published_at DESC order among equal scores
        items.sort(key=lambda it: -float(it.get("score", 0)))
    else:
        items.sort(key=lambda it: it["published_at"], reverse=True)
    total = len(items)
    limit = max(1, min(int(limit or 40), 5000))
    offset = max(0, int(offset or 0))
    page = items[offset:offset + limit]
    return {"items": page, "total": total, "limit": limit, "offset": offset, "has_more": offset + limit < total}


def _chain_from_members(cid: str, members: list[dict[str, Any]]) -> dict[str, Any]:
    members = sorted(members, key=lambda it: it["published_at"], reverse=True)
    latest = members[0]
    topics: list[str] = []
    entities: list[str] = []
    topic_set: set[str] = set()
    ent_seen: set[str] = set()
    for m in members:
        for t in m.get("topics", []):
            if t not in topic_set and len(topics) < 6:
                topic_set.add(t)
                topics.append(t)
        for e in m.get("entities", []):
            if e not in ent_seen and len(entities) < 8:
                ent_seen.add(e)
                entities.append(e)
    sources = {m["feed_id"] for m in members}
    first_at = min(m["published_at"] for m in members)
    last_at = max(m["published_at"] for m in members)
    return {
        "cluster_id": cid,
        "size": len(members),
        "latest": latest,
        "members": members,
        "topics": topics,
        "entities": entities,
        "source_count": len(sources),
        "first_at": first_at,
        "last_at": last_at,
        "watch_hit": any(m.get("watch_hit") for m in members),
        "max_score": max((float(m.get("score", 0)) for m in members), default=0.0),
    }


def group_chains(items: list[dict[str, Any]], sort: str | None = None) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for it in items:
        groups[it.get("cluster_id") or it["id"]].append(it)
    chains = [_chain_from_members(cid, members) for cid, members in groups.items()]
    if sort == "relevance":
        chains.sort(key=lambda c: (-float(c["max_score"]), c["last_at"]), reverse=False)
    else:
        chains.sort(key=lambda c: c["last_at"], reverse=True)
    return chains


def search_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    sources = {it["feed_id"] for it in items}
    languages = sorted({it["language"] for it in items if it.get("language")})
    topic_counter: Counter = Counter()
    entity_counter: Counter = Counter()
    for it in items:
        for t in it.get("topic_labels", []):
            topic_counter[t] += 1
        for e in it.get("entities", []):
            entity_counter[e] += 1
    dates = [it["published_at"] for it in items if it.get("published_at")]
    chains = [c for c in group_chains(items, sort="relevance") if c["size"] > 1][:4]
    return {
        "total": len(items),
        "sources": len(sources),
        "languages": languages,
        "from": min(dates) if dates else "",
        "to": max(dates) if dates else "",
        "topics": [{"label": k, "count": v} for k, v in topic_counter.most_common(8)],
        "entities": [{"name": k, "count": v} for k, v in entity_counter.most_common(8)],
        "chains": [
            {"cluster_id": c["cluster_id"], "size": c["size"], "title": c["latest"]["title"],
             "latest_at": c["latest"]["published_at"], "sources": c["source_count"]}
            for c in chains
        ],
    }


def query_chains(
    conn: sqlite3.Connection,
    window_hours: float | None = None,
    desk: str | None = None,
    feed: str | None = None,
    lang: str | None = None,
    content_type: str | None = None,
    topic: str | None = None,
    region: str | None = None,
    intl: bool = False,
    q: str | None = None,
    include_filtered: bool = False,
    saved_only: bool = False,
    watch_only: bool = False,
    sort: str | None = None,
    limit: int = 40,
    offset: int = 0,
    now=None,
    max_rows: int = 5000,
) -> dict[str, Any]:
    res = query_articles(
        conn, window_hours=window_hours, desk=desk, feed=feed, lang=lang,
        content_type=content_type, topic=topic, region=region, intl=intl, q=q,
        include_filtered=include_filtered, saved_only=saved_only, watch_only=watch_only,
        sort=sort, limit=max_rows, offset=0, now=now, max_rows=max_rows,
    )
    items = res["items"]
    tokens = str(q or "").split()
    chain_sort = "relevance" if tokens and (sort in (None, "relevance")) else "time"
    chains = group_chains(items, sort=chain_sort)
    total = len(chains)
    limit = max(1, min(int(limit or 40), 100))
    offset = max(0, int(offset or 0))
    page = chains[offset:offset + limit]
    result: dict[str, Any] = {
        "chains": page, "total": total, "items_total": len(items),
        "limit": limit, "offset": offset, "has_more": offset + limit < total,
    }
    if tokens:
        result["summary"] = search_summary(items)
    return result


def facets(conn: sqlite3.Connection, window_hours: float | None = None, now=None,
           region: str | None = None, intl: bool = False) -> dict[str, Any]:
    now = now or now_utc()
    where = ["filtered = 0"]
    params: list[Any] = []
    if window_hours and float(window_hours) > 0:
        where.append("published_at >= ?")
        params.append(iso(now - timedelta(hours=float(window_hours))))
    if region:
        where.append("region = ?")
        params.append(region)
    if intl:
        where.append("country != 'CN'")
    rows = conn.execute(
        "SELECT desk, topics, language, content_type, feed_id, feed_name, region FROM articles WHERE " + " AND ".join(where),
        params,
    ).fetchall()
    desks = Counter()
    topics = Counter()
    langs = Counter()
    ctypes = Counter()
    feeds = Counter()
    regions = Counter()
    names: dict[str, str] = {}
    for r in rows:
        desks[r["desk"]] += 1
        langs[r["language"]] += 1
        ctypes[r["content_type"]] += 1
        feeds[r["feed_id"]] += 1
        regions[r["region"] or "international"] += 1
        names[r["feed_id"]] = r["feed_name"] or r["feed_id"]
        try:
            tps = json.loads(r["topics"] or "[]")
        except Exception:
            tps = []
        for t in tps:
            topics[t] += 1
    return {
        "total": len(rows),
        "desks": [{"id": k, "count": v} for k, v in desks.most_common()],
        "topics": [{"id": k, "count": v} for k, v in topics.most_common()],
        "languages": [{"id": k, "count": v} for k, v in langs.most_common()],
        "content_types": [{"id": k, "count": v} for k, v in ctypes.most_common()],
        "regions": [{"id": k, "count": v} for k, v in regions.most_common()],
        "sources": [
            {"id": k, "name": names.get(k, k), "count": v}
            for k, v in sorted(feeds.items(), key=lambda kv: (-kv[1], names.get(kv[0], "")))
        ],
    }


def stats(conn: sqlite3.Connection, hours: float = 24, now=None) -> dict[str, Any]:
    now = now or now_utc()
    hours_val = float(hours or 0)
    use_window = hours_val > 0
    where = ["filtered = 0"]
    params: list[Any] = []
    if use_window:
        where.append("published_at >= ?")
        params.append(iso(now - timedelta(hours=hours_val)))
    row = conn.execute(
        "SELECT COUNT(*) AS n, COUNT(DISTINCT cluster_id) AS chains, COUNT(DISTINCT feed_id) AS sources, "
        "MAX(published_at) AS latest FROM articles WHERE " + " AND ".join(where),
        params,
    ).fetchone()
    total_row = conn.execute("SELECT COUNT(*) AS n FROM articles").fetchone()
    filtered_row = conn.execute("SELECT COUNT(*) AS n FROM articles WHERE filtered = 1").fetchone()
    watch_n = 0
    terms = watch_terms(conn)
    if terms:
        items = _load_items(conn, window_hours=hours_val if use_window else None, now=now, max_rows=6000)
        watch_n = sum(1 for it in items if it["watch_hit"])
    last_ingest = meta_get(conn, "last_ingest") or {}
    return {
        "hours": hours_val,
        "articles": row["n"], "chains": row["chains"] or 0, "sources": row["sources"] or 0,
        "latest_at": row["latest"] or "", "total_all": total_row["n"], "filtered": filtered_row["n"],
        "watch_hits": watch_n, "watch_terms": len(terms), "last_ingest": last_ingest,
    }


def trends(conn: sqlite3.Connection, hours: float = 168, now=None,
           region: str | None = None, intl: bool = False) -> dict[str, Any]:
    now = now or now_utc()
    hours = float(hours or 168)
    start_cur = iso(now - timedelta(hours=hours))
    start_prev = iso(now - timedelta(hours=hours * 2))
    where = ["filtered = 0", "published_at >= ?"]
    params: list[Any] = [start_prev]
    if region:
        where.append("region = ?")
        params.append(region)
    if intl:
        where.append("country != 'CN'")
    rows = conn.execute(
        "SELECT published_at, entities, topics FROM articles WHERE " + " AND ".join(where),
        params,
    ).fetchall()
    cur_e: Counter = Counter()
    prev_e: Counter = Counter()
    cur_t: Counter = Counter()
    prev_t: Counter = Counter()
    for r in rows:
        target_e = cur_e if r["published_at"] >= start_cur else prev_e
        target_t = cur_t if r["published_at"] >= start_cur else prev_t
        try:
            ents = json.loads(r["entities"] or "[]")
        except Exception:
            ents = []
        for e in ents:
            target_e[e] += 1
        try:
            tps = json.loads(r["topics"] or "[]")
        except Exception:
            tps = []
        for t in tps:
            target_t[t] += 1
    ent_types: dict[str, str] = {}
    try:
        from classify import get_classifier
        clf = get_classifier()
        ent_types = {e["name"]: e.get("type", "") for e in clf.entities}
    except Exception:
        pass
    entities = [
        {"name": name, "type": ent_types.get(name, ""), "count": count,
         "prev": prev_e.get(name, 0), "delta": count - prev_e.get(name, 0)}
        for name, count in cur_e.items()
    ]
    entities.sort(key=lambda x: (-x["count"], -x["delta"], x["name"]))
    tlabels = topic_labels()
    topics = [
        {"id": tid, "label": tlabels.get(tid, tid), "count": count,
         "prev": prev_t.get(tid, 0), "delta": count - prev_t.get(tid, 0)}
        for tid, count in cur_t.items()
    ]
    topics.sort(key=lambda x: (-x["count"], -x["delta"], x["id"]))
    return {"hours": hours, "entities": entities[:20], "topics": topics}


def briefing(conn: sqlite3.Connection, hours: float = 24, now=None) -> dict[str, Any]:
    now = now or now_utc()
    hours = float(hours or 24)
    items = _load_items(conn, window_hours=hours, now=now, max_rows=5000)
    chains = group_chains(items, sort="time")
    cfg = _lexicon()
    desk_order = [d["id"] for d in cfg["desks"]]
    by_desk: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in chains:
        d = c["latest"]["desk"]
        dscore = c["source_count"] * 3 + min(c["size"], 4) + (4 if c["watch_hit"] else 0)
        c["_brief_score"] = dscore
        by_desk[d].append(c)
    sections = []
    for desk in desk_order:
        pool = sorted(by_desk.get(desk, []), key=lambda c: (-c["_brief_score"], c["last_at"]))
        picked = []
        per_source: Counter = Counter()
        for c in pool:
            src = c["latest"]["feed_id"]
            if per_source[src] >= 2:
                continue
            picked.append(c)
            per_source[src] += 1
            if len(picked) >= 8:
                break
        for c in picked:
            c.pop("_brief_score", None)
        sections.append({"desk": desk, "label": desk_label(desk), "chain_count": len(pool), "items": picked})
    ent_counter: Counter = Counter()
    for it in items:
        for e in it.get("entities", []):
            ent_counter[e] += 1
    return {
        "generated_at": now_iso(), "window_hours": hours,
        "total_articles": len(items), "total_chains": len(chains),
        "watch_hits": sum(1 for it in items if it["watch_hit"]),
        "sections": sections,
        "top_entities": [{"name": k, "count": v} for k, v in ent_counter.most_common(12)],
    }


def desk_label(desk: str) -> str:
    return desk_labels().get(desk, desk)


def sources_health(conn: sqlite3.Connection, now=None) -> dict[str, Any]:
    now = now or now_utc()
    cut7 = iso(now - timedelta(days=7))
    cut30 = iso(now - timedelta(days=30))
    rows = conn.execute(
        """
        SELECT f.*,
          (SELECT COUNT(*) FROM articles a WHERE a.feed_id = f.id AND a.published_at >= ?) AS recent_7d,
          (SELECT COUNT(*) FROM articles a WHERE a.feed_id = f.id AND a.published_at >= ?) AS recent_30d,
          (SELECT COUNT(*) FROM articles a WHERE a.feed_id = f.id) AS total_count
        FROM feeds f
        """,
        (cut7, cut30),
    ).fetchall()
    order = {d["id"]: i for i, d in enumerate(_lexicon()["desks"])}
    out = []
    for r in rows:
        d = dict(r)
        d["enabled"] = bool(d["enabled"])
        d["desk_label"] = desk_label(d.get("desk") or "")
        out.append(d)
    out.sort(key=lambda x: (order.get(x.get("desk"), 9), x.get("name") or ""))
    total = len(out)
    enabled = sum(1 for x in out if x["enabled"])
    ok = sum(1 for x in out if x["enabled"] and x["last_success_at"] and x["fail_count"] == 0)
    failing = sum(
        1 for x in out
        if x["enabled"] and x.get("last_error")
        and (not x.get("last_success_at") or (x.get("last_fetch_at") or "") > (x.get("last_success_at") or ""))
    )
    return {"sources": out, "total": total, "enabled": enabled, "ok": ok, "failing": failing,
            "last_ingest": meta_get(conn, "last_ingest") or {}}


def get_article(conn: sqlite3.Connection, article_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM articles WHERE id = ?", (article_id,)).fetchone()
    if not row:
        return None
    watch = watch_terms(conn)
    cfg = _lexicon()
    item = _row_to_item(row, watch, cfg)
    siblings = []
    cid = item["cluster_id"]
    if cid:
        rows = conn.execute(
            "SELECT * FROM articles WHERE cluster_id = ? AND filtered = 0 ORDER BY published_at DESC LIMIT 20",
            (cid,),
        ).fetchall()
        siblings = [_row_to_item(r, watch, cfg) for r in rows]
    item["chain"] = siblings
    return item
