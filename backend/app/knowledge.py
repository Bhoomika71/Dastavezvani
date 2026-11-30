"""Legal knowledge base + BM25 retrieval.

The KB (data/legal_kb.json) holds EXACT excerpts that YOU copy from official sources.
We never write legal text ourselves. An entry is used only when status == "ready".
If nothing matches well enough, search() returns [] and the UI says "Pakki jankari nahi mili."
"""
import json
import re
from pathlib import Path
from typing import Optional

from rank_bm25 import BM25Okapi

from .config import settings

_STOP = {"a", "an", "the", "of", "to", "in", "on", "for", "and", "or", "is", "was", "are",
         "be", "by", "with", "as", "at", "it", "this", "that", "from", "not", "no", "has",
         "have", "had", "who", "which", "any", "may", "shall", "such", "under", "than"}

# Plain-English words that help match each grievance type to the right provisions.
TYPE_TERMS = {
    "defective_product": "defect defective goods faulty product replace refund",
    "refund_not_received": "refund money return unfair trade practice",
    "deficient_service": "deficiency service fault shortcoming",
    "billing_overcharge": "overcharge price excess bill unfair trade practice",
    "insurance_claim": "insurance service deficiency claim",
    "other": "",
}


def stem(w: str) -> str:
    """Very light stemmer: defective -> defect, refunded -> refund."""
    if len(w) > 5:
        for suf in ("ively", "ation", "ness", "ing", "ive", "ed", "es", "ly", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                return w[: -len(suf)]
    elif len(w) > 3 and w.endswith("s"):
        return w[:-1]
    return w


def tokenize(text: str) -> list:
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP]


def _is_ready(e: dict) -> bool:
    text = (e.get("text") or "").strip()
    return e.get("status") == "ready" and bool(text) and not text.upper().startswith("TODO")


class KnowledgeBase:
    def __init__(self, entries: list):
        ready = [e for e in entries if _is_ready(e)]
        # role "procedure" = how/where/when to file. Shown only when a substantive match exists.
        self.procedure = [e for e in ready if e.get("role") == "procedure"]
        self.entries = [e for e in ready if e.get("role") != "procedure"]
        docs = [tokenize(f"{e.get('title', '')} {e.get('title', '')} {e.get('tags', '')} {e['text']}")
                for e in self.entries]
        self.bm25 = BM25Okapi(docs) if docs else None

    def __len__(self):
        return len(self.entries)

    def search(self, query: str, k: Optional[int] = None,
               min_score: Optional[float] = None, rel_cutoff: float = 0.4) -> list:
        """Top matching entries. Returns [] if nothing is relevant enough."""
        if not self.bm25:
            return []
        k = k or settings.kb_top_k
        min_score = settings.kb_min_score if min_score is None else min_score
        q = tokenize(query)
        if not q:
            return []
        scores = self.bm25.get_scores(q)
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        if not order or scores[order[0]] < min_score:
            return []
        top = scores[order[0]]
        hits = []
        for i in order[:k]:
            if scores[i] >= min_score and scores[i] >= rel_cutoff * top:
                e = self.entries[i]
                hits.append(_hit(e, round(float(scores[i]), 3)))
        return hits

    def procedure_for(self, hits: list) -> list:
        """Filing-procedure entries (where to file, time limit). Empty if nothing matched."""
        return [_hit(e, 0.0) for e in self.procedure] if hits else []


def _hit(e: dict, score: float) -> dict:
    return {"id": e["id"], "source": e["source"], "section": e.get("section", ""),
            "title": e.get("title", ""), "url": e.get("url", ""), "text": e["text"], "score": score}


def build_query(data: dict) -> str:
    parts = [TYPE_TERMS.get(data.get("grievance_type") or "", ""),
             data.get("product_or_service") or "", data.get("issue_description") or "",
             data.get("relief_sought") or ""]
    return " ".join(p for p in parts if p)


def load_kb(path: Optional[Path] = None) -> KnowledgeBase:
    path = Path(path or settings.kb_path)
    if not path.exists():
        return KnowledgeBase([])
    return KnowledgeBase(json.loads(path.read_text(encoding="utf-8")))


_kb: Optional[KnowledgeBase] = None


def get_kb(reload: bool = False) -> KnowledgeBase:
    global _kb
    if _kb is None or reload:
        _kb = load_kb()
    return _kb


def search_for(data: dict, kb: Optional[KnowledgeBase] = None) -> tuple:
    """Retrieve (provisions, procedure entries) for a filled complaint."""
    kb = kb or get_kb()
    hits = kb.search(build_query(data))
    return hits, kb.procedure_for(hits)


def cite(hit: dict) -> str:
    return f"{hit['source']}, Section {hit['section']}" if hit.get("section") else hit["source"]
