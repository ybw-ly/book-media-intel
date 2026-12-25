# -*- coding: utf-8 -*-
"""Deterministic, explainable classification: topics, desk, content type, entities."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config"
CJK_CHAR = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
FEED_PRIOR = 3.2


def _kw_to_regex(keyword: str) -> re.Pattern:
    kw = " ".join(str(keyword).strip().split())
    if CJK_CHAR.search(kw) or any(ord(c) > 127 for c in kw):
        return re.compile(re.escape(kw), re.IGNORECASE)
    tokens = kw.split(" ")
    parts = []
    for token in tokens:
        star = token.endswith("*")
        stem = token[:-1] if star else token
        piece = re.escape(stem)
        if star:
            piece += r"[a-z0-9]*"
        parts.append(piece)
    body = r"\s+".join(parts)
    return re.compile(r"(?<![a-z0-9])" + body + r"(?![a-z0-9])", re.IGNORECASE)


def _split_patterns(keywords: list[str]) -> tuple[list[re.Pattern], list[re.Pattern]]:
    all_p: list[re.Pattern] = []
    no_cjk: list[re.Pattern] = []
    for k in keywords:
        p = _kw_to_regex(k)
        all_p.append(p)
        if not CJK_CHAR.search(str(k)):
            no_cjk.append(p)
    return all_p, no_cjk


class Classifier:
    def __init__(self, config_dir: Path | str | None = None):
        cfg = Path(config_dir or DEFAULT_CONFIG)
        self.lexicon = json.loads((cfg / "lexicon.json").read_text(encoding="utf-8"))
        ent = json.loads((cfg / "entities.json").read_text(encoding="utf-8"))
        self.desk_ids = [d["id"] for d in self.lexicon["desks"]]
        self.desk_labels = {d["id"]: d["label"] for d in self.lexicon["desks"]}
        self.topic_labels = {t["id"]: t["label"] for t in self.lexicon["topics"]}
        self.type_labels = {t["id"]: t["label"] for t in self.lexicon["content_types"]}
        self.desk_topics = self.lexicon.get("desk_topics", {})
        self.stopwords = set(w.casefold() for w in self.lexicon.get("stopwords", []))
        self.default_topic = {
            "publishing": "publishing", "books": "books", "screen": "series", "dtp": "dtp",
        }
        self.topic_all: dict[str, list[re.Pattern]] = {}
        self.topic_no_cjk: dict[str, list[re.Pattern]] = {}
        for topic in self.lexicon["topics"]:
            all_p, no_cjk = _split_patterns(topic.get("keywords", []))
            self.topic_all[topic["id"]] = all_p
            self.topic_no_cjk[topic["id"]] = no_cjk
        self.type_all: dict[str, list[re.Pattern]] = {}
        self.type_no_cjk: dict[str, list[re.Pattern]] = {}
        for ctype, kws in self.lexicon.get("content_type_keywords", {}).items():
            all_p, no_cjk = _split_patterns(kws)
            self.type_all[ctype] = all_p
            self.type_no_cjk[ctype] = no_cjk
        self.entities: list[dict[str, Any]] = []
        self._alias_patterns: list[tuple[re.Pattern, str]] = []
        seen: set[str] = set()
        for entity in ent.get("entities", []):
            name = entity.get("name")
            if not name or name in seen:
                continue
            seen.add(name)
            self.entities.append(entity)
            for alias in set([name] + list(entity.get("aliases", []))):
                alias = str(alias).strip()
                if not alias:
                    continue
                if any(ord(c) > 127 for c in alias):
                    pat = re.compile(re.escape(alias), re.IGNORECASE)
                else:
                    pat = re.compile(
                        r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", re.IGNORECASE
                    )
                self._alias_patterns.append((pat, name))
        self.entity_types = ent.get("types", {})

    @staticmethod
    def _hits(text: str, patterns: list[re.Pattern]) -> int:
        if not text or not patterns:
            return 0
        return sum(1 for p in patterns if p.search(text))

    def match_entities(self, text: str, limit: int = 12) -> list[str]:
        if not text:
            return []
        found: list[str] = []
        seen: set[str] = set()
        for pat, name in self._alias_patterns:
            if name in seen:
                continue
            if pat.search(text):
                seen.add(name)
                found.append(name)
                if len(found) >= limit:
                    break
        return found

    def classify(self, title: str, summary: str, feed: dict[str, Any]) -> dict[str, Any]:
        title = title or ""
        summary = summary or ""
        lang = str(feed.get("language") or "").lower()
        allow_cjk = (not lang) or lang.startswith("zh")
        topic_patterns = self.topic_all if allow_cjk else self.topic_no_cjk
        type_patterns = self.type_all if allow_cjk else self.type_no_cjk

        topic_scores: dict[str, float] = {}
        raw_hits: dict[str, int] = {}
        for topic in self.lexicon["topics"]:
            tid = topic["id"]
            patterns = topic_patterns[tid]
            th = self._hits(title, patterns)
            sh = self._hits(summary, patterns)
            raw = th + sh
            if raw:
                raw_hits[tid] = raw
                topic_scores[tid] = th * 3.0 + sh * 1.0

        order = {t["id"]: i for i, t in enumerate(self.lexicon["topics"])}
        sorted_topics = sorted(topic_scores.items(), key=lambda kv: (-kv[1], order[kv[0]]))
        topics = [tid for tid, _ in sorted_topics[:6]]

        feed_desk = feed.get("desk") if feed.get("desk") in self.desk_ids else "publishing"
        desk_scores: dict[str, float] = {}
        for desk in self.desk_ids:
            prior = FEED_PRIOR if desk == feed_desk else 0.0
            score = prior
            for tid, weight in self.desk_topics.get(desk, {}).items():
                score += topic_scores.get(tid, 0.0) * float(weight)
            desk_scores[desk] = score
        best_desk = feed_desk
        best_score = -1.0
        for desk in self.desk_ids:
            # strict > keeps the feed desk on ties (predictable defaults)
            if desk_scores[desk] > best_score + 1e-9:
                best_score = desk_scores[desk]
                best_desk = desk
        if not topic_scores:
            best_desk = feed_desk
            topics = [self.default_topic.get(feed_desk, "publishing")]

        filtered = False
        if feed.get("gate"):
            # broad feeds only keep items that match their own desk's topic set
            gate_topics = set(self.desk_topics.get(feed_desk, {}).keys())
            if not any(t in raw_hits for t in gate_topics) or best_desk != feed_desk:
                filtered = True

        ctype_scores: dict[str, float] = {}
        for ctype, patterns in type_patterns.items():
            th = self._hits(title, patterns)
            sh = self._hits(summary, patterns)
            if th or sh:
                ctype_scores[ctype] = th * 3.0 + sh * 1.0
        content_type = "news"
        if ctype_scores:
            best_ct_type = max(ctype_scores.items(), key=lambda kv: kv[1])
            if best_ct_type[1] > 0:
                content_type = best_ct_type[0]

        entities = self.match_entities(f"{title} {summary}")
        return {
            "topics": topics,
            "desk": best_desk,
            "content_type": content_type,
            "entities": entities,
            "filtered": filtered,
            "topic_scores": {k: round(v, 2) for k, v in sorted_topics},
            "desk_scores": {k: round(v, 2) for k, v in desk_scores.items()},
        }


_default_classifier: Classifier | None = None


def get_classifier(config_dir: Path | str | None = None) -> Classifier:
    global _default_classifier
    if config_dir is None:
        if _default_classifier is None:
            _default_classifier = Classifier()
        return _default_classifier
    return Classifier(config_dir)
