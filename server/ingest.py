# -*- coding: utf-8 -*-
"""Feed ingestion: RSS/Atom + HTML list adapters, scheduler helpers."""
from __future__ import annotations

import concurrent.futures as cf
import gzip
import json
import logging
import os
import re
import ssl
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from datetime import timedelta
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin

from classify import get_classifier
from cluster import assign_clusters
from db import init_db, connect, meta_set, sync_feeds, upsert_articles
from regions import resolve_region
from textutil import (
    article_id, canonical_url, clean_text, iso, now_iso, now_utc, parse_datetime, strip_html, truncate,
)

LOG = logging.getLogger("ingest")
ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config"
DATE_IN_TEXT = re.compile(r"(\d{4})[-/年.](\d{1,2})[-/月.](\d{1,2})")
XML_DECL_ENC = re.compile(rb'<\?xml[^>]*encoding=["\']([\w.\-]+)["\']', re.I)
UNDEFINED_ENTITY = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)[A-Za-z][A-Za-z0-9]+;")


def load_settings(config_dir: Path | str | None = None) -> dict[str, Any]:
    cfg = Path(config_dir or DEFAULT_CONFIG)
    return json.loads((cfg / "settings.json").read_text(encoding="utf-8"))


def load_feeds(config_dir: Path | str | None = None) -> list[dict[str, Any]]:
    cfg = Path(config_dir or DEFAULT_CONFIG)
    data = json.loads((cfg / "feeds.json").read_text(encoding="utf-8"))
    return data.get("feeds", [])


class FetchError(Exception):
    def __init__(self, message: str, status: int = 0):
        super().__init__(message)
        self.status = status


class NotModified(Exception):
    pass


def _decode_bytes(data: bytes, declared_hint: str = "") -> str:
    candidates: list[str] = []
    if data[:3] == b"\xef\xbb\xbf":
        candidates.append("utf-8-sig")
    m = XML_DECL_ENC.search(data[:3000])
    if m:
        enc = m.group(1).decode("ascii", errors="ignore").lower()
        if enc in ("gb2312", "gbk", "gb18030"):
            enc = "gb18030"
        candidates.append(enc)
    if declared_hint:
        candidates.append(declared_hint)
    candidates.extend(["utf-8", "gb18030", "big5", "latin-1"])
    seen = set()
    for enc in candidates:
        if not enc or enc in seen:
            continue
        seen.add(enc)
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", errors="replace")


def _sanitize_xml(text: str) -> str:
    text = text.lstrip("\ufeff \t\r\n")
    text = UNDEFINED_ENTITY.sub("&amp;", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text


def _local(tag: Any) -> str:
    return str(tag).rsplit("}", 1)[-1].lower()


def _text_of(el: ET.Element) -> str:
    return "".join(el.itertext())


def _first_child_text(el: ET.Element, names: set[str]) -> str:
    for ch in list(el):
        if _local(ch.tag) in names:
            txt = _text_of(ch).strip()
            if txt:
                return txt
    return ""


def _atom_link(el: ET.Element) -> str:
    fallback = ""
    for ch in list(el):
        if _local(ch.tag) != "link":
            continue
        href = (ch.attrib.get("href") or "").strip()
        rel = (ch.attrib.get("rel") or "").strip().lower()
        if href:
            if rel in ("", "alternate"):
                return href
            if not fallback:
                fallback = href
        elif _text_of(ch).strip():
            return _text_of(ch).strip()
    return fallback


def parse_feed_bytes(data: bytes, content_type: str = "") -> list[dict[str, str]]:
    hint = ""
    m = re.search(r"charset=([\w.\-]+)", content_type or "", re.I)
    if m:
        hint = m.group(1).lower()
        if hint in ("gb2312", "gbk"):
            hint = "gb18030"
    text = _sanitize_xml(_decode_bytes(data, hint))
    root = ET.fromstring(text)
    is_atom = _local(root.tag) == "feed"
    nodes = [el for el in root if _local(el.tag) == "entry"] if is_atom else [
        el for el in root.iter() if _local(el.tag) == "item"
    ]
    out: list[dict[str, str]] = []
    for el in nodes:
        title = _first_child_text(el, {"title"})
        if is_atom:
            link = _atom_link(el)
        else:
            link = _first_child_text(el, {"link"})
            if not link:
                guid = _first_child_text(el, {"guid"})
                if guid.startswith("http"):
                    link = guid
        summary_raw = _first_child_text(el, {"description", "summary", "encoded", "content"})
        published = _first_child_text(
            el, {"pubdate", "published", "updated", "date", "issued", "created", "modified"}
        )
        image = ""
        for ch in el.iter():
            ln = _local(ch.tag)
            if ln == "enclosure":
                url = ch.attrib.get("url", "")
                ctype = ch.attrib.get("type", "")
                if url and (not ctype or ctype.lower().startswith("image")):
                    image = url
                    break
            if ln in ("content", "thumbnail") and ch.attrib.get("url"):
                medium = (ch.attrib.get("medium") or "").lower()
                ctype = (ch.attrib.get("type") or "").lower()
                if medium == "image" or ctype.startswith("image") or ln == "thumbnail":
                    image = ch.attrib["url"]
                    break
            if ln == "image" and ch.attrib.get("href"):
                image = ch.attrib["href"]
                break
        if not image and summary_raw:
            m2 = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', summary_raw, re.I)
            if m2:
                image = m2.group(1)
        out.append({
            "title": title, "url": link, "summary": summary_raw,
            "published_raw": published, "image_url": image,
        })
    return out


def _decompress(raw: bytes, encoding: str = "") -> bytes:
    enc = (encoding or "").lower()
    if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
        try:
            return gzip.decompress(raw)
        except Exception:
            return raw
    if "deflate" in enc:
        try:
            return zlib.decompress(raw)
        except Exception:
            try:
                return zlib.decompress(raw, -zlib.MAX_WBITS)
            except Exception:
                return raw
    return raw


def fetch_url(feed: dict[str, Any], url: str, settings: dict[str, Any],
              etag: str | None = None, last_modified: str | None = None,
              accept: str = "application/rss+xml, application/atom+xml, application/xml, text/xml, */*") -> tuple[int, Any, bytes]:
    use_proxy = feed.get("proxy", True)
    proxy = ""
    if use_proxy:
        proxy = os.environ.get("PUB_PROXY") or settings.get("proxy") or ""
    handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {})
    opener = urllib.request.build_opener(handler)
    headers = {
        "User-Agent": settings.get("user_agent", "Mozilla/5.0 BookScreenIntel/1.0"),
        "Accept": accept,
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,ja;q=0.7,de;q=0.6,fr;q=0.5,es;q=0.5,pt;q=0.5",
        "Accept-Encoding": "gzip, deflate",
    }
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified
    req = urllib.request.Request(url, headers=headers)
    timeout = float(settings.get("fetch_timeout_seconds", 20))
    try:
        try:
            response = opener.open(req, timeout=timeout)
        except (urllib.error.URLError, ConnectionError, TimeoutError) as exc:
            # A dropped proxy connection is common locally. Retry a public
            # feed once, directly, with the same TLS checks and validators.
            # Never retry an HTTP denial, certificate error or custom URL.
            cause = getattr(exc, "reason", exc)
            if not (proxy and url == feed.get("url") and feed.get("kind", "rss") == "rss"
                    and url.startswith("https://") and "@" not in url
                    and not isinstance(exc, urllib.error.HTTPError)
                    and isinstance(cause, (ssl.SSLEOFError, ConnectionResetError, TimeoutError))):
                raise
            # ProxyHandler rewrites the original request's host in place.
            retry = urllib.request.Request(url, headers=headers)
            response = urllib.request.build_opener(
                urllib.request.ProxyHandler({})).open(retry, timeout=timeout)
        with response as r:
            raw = r.read(6_000_000)
            raw = _decompress(raw, r.headers.get("Content-Encoding", ""))
            return int(getattr(r, "status", 200) or 200), r.headers, raw
    except urllib.error.HTTPError as e:
        if e.code == 304:
            raise NotModified() from e
        raise FetchError(f"http-{e.code}", e.code) from e
    except FetchError:
        raise
    except Exception as e:  # noqa: BLE001
        raise FetchError(str(e)[:160]) from e


def _fetch_html_entries(feed: dict[str, Any], settings: dict[str, Any]) -> list[dict[str, str]]:
    url = feed.get("list_url") or feed.get("url")
    _, headers, raw = fetch_url(feed, url, settings, accept="text/html,application/xhtml+xml,*/*")
    hint = ""
    m = re.search(r"charset=([\w.\-]+)", headers.get("Content-Type", "") if headers else "", re.I)
    if m:
        hint = m.group(1)
    text = _decode_bytes(raw, hint)
    pattern = re.compile(feed["item_regex"], re.S | re.I)
    url_group = int(feed.get("url_group", 1))
    title_group = int(feed.get("title_group", 2))
    date_group = feed.get("date_group")
    date_from_url = feed.get("date_from_url")
    title_extract = feed.get("title_extract_regex")
    by_url: dict[str, dict[str, str]] = {}
    for m in pattern.finditer(text):
        groups = m.groups()
        try:
            raw_url = groups[url_group - 1]
            raw_title = groups[title_group - 1] if title_group and len(groups) >= title_group else ""
        except Exception:
            continue
        full_url = urljoin(url, clean_text(raw_url))
        canon = canonical_url(full_url)
        if not canon:
            continue
        title = ""
        if title_extract:
            tm = re.search(title_extract, raw_title or "", re.S)
            if tm:
                title = clean_text(tm.group(1))
        if not title:
            title = clean_text(raw_title)
        date_raw = ""
        if date_group and len(groups) >= int(date_group):
            date_raw = groups[int(date_group) - 1] or ""
        if not date_raw and date_from_url:
            dm = re.search(date_from_url, full_url)
            if dm:
                date_raw = "-".join(dm.groups()[:3])
        existing = by_url.get(canon)
        if existing:
            # the same URL often appears twice (thumbnail + headline); keep the richest text
            if len(title) > len(existing["title"]):
                existing["title"] = title
            if date_raw and not existing.get("published_raw"):
                existing["published_raw"] = date_raw
        else:
            by_url[canon] = {
                "title": title, "url": canon, "summary": "", "published_raw": date_raw,
                "image_url": "", "_sort": 0,
            }
    entries = [e for e in by_url.values() if len(e["title"]) >= 4]
    detail_scan = int(feed.get("detail_scan") or 0)
    detail_date_re = feed.get("detail_date_regex")
    detail_summary_re = feed.get("detail_summary_regex")
    if (detail_scan and detail_date_re) or detail_summary_re:
        scan_n = detail_scan or len(entries)
        targets = entries[:scan_n]

        def enrich(entry: dict[str, str]) -> dict[str, str]:
            try:
                _, dheaders, draw = fetch_url(feed, entry["url"], settings, accept="text/html,application/xhtml+xml,*/*")
                dhint = ""
                dm2 = re.search(r"charset=([\w.\-]+)", dheaders.get("Content-Type", "") if dheaders else "", re.I)
                if dm2:
                    dhint = dm2.group(1)
                dtext = _decode_bytes(draw, dhint)
                if detail_date_re and not entry.get("published_raw"):
                    dm = re.search(detail_date_re, dtext, re.S | re.I)
                    if dm:
                        blob = dm.group(1) if dm.groups() else dm.group(0)
                        d3 = DATE_IN_TEXT.search(blob)
                        if d3:
                            entry["published_raw"] = "%s-%02d-%02d" % (
                                d3.group(1), int(d3.group(2)), int(d3.group(3)))
                if detail_summary_re and not entry.get("summary"):
                    sm = re.search(detail_summary_re, dtext, re.S | re.I)
                    if sm:
                        entry["summary"] = clean_text(sm.group(1), 600)
            except Exception:  # noqa: BLE001
                pass
            return entry

        with cf.ThreadPoolExecutor(max_workers=5) as ex:
            list(ex.map(enrich, targets))
    max_age_days = int(feed.get("max_age_days") or 0)
    now = now_utc()
    if max_age_days:
        kept = []
        cutoff = iso(now - timedelta(days=max_age_days))
        for e in entries:
            dt = parse_datetime(e.get("published_raw"), now=now)
            if dt and dt >= cutoff:
                kept.append(e)
        entries = kept
    if detail_date_re and feed.get("require_date", True):
        entries = [e for e in entries if parse_datetime(e.get("published_raw"), now=now)]
    return entries


def fetch_one(feed: dict[str, Any], settings: dict[str, Any]) -> dict[str, Any]:
    """Fetch + parse a single feed. Never raises; returns a result dict."""
    t0 = time.time()
    kind = (feed.get("kind") or "rss").lower()
    try:
        if kind == "html":
            raw_items = _fetch_html_entries(feed, settings)
            return {"ok": True, "status": 200, "raw_items": raw_items, "etag": None,
                    "last_modified": None, "seconds": round(time.time() - t0, 2)}
        etag = feed.get("_etag") or None
        last_mod = feed.get("_last_modified") or None
        status, headers, raw = fetch_url(feed, feed["url"], settings, etag=etag, last_modified=last_mod)
        raw_items = parse_feed_bytes(raw, headers.get("Content-Type", "") if headers else "")
        new_etag = headers.get("ETag") if headers else None
        new_lm = headers.get("Last-Modified") if headers else None
        return {"ok": True, "status": status, "raw_items": raw_items, "etag": new_etag,
                "last_modified": new_lm, "seconds": round(time.time() - t0, 2)}
    except NotModified:
        return {"ok": True, "status": 304, "raw_items": [], "not_modified": True, "etag": None,
                "last_modified": None, "seconds": round(time.time() - t0, 2)}
    except FetchError as e:
        return {"ok": False, "status": e.status, "error": str(e)[:200], "raw_items": [],
                "seconds": round(time.time() - t0, 2)}
    except Exception as e:  # noqa: BLE001
        LOG.warning("fetch %s failed: %s", feed.get("id"), str(e)[:200])
        return {"ok": False, "status": 0, "error": f"{type(e).__name__}: {str(e)[:160]}",
                "raw_items": [], "seconds": round(time.time() - t0, 2)}


def normalize_item(raw: dict[str, Any], feed: dict[str, Any], classifier, fetched_at: str | None = None) -> dict[str, Any] | None:
    fetched_at = fetched_at or now_iso()
    title = clean_text(raw.get("title"), 500)
    if not title or len(title) < 2:
        return None
    canon = canonical_url(raw.get("url"))
    if not canon:
        return None
    exclude = feed.get("exclude_title")
    if exclude:
        try:
            if re.search(exclude, title, re.I):
                return None
        except re.error:
            pass
    summary = clean_text(raw.get("summary"), 700)
    if summary and summary.casefold() == title.casefold():
        summary = ""
    published = parse_datetime(raw.get("published_raw")) or fetched_at
    cls = classifier.classify(title, summary, feed)
    image = str(raw.get("image_url") or "").strip()
    if image and not image.startswith(("http://", "https://")):
        image = ""
    return {
        "id": article_id(canon, title, feed.get("id", "")),
        "title": title,
        "summary": summary,
        "url": canon,
        "canonical_url": canon,
        "image_url": image,
        "feed_id": feed.get("id", ""),
        "feed_name": feed.get("name") or feed.get("id") or "",
        "publisher": feed.get("publisher") or "",
        "desk": cls["desk"],
        "topics": cls["topics"],
        "content_type": cls["content_type"],
        "language": feed.get("language") or "en",
        "country": feed.get("country") or "",
        "region": resolve_region(feed.get("country"), feed.get("region")),
        "entities": cls["entities"],
        "published_at": published,
        "fetched_at": fetched_at,
        "filtered": cls["filtered"],
    }


def due_feeds(feeds: list[dict[str, Any]], health: dict[str, dict], force: bool, now) -> list[dict[str, Any]]:
    due = []
    for f in feeds:
        if not f.get("enabled", True):
            continue
        row = health.get(f.get("id"), {})
        last_fetch = parse_dt_safe(row.get("last_fetch_at"))
        if force:
            if last_fetch and (now - last_fetch).total_seconds() < 45:
                continue
            due.append(f)
            continue
        if not last_fetch:
            due.append(f)
            continue
        interval = max(5, int(f.get("refresh_minutes") or 60)) * 60
        backoff = 1 + min(int(row.get("fail_count") or 0), 4)
        if (now - last_fetch).total_seconds() >= interval * backoff:
            due.append(f)
    return due


def parse_dt_safe(value: str | None):
    if not value:
        return None
    from textutil import parse_iso
    return parse_iso(value)


def run_cycle(
    db_path: Path | str | None = None,
    config_dir: Path | str | None = None,
    force: bool = False,
    now=None,
    fetcher: Callable[[dict[str, Any], dict[str, Any]], dict[str, Any]] | None = None,
    on_progress: Callable[[dict[str, Any]], None] | None = None,
    only_feeds: list[str] | None = None,
) -> dict[str, Any]:
    started = time.time()
    now = now or now_utc()
    settings = load_settings(config_dir)
    catalog = load_feeds(config_dir)
    # sync_feeds disables missing IDs. Restrict the network batch only.
    feeds = catalog
    if only_feeds is not None:
        want = set(only_feeds)
        feeds = [f for f in catalog if f.get("id") in want]
    conn = connect(db_path)
    init_db(conn)
    sync_feeds(conn, catalog)
    health_rows = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM feeds").fetchall()}
    due = due_feeds(feeds, health_rows, force, now)
    summary: dict[str, Any] = {
        "started_at": iso(now), "finished_at": iso(now), "feeds_total": len(feeds),
        "feeds_due": len(due), "ok": 0, "failed": 0, "not_modified": 0,
        "new_items": 0, "fetched_items": 0, "errors": [], "duration_sec": 0.0,
    }
    if not due:
        summary["finished_at"] = now_iso()
        summary["duration_sec"] = round(time.time() - started, 2)
        conn.close()
        return summary
    classifier = get_classifier(config_dir)
    fetcher = fetcher or fetch_one
    fetched_at = now_iso()
    processed = 0
    max_workers = max(1, int(settings.get("fetch_workers", 6)))
    with cf.ThreadPoolExecutor(max_workers=max_workers) as ex:
        future_map = {}
        for f in due:
            row = health_rows.get(f["id"], {})
            fcopy = dict(f)
            fcopy["_etag"] = row.get("etag")
            fcopy["_last_modified"] = row.get("last_modified")
            future_map[ex.submit(fetcher, fcopy, settings)] = f
        for fut in cf.as_completed(future_map):
            f = future_map[fut]
            fid = f["id"]
            try:
                res = fut.result()
            except Exception as e:  # noqa: BLE001
                res = {"ok": False, "status": 0, "error": f"{type(e).__name__}: {str(e)[:150]}", "raw_items": []}
            processed += 1
            prev_fail = int(health_rows.get(fid, {}).get("fail_count") or 0)
            if res.get("ok"):
                raw_items = res.get("raw_items") or []
                fetched = 0
                new = 0
                if not res.get("not_modified"):
                    normalized = []
                    for raw in raw_items:
                        item = normalize_item(raw, f, classifier, fetched_at)
                        if item:
                            normalized.append(item)
                    normalized.sort(key=lambda a: a["published_at"], reverse=True)
                    max_items = max(1, int(f.get("max_items") or 20))
                    normalized = normalized[:max_items]
                    fetched = len(normalized)
                    new = upsert_articles(conn, normalized)
                conn.execute(
                    """
                    UPDATE feeds SET last_fetch_at=?, last_success_at=?, last_status=?, last_error='',
                        fail_count=0, etag=COALESCE(?, etag), last_modified=COALESCE(?, last_modified),
                        total_items=total_items+?, updated_at=? WHERE id=?
                    """,
                    (fetched_at, fetched_at, int(res.get("status") or 200), res.get("etag"),
                     res.get("last_modified"), new, fetched_at, fid),
                )
                conn.commit()
                summary["ok"] += 1
                summary["new_items"] += new
                summary["fetched_items"] += fetched
                if res.get("not_modified"):
                    summary["not_modified"] += 1
            else:
                err = str(res.get("error") or "error")[:300]
                conn.execute(
                    "UPDATE feeds SET last_fetch_at=?, last_status=?, last_error=?, fail_count=?, updated_at=? WHERE id=?",
                    (fetched_at, int(res.get("status") or 0), err, prev_fail + 1, fetched_at, fid),
                )
                conn.commit()
                summary["failed"] += 1
                summary["errors"].append({"id": fid, "error": err})
                LOG.info("feed failed %s: %s", fid, err)
            if on_progress:
                try:
                    on_progress({
                        "processed": processed, "total": len(due), "current": fid,
                        "ok": summary["ok"], "failed": summary["failed"], "new_items": summary["new_items"],
                    })
                except Exception:  # noqa: BLE001
                    pass
    try:
        cstats = assign_clusters(conn, days=14, now=now, stopwords=classifier.stopwords)
        summary["clusters"] = cstats
        summary["finished_at"] = now_iso()
        summary["duration_sec"] = round(time.time() - started, 2)
        meta_set(conn, "last_ingest", summary)
        conn.execute(
            "INSERT INTO ingest_runs(started_at, finished_at, ok, failed, new_items, total_items, note) VALUES (?,?,?,?,?,?,?)",
            (summary["started_at"], summary["finished_at"], summary["ok"], summary["failed"],
             summary["new_items"], summary["fetched_items"], json.dumps({"clusters": cstats}, ensure_ascii=False)),
        )
        conn.commit()
    except Exception as e:  # noqa: BLE001
        LOG.exception("post-ingest step failed: %s", e)
        summary["post_error"] = str(e)[:200]
    conn.close()
    return summary


def run_cycle_for_state(state, force: bool = False) -> dict[str, Any]:
    if not state.ingest_lock.acquire(blocking=False):
        return {"started": False, "reason": "already_running"}
    try:
        with state.status_lock:
            state.status.update({
                "running": True, "force": bool(force), "started_at": now_iso(),
                "processed": 0, "total": 0, "current": "", "new_items": 0, "ok": 0, "failed": 0,
                "last_error": "",
            })

        def on_progress(p: dict[str, Any]) -> None:
            with state.status_lock:
                state.status.update(p)

        try:
            summary = run_cycle(state.db_path, state.config_dir, force=force, on_progress=on_progress)
            with state.status_lock:
                state.status.update({
                    "running": False, "finished_at": now_iso(),
                    "last_summary": summary, "total": summary.get("feeds_due", 0),
                    "processed": summary.get("feeds_due", 0),
                })
            return summary
        except Exception as e:  # noqa: BLE001
            LOG.exception("ingest cycle failed: %s", e)
            with state.status_lock:
                state.status.update({"running": False, "finished_at": now_iso(), "last_error": str(e)[:300]})
            return {"started": False, "error": str(e)[:300]}
    finally:
        state.ingest_lock.release()


def scheduler_loop(state) -> None:
    """Runs one cycle immediately, then every fetch_interval_minutes."""
    while not state.stop.is_set():
        if not getattr(state, "no_fetch", False):
            try:
                run_cycle_for_state(state, force=False)
            except Exception as e:  # noqa: BLE001
                LOG.exception("scheduler cycle error: %s", e)
        try:
            interval = float(load_settings(state.config_dir).get("fetch_interval_minutes", 15))
        except Exception:
            interval = 15.0
        if state.stop.wait(max(60.0, interval * 60.0)):
            break
