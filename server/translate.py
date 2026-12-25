# -*- coding: utf-8 -*-
"""On-demand text translation with SQLite cache.

2026-12-20 起全部只走本机 Ollama（127.0.0.1:11434，qwen3:14b，think=false），
不再调用 Google / MyMemory 等外网接口；已有 SQLite 翻译缓存继续复用。
"""
from __future__ import annotations

import gzip
import hashlib
import json
import logging
import os
import re
import urllib.parse
import urllib.request
import zlib
from typing import Any

from textutil import clean_text, has_cjk, now_iso

LOG = logging.getLogger("translate")
KANA_OR_HANGUL = re.compile(r"[\u3040-\u30ff\u31f0-\u31ff\uac00-\ud7af\u1100-\u11ff]")
KANA = re.compile(r"[\u3040-\u30ff\u31f0-\u31ff]")
HANGUL = re.compile(r"[\uac00-\ud7af\u1100-\u11ff]")


def _norm_source(source: str | None, text: str) -> str:
    src = (source or "").strip()
    mapping = {"zh": "zh-CN", "zh-hant": "zh-TW", "zh-tw": "zh-TW", "zh-cn": "zh-CN", "pt": "pt-BR"}
    if src:
        low = src.lower()
        if low in mapping:
            return mapping[low]
        return low.split("-")[0] if low.startswith("en-") else low
    if KANA.search(text):
        return "ja"
    if HANGUL.search(text):
        return "ko"
    if has_cjk(text, 0.35):
        return "zh-CN"
    return "en"


def _decode_body(raw: bytes, encoding: str = "") -> str:
    enc = (encoding or "").lower()
    if raw[:2] == b"\x1f\x8b" or "gzip" in enc:
        try:
            raw = gzip.decompress(raw)
        except Exception:
            pass
    elif "deflate" in enc:
        try:
            raw = zlib.decompress(raw)
        except Exception:
            try:
                raw = zlib.decompress(raw, -zlib.MAX_WBITS)
            except Exception:
                pass
    return raw.decode("utf-8", errors="replace")


class Translator:
    def __init__(self, conn, settings: dict[str, Any], target: str | None = None):
        self.conn = conn
        self.settings = settings or {}
        tr = self.settings.get("translation", {})
        self.target = target or tr.get("target", "zh-CN")
        self.timeout = float(tr.get("timeout_seconds", 12))
        self.ollama_url = os.environ.get("OLLAMA_URL", str(tr.get("ollama_url") or "http://127.0.0.1:11434")).rstrip("/")
        self.ollama_model = os.environ.get("OLLAMA_MODEL") or str(tr.get("ollama_model") or "qwen3:14b")
        self.ollama_timeout = float(tr.get("ollama_timeout", 90))
        self.enabled = bool(tr.get("enabled", True))
        self.proxy = self.settings.get("proxy") or ""
        self.ua = self.settings.get("user_agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36")

    def _http(self, url: str, timeout: float, use_proxy: bool = True) -> str:
        proxy = self.proxy if use_proxy else ""
        handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy} if proxy else {})
        opener = urllib.request.build_opener(handler)
        headers = {"User-Agent": self.ua, "Accept": "application/json, text/plain, */*",
                   "Accept-Encoding": "gzip, deflate"}
        req = urllib.request.Request(url, headers=headers)
        with opener.open(req, timeout=timeout) as r:
            raw = r.read(2_000_000)
            return _decode_body(raw, r.headers.get("Content-Encoding", ""))

    def _google(self, text: str, target: str) -> str:
        url = ("https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl="
               + urllib.parse.quote(target) + "&dt=t&q=" + urllib.parse.quote(text))
        raw = self._http(url, timeout=min(4.5, self.timeout), use_proxy=True)
        data = json.loads(raw)
        segments = data[0] if data and isinstance(data, list) else []
        out = "".join(seg[0] for seg in segments if isinstance(seg, list) and seg and isinstance(seg[0], str))
        return out.strip()

    def _mymemory(self, text: str, target: str, source: str) -> str:
        pair = f"{source}|{target}"
        url = ("https://api.mymemory.translated.net/get?langpair=" + urllib.parse.quote(pair)
               + "&q=" + urllib.parse.quote(text))
        raw = self._http(url, timeout=min(8.0, self.timeout), use_proxy=True)
        data = json.loads(raw)
        return str((data.get("responseData") or {}).get("translatedText") or "").strip()

    def _ollama(self, text: str, target: str) -> str:
        """本机 Ollama 翻译（唯一提供方）；只走回环，不走代理。"""
        if not str(target).lower().startswith("zh"):
            return ""
        prompt = ("把下面文本翻译成简体中文，保留人名、书名、机构名等专有名词的通行译名，"
                  "只输出译文，不要解释、不要加引号：\n" + text[:1000])
        payload = json.dumps({
            "model": self.ollama_model, "prompt": prompt, "stream": False,
            "think": False, "keep_alive": "5m",
            "options": {"temperature": 0.1, "num_predict": 480},
        }, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.ollama_url + "/api/generate", data=payload,
                                     headers={"Content-Type": "application/json", "Accept": "application/json"})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=max(60.0, float(self.ollama_timeout))) as r:
            data = json.loads(r.read().decode("utf-8", "replace"))
        out = str(data.get("response") or "").strip()
        out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
        return out.strip('"').strip()

    def translate(self, text: str, target: str | None = None, source: str | None = None) -> dict[str, Any]:
        target = (target or self.target).strip() or "zh-CN"
        source_clean = clean_text(text, 1000)
        if not source_clean:
            return {"translated": "", "provider": "empty", "cached": False}
        src = _norm_source(source, source_clean)
        # Already Chinese and target is Chinese: nothing to do.
        if target.lower().startswith("zh") and src.startswith("zh"):
            return {"translated": source_clean, "provider": "source-cjk", "cached": True}
        if not self.enabled:
            return {"translated": "", "provider": "disabled", "cached": False}
        key = hashlib.sha1((target + "|" + source_clean).encode("utf-8")).hexdigest()
        row = self.conn.execute(
            "SELECT translated, provider FROM translations WHERE cache_key = ?", (key,)
        ).fetchone()
        if row and row["translated"]:
            return {"translated": row["translated"], "provider": row["provider"], "cached": True}
        translated = ""
        provider = ""
        try:
            translated = self._ollama(source_clean, target)
            provider = f"ollama:{self.ollama_model}"
        except Exception as exc:  # noqa: BLE001
            LOG.warning("ollama translate failed: %s", str(exc)[:100])
        if not translated:
            return {"translated": "", "provider": "failed", "cached": False}
        try:
            self.conn.execute(
                "INSERT OR REPLACE INTO translations(cache_key, source_text, target, translated, provider, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (key, source_clean[:400], target, translated, provider, now_iso()),
            )
            self.conn.commit()
        except Exception as exc:  # noqa: BLE001
            LOG.warning("translation cache write failed: %s", str(exc)[:100])
        return {"translated": translated, "provider": provider, "cached": False}
