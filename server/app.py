#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""书影 · 出版物情报聚合站 — local HTTP server (standard library only)."""
from __future__ import annotations

import csv
import io
import json
import logging
import mimetypes
import os
import sys
import threading
import time
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import db as store  # noqa: E402
import ingest  # noqa: E402
import regions as region_cfg  # noqa: E402
from classify import get_classifier  # noqa: E402
from translate import Translator  # noqa: E402
from textutil import now_iso  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DEFAULT_CONFIG = ROOT / "config"
VERSION = "1.0.0"
LOG = logging.getLogger("app")
CSP = (
    "default-src 'self'; img-src 'self' data: https:; style-src 'self' 'unsafe-inline'; "
    "script-src 'self'; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'self'"
)


def _load_json_file(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


class AppState:
    def __init__(self, db_path=None, config_dir=None, web_dir=None, no_fetch=None,
                 start_scheduler=True, port=None, host=None):
        self.root = ROOT
        self.config_dir = Path(config_dir or DEFAULT_CONFIG)
        self.web_dir = Path(web_dir or WEB)
        self.db_path = Path(db_path or os.environ.get("PUB_DB") or ROOT / "data" / "pubintel.db")
        self.settings = ingest.load_settings(self.config_dir)
        if no_fetch is None:
            no_fetch = os.environ.get("PUB_NO_FETCH", "").lower() in ("1", "true", "yes", "on")
        self.no_fetch = bool(no_fetch)
        self.host = host or os.environ.get("HOST") or self.settings.get("host", "127.0.0.1")
        self.port = int(port or os.environ.get("PORT") or self.settings.get("port", 8792))
        self.ingest_lock = threading.Lock()
        self.status_lock = threading.Lock()
        self.stop = threading.Event()
        self.status = {
            "running": False, "started_at": "", "finished_at": "", "processed": 0, "total": 0,
            "current": "", "ok": 0, "failed": 0, "new_items": 0, "last_error": "",
            "last_summary": None, "no_fetch": self.no_fetch,
        }
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = store.connect(self.db_path)
        try:
            store.init_db(conn)
            store.sync_feeds(conn, ingest.load_feeds(self.config_dir))
            if not store.meta_get(conn, "first_started_at"):
                store.meta_set(conn, "first_started_at", now_iso())
                conn.commit()
        finally:
            conn.close()
        self._scheduler = None
        if start_scheduler and not self.no_fetch:
            self._scheduler = threading.Thread(target=ingest.scheduler_loop, args=(self,),
                                               name="pub-ingest", daemon=True)
            self._scheduler.start()

    def status_snapshot(self) -> dict:
        with self.status_lock:
            snap = dict(self.status)
        return snap

    def request_refresh(self, force: bool = True) -> tuple[bool, str]:
        if self.no_fetch:
            return False, "fetch_disabled"
        with self.status_lock:
            if self.status.get("running"):
                return False, "already_running"
        t = threading.Thread(target=ingest.run_cycle_for_state, args=(self, force), name="pub-refresh", daemon=True)
        t.start()
        return True, "started"


def _b(value) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _as_float(value, default=0.0):
    try:
        if value in (None, ""):
            return default
        return float(value)
    except Exception:
        return default


def _as_int(value, default=0):
    try:
        if value in (None, ""):
            return default
        return int(float(value))
    except Exception:
        return default


def _filters_from_qs(qs: dict) -> dict:
    def first(*names):
        for n in names:
            if n in qs and qs[n]:
                return qs[n][0]
        return None

    return {
        "window_hours": _as_float(first("hours", "window"), 0.0) or None,
        "desk": first("desk") or None,
        "feed": first("source", "feed") or None,
        "lang": first("lang", "language") or None,
        "content_type": first("type", "content_type") or None,
        "topic": first("topic") or None,
        "region": first("region") or None,
        "intl": _b(first("intl")),
        "q": (first("q") or "").strip() or None,
        "include_filtered": _b(first("include_filtered")),
        "saved_only": _b(first("saved", "saved_only")),
        "watch_only": _b(first("watch", "watch_only")),
    }


class PubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "BookScreenIntel/" + VERSION

    @property
    def state(self) -> AppState:
        return self.server.state  # type: ignore[attr-defined]

    def log_message(self, fmt, *args):  # noqa: D401
        LOG.debug("%s - %s", self.address_string(), fmt % args)

    # ---------- response helpers ----------
    def _send_bytes(self, status: int, data: bytes, content_type: str, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", CSP)
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _send_json(self, obj, status: int = 200):
        data = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self._send_bytes(status, data, "application/json; charset=utf-8",
                         {"Cache-Control": "no-store"})

    def _send_error_json(self, status: int, message: str):
        self._send_json({"error": message, "status": status}, status=status)

    def _read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except Exception:
            length = 0
        if length <= 0:
            return {}
        if length > 200_000:
            raise ValueError("body_too_large")
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8", errors="replace"))
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}

    def _qs(self) -> dict:
        return parse_qs(urlsplit(self.path).query, keep_blank_values=True)

    # ---------- routing ----------
    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        try:
            path = urlsplit(self.path).path
            if path.startswith("/api/"):
                self._api_get(path)
            elif path.startswith("/api"):
                self._send_error_json(404, "not_found")
            else:
                self._serve_static(path)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            LOG.error("GET %s failed: %s\n%s", self.path, e, traceback.format_exc())
            try:
                if urlsplit(self.path).path.startswith("/api/"):
                    self._send_error_json(500, "internal_error")
                else:
                    self._send_bytes(500, b"Internal Server Error", "text/plain; charset=utf-8")
            except Exception:
                pass

    def do_POST(self):
        try:
            path = urlsplit(self.path).path
            self._api_post(path)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            LOG.error("POST %s failed: %s\n%s", self.path, e, traceback.format_exc())
            try:
                self._send_error_json(500, "internal_error")
            except Exception:
                pass

    def do_DELETE(self):
        try:
            path = urlsplit(self.path).path
            self._api_delete(path)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            LOG.error("DELETE %s failed: %s\n%s", self.path, e, traceback.format_exc())
            try:
                self._send_error_json(500, "internal_error")
            except Exception:
                pass

    # ---------- GET API ----------
    def _api_get(self, path: str):
        qs = self._qs()
        state = self.state
        if path == "/api/health":
            conn = store.connect(state.db_path)
            try:
                n = conn.execute("SELECT COUNT(*) AS n FROM articles").fetchone()["n"]
                feeds = conn.execute("SELECT COUNT(*) AS n FROM feeds WHERE enabled = 1").fetchone()["n"]
            finally:
                conn.close()
            self._send_json({"service": "bookscreen-intel", "ok": True, "version": VERSION, "articles": n, "feeds_enabled": feeds,
                             "time": now_iso(), "no_fetch": state.no_fetch})
            return
        if path == "/api/meta":
            clf = get_classifier(state.config_dir)
            langs = [{"id": k, "label": v} for k, v in clf.lexicon.get("languages", {}).items()]
            self._send_json({
                "version": VERSION,
                "desks": clf.lexicon["desks"],
                "topics": clf.lexicon["topics"] and [{"id": t["id"], "label": t["label"]} for t in clf.lexicon["topics"]],
                "content_types": clf.lexicon["content_types"],
                "languages": langs,
                "regions": region_cfg.regions_list(state.config_dir),
                "entity_types": clf.entity_types,
                "page_size": int(state.settings.get("page_size", 40)),
                "proxy_enabled": bool(state.settings.get("proxy")),
            })
            return
        if path == "/api/status":
            snap = state.status_snapshot()
            conn = store.connect(state.db_path)
            try:
                last = store.meta_get(conn, "last_ingest")
            finally:
                conn.close()
            self._send_json({"status": snap, "last_ingest": last, "time": now_iso()})
            return
        if path == "/api/stats":
            hours = _as_float((qs.get("hours") or ["24"])[0], 24.0)
            conn = store.connect(state.db_path)
            try:
                self._send_json(store.stats(conn, hours=hours))
            finally:
                conn.close()
            return
        if path == "/api/facets":
            hours = _as_float((qs.get("hours") or ["0"])[0], 0.0)
            region = (qs.get("region") or [None])[0] or None
            intl = _b((qs.get("intl") or [""])[0])
            conn = store.connect(state.db_path)
            try:
                self._send_json(store.facets(conn, window_hours=hours or None, region=region, intl=intl))
            finally:
                conn.close()
            return
        if path == "/api/trends":
            hours = _as_float((qs.get("hours") or ["168"])[0], 168.0)
            region = (qs.get("region") or [None])[0] or None
            intl = _b((qs.get("intl") or [""])[0])
            conn = store.connect(state.db_path)
            try:
                self._send_json(store.trends(conn, hours=hours, region=region, intl=intl))
            finally:
                conn.close()
            return
        if path == "/api/briefing":
            hours = _as_float((qs.get("hours") or ["24"])[0], 24.0)
            conn = store.connect(state.db_path)
            try:
                self._send_json(store.briefing(conn, hours=hours))
            finally:
                conn.close()
            return
        if path == "/api/sources":
            conn = store.connect(state.db_path)
            try:
                self._send_json(store.sources_health(conn))
            finally:
                conn.close()
            return
        if path == "/api/articles":
            f = _filters_from_qs(qs)
            conn = store.connect(state.db_path)
            try:
                res = store.query_articles(
                    conn, window_hours=f["window_hours"], desk=f["desk"], feed=f["feed"],
                    lang=f["lang"], content_type=f["content_type"], topic=f["topic"],
                    region=f["region"], intl=f["intl"], q=f["q"],
                    include_filtered=f["include_filtered"], saved_only=f["saved_only"],
                    watch_only=f["watch_only"], sort=(qs.get("sort") or [None])[0],
                    limit=_as_int((qs.get("limit") or [state.settings.get("page_size", 40)])[0], 40),
                    offset=_as_int((qs.get("offset") or [0])[0], 0),
                )
                self._send_json(res)
            finally:
                conn.close()
            return
        if path == "/api/chains":
            f = _filters_from_qs(qs)
            conn = store.connect(state.db_path)
            try:
                res = store.query_chains(
                    conn, window_hours=f["window_hours"], desk=f["desk"], feed=f["feed"],
                    lang=f["lang"], content_type=f["content_type"], topic=f["topic"],
                    region=f["region"], intl=f["intl"], q=f["q"],
                    include_filtered=f["include_filtered"], saved_only=f["saved_only"],
                    watch_only=f["watch_only"], sort=(qs.get("sort") or [None])[0],
                    limit=_as_int((qs.get("limit") or [30])[0], 30),
                    offset=_as_int((qs.get("offset") or [0])[0], 0),
                )
                self._send_json(res)
            finally:
                conn.close()
            return
        if path == "/api/watchlist":
            conn = store.connect(state.db_path)
            try:
                self._send_json({"terms": store.watch_terms(conn), "saved": store.saved_ids(conn)})
            finally:
                conn.close()
            return
        if path == "/api/article":
            aid = (qs.get("id") or [""])[0]
            conn = store.connect(state.db_path)
            try:
                item = store.get_article(conn, aid)
                if not item:
                    self._send_error_json(404, "article_not_found")
                    return
                self._send_json({"article": item})
            finally:
                conn.close()
            return
        if path == "/api/background":
            aid = (qs.get("id") or [""])[0]
            if not aid:
                self._send_error_json(400, "id_required")
                return
            conn = store.connect(state.db_path)
            try:
                item = store.get_article(conn, aid)
                if not item:
                    self._send_error_json(404, "article_not_found")
                    return
                import ollama_bg
                material = (
                    f"标题：{item.get('title') or ''}\n来源：{item.get('feed_name') or ''}\n"
                    f"语言：{item.get('language') or ''}\n发布时间：{item.get('published_at') or ''}\n"
                    f"摘要：{(item.get('summary') or '')[:1600]}"
                )
                res = ollama_bg.background_for(conn, "books:" + str(aid), material, kind="出版物情报")
                if res.get("ok"):
                    res["id"] = aid
                self._send_json(res, 200 if res.get("ok") else 503)
            finally:
                conn.close()
            return
        if path == "/api/export.csv":
            f = _filters_from_qs(qs)
            conn = store.connect(state.db_path)
            try:
                res = store.query_articles(
                    conn, window_hours=f["window_hours"], desk=f["desk"], feed=f["feed"],
                    lang=f["lang"], content_type=f["content_type"], topic=f["topic"],
                    region=f["region"], intl=f["intl"], q=f["q"],
                    include_filtered=f["include_filtered"], saved_only=f["saved_only"],
                    watch_only=f["watch_only"], sort=(qs.get("sort") or [None])[0],
                    limit=5000, offset=0,
                )
            finally:
                conn.close()
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["published_at", "desk", "content_type", "feed_name", "language",
                        "title", "summary", "topics", "entities", "url"])
            for it in res["items"]:
                w.writerow([it["published_at"], it["desk"], it["content_type"], it["feed_name"],
                            it["language"], it["title"], it["summary"],
                            "|".join(it["topic_labels"]), "|".join(it["entities"]), it["url"]])
            data = ("\ufeff" + buf.getvalue()).encode("utf-8")
            fname = "bookscreen-intel-" + datetime.now().strftime("%Y%m%d-%H%M") + ".csv"
            self._send_bytes(200, data, "text/csv; charset=utf-8", {
                "Content-Disposition": f'attachment; filename="{fname}"', "Cache-Control": "no-store",
            })
            return
        self._send_error_json(404, "not_found")

    # ---------- POST / DELETE API ----------
    def _api_post(self, path: str):
        state = self.state
        if path == "/api/refresh":
            ok, reason = state.request_refresh(force=True)
            self._send_json({"started": ok, "reason": reason, "status": state.status_snapshot()},
                            status=202 if ok else 200)
            return
        if path == "/api/watchlist":
            body = self._read_body()
            term = " ".join(str(body.get("term") or "").split())[:60]
            if not term:
                self._send_error_json(400, "empty_term")
                return
            conn = store.connect(state.db_path)
            try:
                store.add_watch_term(conn, term)
                terms = store.watch_terms(conn)
            finally:
                conn.close()
            self._send_json({"ok": True, "terms": terms})
            return
        if path == "/api/save":
            body = self._read_body()
            aid = str(body.get("id") or "").strip()
            if not aid:
                self._send_error_json(400, "missing_id")
                return
            conn = store.connect(state.db_path)
            try:
                if not conn.execute("SELECT 1 FROM articles WHERE id = ?", (aid,)).fetchone():
                    self._send_error_json(404, "article_not_found")
                    return
                store.save_article(conn, aid)
                saved = store.saved_ids(conn)
            finally:
                conn.close()
            self._send_json({"ok": True, "saved": saved})
            return
        if path == "/api/translate":
            body = self._read_body()
            text = str(body.get("text") or "")[:1500]
            target = str(body.get("target") or "zh-CN")[:20]
            source = str(body.get("source") or "")[:20]
            if not text.strip():
                self._send_error_json(400, "empty_text")
                return
            conn = store.connect(state.db_path)
            try:
                tr = Translator(conn, state.settings).translate(text, target, source)
            finally:
                conn.close()
            self._send_json(tr)
            return
        self._send_error_json(404, "not_found")

    def _api_delete(self, path: str):
        qs = self._qs()
        state = self.state
        if path == "/api/watchlist":
            term = (qs.get("term") or [""])[0]
            if not term:
                body = self._read_body()
                term = str(body.get("term") or "")
            conn = store.connect(state.db_path)
            try:
                store.remove_watch_term(conn, term)
                terms = store.watch_terms(conn)
            finally:
                conn.close()
            self._send_json({"ok": True, "terms": terms})
            return
        if path == "/api/save":
            aid = (qs.get("id") or [""])[0]
            if not aid:
                body = self._read_body()
                aid = str(body.get("id") or "")
            conn = store.connect(state.db_path)
            try:
                store.unsave_article(conn, aid)
                saved = store.saved_ids(conn)
            finally:
                conn.close()
            self._send_json({"ok": True, "saved": saved})
            return
        self._send_error_json(404, "not_found")

    # ---------- static ----------
    def _serve_static(self, path: str):
        web = self.state.web_dir.resolve()
        if path in ("/", "/index.html"):
            rel = "index.html"
        elif path in ("/briefing", "/briefing/", "/briefing.html"):
            rel = "briefing.html"
        elif path in ("/sources", "/sources/", "/sources.html"):
            rel = "sources.html"
        elif path in ("/world", "/world/", "/world.html"):
            rel = "world.html"
        else:
            rel = path.lstrip("/")
        target = (web / rel).resolve()
        try:
            target.relative_to(web)
        except ValueError:
            self._send_error_json(403, "forbidden")
            return
        if not target.is_file():
            self._send_bytes(404, b"Not Found", "text/plain; charset=utf-8")
            return
        ctype = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8" if "charset" not in ctype else ""
        data = target.read_bytes()
        extra = {"Cache-Control": "no-cache"}
        self._send_bytes(200, data, ctype, extra)


class PubHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler, state: AppState):
        super().__init__(addr, handler)
        self.state = state


def create_server(host: str | None = None, port: int | None = None, state: AppState | None = None) -> PubHTTPServer:
    state = state or AppState()
    bind_host = host or state.host
    bind_port = int(port if port is not None else state.port)
    srv = PubHTTPServer((bind_host, bind_port), PubHandler, state)
    state.port = srv.server_address[1]
    return srv


def setup_logging(log_path: Path | None = None) -> None:
    log_path = log_path or (ROOT / "data" / "server.log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if root.handlers:
        return
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    root.addHandler(fh)
    root.addHandler(sh)


def main() -> int:
    setup_logging()
    state = AppState()
    server = create_server(state=state)
    port = state.port
    LOG.info("书影 · 出版物情报站 v%s listening on http://%s:%s (db=%s)", VERSION, state.host, port, state.db_path)
    try:
        server.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        LOG.info("shutting down")
    finally:
        state.stop.set()
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
