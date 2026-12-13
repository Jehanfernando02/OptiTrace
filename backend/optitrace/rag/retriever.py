"""
src/rag/retriever.py
====================
Query the TF-IDF index and return the top-k most relevant chunks,
each annotated with its source file and line range.
"""
import json
import pickle
from pathlib import Path

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity


def _load(index_dir: Path):
    with open(index_dir / "vectoriser.pkl", "rb") as fh:
        vectoriser = pickle.load(fh)
    with open(index_dir / "matrix.pkl", "rb") as fh:
        matrix = pickle.load(fh)
    with open(index_dir / "chunks.json") as fh:
        chunks = json.load(fh)
    return vectoriser, matrix, chunks


def retrieve(query: str, index_dir: Path, top_k: int = 5) -> list:
    """
    Return up to *top_k* chunks most relevant to *query*.
    Each result: {text, source, line_start, line_end, score}.
    Returns [] if no index exists or no results score > 0.
    """
    if not (index_dir / "meta.json").exists():
        return []

    vectoriser, matrix, chunks = _load(index_dir)
    q_vec  = vectoriser.transform([query])
    scores = cosine_similarity(q_vec, matrix).flatten()

    top_idx = scores.argsort()[::-1][:top_k]
    results = []
    for i in top_idx:
        if scores[i] > 1e-6:
            results.append({**chunks[i], "score": round(float(scores[i]), 4)})
    return results

