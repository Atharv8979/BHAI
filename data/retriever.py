import re

import ollama

from config import EMBED_MODEL
from core import db
from data.indexer import col


def search(query, k=4):
    words = re.findall(r"\w+", query)
    keyword = []
    if words:
        match = " OR ".join(f'"{w}"' for w in words)
        keyword = db.run(
            "SELECT path, body FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT 10",
            (match,),
        )
    vec = ollama.embed(model=EMBED_MODEL, input=["search_query: " + query])["embeddings"]
    res = col.query(query_embeddings=vec, n_results=10)
    metadatas = (res.get("metadatas") or [[]])[0]
    documents = (res.get("documents") or [[]])[0]
    meaning = [(m["path"], d) for m, d in zip(metadatas, documents)]
    scores = {}
    for ranked in (keyword, meaning):  # reciprocal rank fusion
        for rank, item in enumerate(ranked):
            scores[tuple(item)] = scores.get(tuple(item), 0) + 1 / (60 + rank)
    return sorted(scores, key=scores.get, reverse=True)[:k]
