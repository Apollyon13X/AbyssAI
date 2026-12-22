"""~/AbyssAI/src/index.py — BM25 over private PDFs. No FAISS."""
from __future__ import annotations

import json
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Dict, List, Tuple

from src.config import ABYSS_ROOT, DEFAULT_PDF_ROOT, INDEX_PATH, PDF_ROOT
from src.pdf_utils import pdf_to_text, split_chunks

STOP = {
    "a", "an", "the", "and", "or", "but", "if", "in", "on", "at", "to", "for",
    "of", "as", "is", "it", "by", "be", "are", "was", "were", "with", "from",
    "this", "that", "these", "those", "you", "your", "we", "our", "they",
}
TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> List[str]:
    return [t for t in TOKEN.findall(text.lower()) if len(t) > 1 and t not in STOP]


def index_path_for(pdf_root: str | Path) -> Path:
    """Keep a non-default PDF root from reading or overwriting the real app index."""
    root = Path(pdf_root).resolve()
    default = Path(DEFAULT_PDF_ROOT).resolve()
    return INDEX_PATH if root == default else root / "abyss_index.json"


def load_prebuilt_index(index_path: Path | None = None) -> Tuple[List[dict], None]:
    path = Path(index_path) if index_path else INDEX_PATH
    if path.exists():
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
            print(f"Loaded existing index with {len(meta)} chunks")
            return meta, None
        except Exception as exc:
            print(f"Failed to load existing index: {exc}")
    return [], None


def process_pdfs(pdf_root: Path | None = None, index_path: Path | None = None) -> List[dict]:
    root = Path(pdf_root) if pdf_root else PDF_ROOT
    out = Path(index_path) if index_path else INDEX_PATH
    if not root.exists():
        raise RuntimeError(f"PDF directory {root} does not exist.")
    pdf_files = list(root.rglob("*.pdf"))
    if not pdf_files:
        raise RuntimeError(f"No PDFs found in {root}.")
    meta: List[dict] = []
    indexed_files = 0
    for pdf_path in pdf_files:
        print(f"Processing {pdf_path.name}...")
        raw = pdf_to_text(pdf_path)
        if not raw.strip():
            print(
                f"Skipped {pdf_path.name}: no text layer. "
                f"Add OCR text as {pdf_path.with_suffix('.txt').name} beside it."
            )
            continue
        indexed_files += 1
        try:
            rel = str(pdf_path.relative_to(ABYSS_ROOT))
        except ValueError:
            rel = pdf_path.name
        for i, chunk in enumerate(split_chunks(raw)):
            meta.append({
                "source": rel,
                "chunk_id": i,
                "pdf_name": pdf_path.name,
                "text": chunk,
            })
    if not meta:
        raise RuntimeError("No readable content found.")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(out, 0o600)
    except OSError:
        pass
    print(f"Index built: {len(meta)} chunks from {indexed_files}/{len(pdf_files)} readable PDFs")
    return meta


def search(meta: List[dict], query: str, k: int = 5) -> List[dict]:
    if not meta:
        return []
    q = tokenize(query)
    if not q:
        return []
    docs = [tokenize(m.get("text") or "") for m in meta]
    df: Dict[str, int] = {}
    for tokens in docs:
        for t in set(tokens):
            df[t] = df.get(t, 0) + 1
    n = len(docs)
    avg = sum(len(d) for d in docs) / n
    k1, b = 1.5, 0.75
    scored: List[Tuple[float, dict]] = []
    qset = set(q)
    for tokens, row in zip(docs, meta):
        tf = Counter(tokens)
        length = len(tokens) or 1
        score = 0.0
        for term in qset:
            f = tf.get(term, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
            score += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * (length / avg)))
        if score > 0:
            scored.append((score, row))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [row for _, row in scored[:k]]