import re

import ollama

from config import EMBED_MODEL
from core import db
from data.indexer import col


def search(query, k=4, filters=None):
    """Hybrid FTS5 + vector search merged with reciprocal rank fusion.

    filters: optional dict, e.g. {"ext": ".pdf"} or {"path_prefix": "C:\\Users\\..."}
    Returns list of (path, body) tuples.
    """
    filters = filters or {}
    words = re.findall(r"\w+", query)
    keyword = []
    if words:
        # strip quotes to keep FTS5 syntax happy on odd punctuation
        safe = [w.replace('"', "") for w in words if w]
        if safe:
            match = " OR ".join(f'"{w}"' for w in safe)
            keyword = db.run(
                "SELECT path, body FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT 20",
                (match,),
            )

    meaning = []
    if col is not None:
        try:
            vec = ollama.embed(
                model=EMBED_MODEL, input=["search_query: " + query]
            )["embeddings"]
            res = col.query(query_embeddings=vec, n_results=20)
            metadatas = (res.get("metadatas") or [[]])[0]
            documents = (res.get("documents") or [[]])[0]
            meaning = [(m["path"], d) for m, d in zip(metadatas, documents)]
        except Exception as e:
            print("vector search failed:", e)

    scores = {}
    for ranked in (keyword, meaning):
        for rank, item in enumerate(ranked):
            scores[tuple(item)] = scores.get(tuple(item), 0) + 1 / (60 + rank)

    results = sorted(scores, key=scores.get, reverse=True)
    if filters:
        ext = filters.get("ext")
        prefix = filters.get("path_prefix")
        results = [
            r
            for r in results
            if (not ext or r[0].lower().endswith(str(ext).lower()))
            and (not prefix or r[0].lower().startswith(str(prefix).lower()))
        ]
    return results[:k]
