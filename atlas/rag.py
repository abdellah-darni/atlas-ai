import functools

import faiss
import mlflow
from mlflow.entities import SpanType
from sentence_transformers import SentenceTransformer

from atlas import config


def load_chunks():
    chunks = []
    for path in sorted(config.DOCS_DIR.glob("*.md")):
        # The first piece is the "# Title" line, which has no text of its own.
        sections = path.read_text(encoding="utf-8").split("\n## ")[1:]
        for section in sections:
            title, text = section.split("\n", 1)
            chunks.append({"source": f"{path.stem} > {title.strip()}", "text": text.strip()})
    return chunks


@functools.cache
def load_index():
    model = SentenceTransformer(config.EMBEDDING_MODEL)
    chunks = load_chunks()
    # The e5 models were trained with these prefixes and score worse without them.
    passages = [f"passage: {chunk['source']}\n{chunk['text']}" for chunk in chunks]
    vectors = model.encode(passages, normalize_embeddings=True)
    # On normalised vectors, the inner product is the cosine similarity.
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return model, chunks, index


# k=config.TOP_K as a default would be copied once, when Python reads the function.
@mlflow.trace(span_type=SpanType.RETRIEVER)
def search(query, k=None):
    model, chunks, index = load_index()
    vector = model.encode([f"query: {query}"], normalize_embeddings=True)
    scores, ids = index.search(vector, k or config.TOP_K)
    return [{**chunks[i], "score": float(score)} for score, i in zip(scores[0], ids[0])]
