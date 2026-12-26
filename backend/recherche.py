"""Recherche de citations sur une seule version déjà autorisée."""

import hashlib
import math
import os
import re
from functools import lru_cache

from langchain_core.runnables import RunnableLambda
from qdrant_client import QdrantClient, models

from .lecture import norm

STOP = set(
    "les des est une pour dans avec cet cette dossier doit doivent etre faut quel quels quelle quelles comment quand candidat joindre fournir demande obligatoire documents document piece pieces exige exigee exigences sont sur mon son aux par plus qui que elle ces peux peut vous nous avoir".split()
)
EQUIV = {
    "offres": "offre",
    "montants": "montant",
    "fiscales": "fiscale",
    "impots": "fiscale",
    "fiscal": "fiscale",
    "validite": "validite",
    "valable": "validite",
    "valides": "valide",
    "jours": "jour",
    "duree": "validite",
    "soumission": "offre",
    "attestations": "attestation",
    "signer": "signature",
    "signe": "signature",
    "signee": "signature",
    "identifiant": "ice",
    "exigible": "exige",
}


def tokens(s):
    return {
        EQUIV.get(x, x)
        for x in re.findall("[a-z0-9]+", norm(s))
        if len(x) >= 3 and x not in STOP
    }


@lru_cache(maxsize=1)
def embedder():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", device="cpu"
    )


def embed(texts):
    if os.getenv("TG_MODE") == "semantic":
        return (
            embedder()
            .encode(texts, normalize_embeddings=True, show_progress_bar=False)
            .tolist()
        )
    result = []
    for text in texts:
        words = tokens(text)
        v = [0.0] * 1024
        for word in words:
            v[int(hashlib.sha256(word.encode()).hexdigest()[:8], 16) % len(v)] += (
                1 / math.sqrt(len(words))
            )
        result.append(v)
    return result


def search(reqs, question):
    def retrieve(q):
        if not reqs or not tokens(q):
            return []
        query, *vectors = embed([q] + [c["excerpt"] for c in reqs])
        client = QdrantClient(":memory:")
        try:
            client.create_collection(
                "rc",
                vectors_config=models.VectorParams(
                    size=len(query), distance=models.Distance.COSINE
                ),
            )
            client.upsert(
                "rc",
                [models.PointStruct(id=i, vector=v) for i, v in enumerate(vectors)],
            )
            return [
                (reqs[h.id], h.score)
                for h in client.query_points("rc", query=query, limit=20).points
            ]
        finally:
            client.close()

    def gate(hits):
        q = tokens(question)
        return [
            dict(c, score=round(float(s), 3))
            for c, s in hits
            if s >= 0.23 and len(q & tokens(c["excerpt"])) >= len(q) * 0.5
        ][:3]

    return (RunnableLambda(retrieve) | RunnableLambda(gate)).invoke(question)
