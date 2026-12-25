# -*- coding: utf-8 -*-
"""Text, date, URL helpers shared by ingestion, storage and clustering."""
from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id",
    "fbclid", "gclid", "dclid", "msclkid", "mc_cid", "mc_eid", "igshid", "mkt_tok",
    "cmpid", "campaign", "campaign_id", "spm", "from", "ref", "referrer", "source",
    "output", "outputtype", "share", "share_token", "smid", "partner", "via",
}
DATE_RE = re.compile(r"(\d{4})[-/年.](\d{1,2})[-/月.](\d{1,2})")
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None = None) -> str:
    dt = dt or now_utc()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_iso() -> str:
    return iso(now_utc())


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def parse_datetime(value, now: datetime | None = None) -> str | None:
    """Parse RSS/Atom/ISO/Chinese dates into canonical UTC ISO string.

    Returns None for missing, unparseable, implausibly old (< 2000) or future
    (> 2 days) values. Callers fall back to fetched_at.
    """
    if not value:
        return None
    now = now or now_utc()
    text = " ".join(str(value).split())
    if not text:
        return None
    dt: datetime | None = None
    # RFC 822/2822 (RSS pubDate)
    if re.search(r"[A-Za-z]{3},?\s+\d{1,2}\s+[A-Za-z]{3}\s+\d{4}", text):
        try:
            dt = parsedate_to_datetime(text)
        except Exception:
            dt = None
    if dt is None:
        cleaned = text.replace("Z", "+00:00") if text.endswith("Z") else text
        cleaned = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", cleaned)
        try:
            dt = datetime.fromisoformat(cleaned)
        except Exception:
            dt = None
    if dt is None:
        m = DATE_RE.search(text)
        if m:
            try:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                hour = minute = second = 0
                tm = re.search(r"[ T](\d{1,2}):(\d{2})(?::(\d{2}))?", text[m.end():])
                if tm:
                    hour, minute = int(tm.group(1)), int(tm.group(2))
                    second = int(tm.group(3) or 0)
                if hour > 23 or minute > 59 or second > 59:
                    hour = minute = second = 0
                dt = datetime(y, mo, d, hour, minute, second)
            except Exception:
                dt = None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    dt = dt.astimezone(timezone.utc)
    if dt.year < 2000 or dt > now + timedelta(days=2):
        return None
    return iso(dt)


def strip_html(text) -> str:
    if text is None:
        return ""
    s = str(text)
    s = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", s, flags=re.S)
    s = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</h\d>", " ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ").replace("\u3000", " ")
    return re.sub(r"\s+", " ", s).strip()


def clean_text(text, limit: int | None = None) -> str:
    s = strip_html(text)
    if limit and len(s) > limit:
        return s[: max(0, limit - 1)].rstrip() + "…"
    return s


def truncate(text: str, limit: int) -> str:
    s = " ".join(str(text or "").split())
    if len(s) <= limit:
        return s
    return s[: max(0, limit - 1)].rstrip() + "…"


def canonical_url(url: str | None) -> str:
    if not url:
        return ""
    raw = html.unescape(str(url)).strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except Exception:
        return ""
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return ""
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    if netloc.endswith(":80") and scheme == "http":
        netloc = netloc[:-3]
    if netloc.endswith(":443") and scheme == "https":
        netloc = netloc[:-4]
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if len(path) > 1 and path.endswith("/"):
        path = path.rstrip("/")
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")]
    query.sort()
    return urlunsplit((scheme, netloc, path, urlencode(query), ""))


def article_id(canonical: str, title: str = "", feed_id: str = "") -> str:
    base = canonical or f"{feed_id}|{title.casefold().strip()}"
    return hashlib.sha1(base.encode("utf-8", errors="replace")).hexdigest()[:20]


def title_tokens(title: str, stopwords: set[str] | None = None) -> set[str]:
    stopwords = stopwords or set()
    text = str(title or "").casefold()
    out: set[str] = set()
    for run in re.findall(r"[a-z0-9]+|[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+", text):
        if re.fullmatch(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+", run):
            if len(run) == 1:
                if run not in stopwords:
                    out.add(run)
            else:
                for i in range(len(run) - 1):
                    bg = run[i:i + 2]
                    if bg not in stopwords:
                        out.add(bg)
            if 2 <= len(run) <= 6:
                out.add(run)
        else:
            if len(run) < 2 or run in stopwords:
                continue
            if run.isdigit() and len(run) == 1:
                continue
            out.add(run)
    return out


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if not inter:
        return 0.0
    return inter / float(len(a) + len(b) - inter)


def has_cjk(text: str, threshold: float = 0.2) -> bool:
    s = str(text or "")
    letters = [c for c in s if not c.isspace()]
    if not letters:
        return False
    return len(CJK_RE.findall(s)) / float(len(letters)) >= threshold


def time_ago_label(published_at: str, now: datetime | None = None) -> str:
    dt = parse_iso(published_at)
    if not dt:
        return ""
    now = now or now_utc()
    sec = max(0, int((now - dt).total_seconds()))
    if sec < 3600:
        return f"{max(1, sec // 60)} 分钟前"
    if sec < 86400:
        return f"{sec // 3600} 小时前"
    if sec < 86400 * 30:
        return f"{sec // 86400} 天前"
    return dt.strftime("%Y-%m-%d")
