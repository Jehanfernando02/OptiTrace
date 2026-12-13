"""
src/rag/indexer.py
==================
Chunk uploaded repository files and build a TF-IDF retrieval index.

Each chunk carries its source filename and line range so every claim
the LLM makes can be traced back to a specific file and line.
"""
import json
import pickle
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

CHUNK_SIZE = 25   # lines per chunk
OVERLAP    = 5    # overlap lines between adjacent chunks

# File extensions considered text/source
TEXT_EXTENSIONS = {
    ".py", ".js", ".ts", ".java", ".go", ".rb", ".php",
    ".yml", ".yaml", ".json", ".toml", ".tf", ".conf",
    ".md", ".txt", ".rst", ".sh", ".env", ".xml", ".properties",
    ".dockerfile", "",   # no extension (like Makefile)
}


def is_text_file(filename: str) -> bool:
    suffix = Path(filename).suffix.lower()
    name   = Path(filename).name.lower()
    return suffix in TEXT_EXTENSIONS or name in {"makefile", "dockerfile", "procfile"}


def chunk_file(filename: str, content: str) -> list:
    """
    Split a file into overlapping line-window chunks.
    Returns list of dicts: {text, source, line_start, line_end}.
    """
    lines  = content.splitlines()
    chunks = []
    step   = max(1, CHUNK_SIZE - OVERLAP)
    for i in range(0, max(1, len(lines)), step):
        window = lines[i : i + CHUNK_SIZE]
        text   = "\n".join(window).strip()
        if not text:
            continue
        chunks.append({
            "text":       text,
            "source":     filename,
            "line_start": i + 1,
            "line_end":   min(i + CHUNK_SIZE, len(lines)),
        })
    return chunks


def build_index(chunks: list, index_dir: Path) -> dict:
    """
    Fit a TF-IDF vectoriser over *chunks* and persist everything to *index_dir*.
    Returns metadata dict: {n_chunks, n_files, files}.
    """
    index_dir.mkdir(parents=True, exist_ok=True)

    texts = [c["text"] for c in chunks]
    vectoriser = TfidfVectorizer(
        max_features=15_000,
        ngram_range=(1, 2),
        stop_words="english",
        sublinear_tf=True,
        min_df=1,
    )
    matrix = vectoriser.fit_transform(texts)

    with open(index_dir / "vectoriser.pkl", "wb") as fh:
        pickle.dump(vectoriser, fh)
    with open(index_dir / "matrix.pkl", "wb") as fh:
        pickle.dump(matrix, fh)
    with open(index_dir / "chunks.json", "w") as fh:
        json.dump(chunks, fh, indent=2)

    files = sorted({c["source"] for c in chunks})
    meta  = {"n_chunks": len(chunks), "n_files": len(files), "files": files}
    with open(index_dir / "meta.json", "w") as fh:
        json.dump(meta, fh, indent=2)

    return meta


def index_status(index_dir: Path) -> dict:
    """Return index metadata if it exists, otherwise indicate no index."""
    meta_path = index_dir / "meta.json"
    if not meta_path.exists():
        return {"ready": False, "n_chunks": 0, "n_files": 0, "files": []}
    with open(meta_path) as fh:
        meta = json.load(fh)
    meta["ready"] = True
    return meta

