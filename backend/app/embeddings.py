"""
Local embedding generation for semantic retrieval (Day 2).

Design goals (per CEHPOINT Day 2 requirements):
  * Use the local model `sentence-transformers/all-MiniLM-L6-v2` for real
    semantic similarity when it is installed AND its weights can be loaded
    (requires network access to Hugging Face at first load).
  * NEVER depend on a paid embedding API.
  * If the model cannot be installed or downloaded, fall back to a
    deterministic, fully-offline *lexical* embedding so the system stays
    functional, tests run without internet, and we keep a working
    keyword-only / local-semantic hybrid.

The reported `status` is always honest:
  * "minilm"           -> real MiniLM sentence embeddings
  * "lexical-fallback" -> offline lexical embeddings (no network needed)
  * "unavailable"      -> no embedding engine (pure keyword mode)
"""

from __future__ import annotations

import hashlib
import math
import re

import numpy as np

from backend.app.config import settings


def _hf_reachable(timeout: float = 2.5) -> bool:
    """Quickly check whether Hugging Face actually serves the model.

    SentenceTransformer retries with long backoffs when the network is
    blocked, which would make startup hang. We probe the model's config URL
    with a short-timeout HTTPS request so an unreachable host fails fast and
    we fall back to the offline lexical embedder immediately.
    """
    import httpx

    url = f"https://huggingface.co/{settings.EMBEDDING_MODEL}/resolve/main/config.json"
    try:
        resp = httpx.get(url, timeout=timeout, follow_redirects=False)
        return resp.status_code < 500
    except Exception:
        return False

# Dimension used by the offline lexical fallback. Real MiniLM is 384-d;
# the fallback uses a smaller hashed vector space which is plenty for
# retrieval over a legal corpus of this size.
LEXICAL_DIM = 256


class Embedder:
    """Wraps a sentence-embedding engine and exposes a uniform interface."""

    def __init__(self) -> None:
        self.status = "unavailable"
        self.engine_name = "none"
        self.dimension = 0
        self.load_reason = ""
        self._model = None
        self._load()

    def _load(self) -> None:
        # 1) Try the real MiniLM model if sentence-transformers is present AND
        #    Hugging Face is reachable (fast probe avoids long retry hangs).
        try:
            from sentence_transformers import SentenceTransformer  # noqa: F401
        except Exception:
            self._use_fallback("sentence-transformers package not installed")
            return
        if not _hf_reachable():
            self._use_fallback("Hugging Face is not reachable (offline)")
            return
        try:
            self._model = SentenceTransformer(settings.EMBEDDING_MODEL)
            self.status = "minilm"
            self.engine_name = settings.EMBEDDING_MODEL
            self.dimension = int(self._model.get_sentence_embedding_dimension())
            self.load_reason = ""
        except Exception as exc:  # network blocked, weights missing, etc.
            self._use_fallback(f"could not load model: {exc}")

    def _use_fallback(self, reason: str) -> None:
        self.status = "lexical-fallback"
        self.engine_name = "local-lexical-fallback (offline, no network)"
        self.dimension = LEXICAL_DIM
        self.load_reason = reason

    def available(self) -> bool:
        return self.status in ("minilm", "lexical-fallback")

    def encode(self, texts):
        """Return an (n, dim) float32 matrix of L2-normalized embeddings.

        Returns None when no embedding engine is available.
        """
        if isinstance(texts, str):
            texts = [texts]
        texts = list(texts)
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        if self.status == "minilm" and self._model is not None:
            vecs = self._model.encode(texts, normalize_embeddings=True)
            return np.asarray(vecs, dtype=np.float32)

        if self.status == "lexical-fallback":
            return np.vstack([self._lexical_embedding(t) for t in texts]).astype(np.float32)

        # unavailable
        return None

    def _lexical_embedding(self, text: str) -> np.ndarray:
        """Deterministic offline embedding.

        Builds a hashed bag-of-words vector with sublinear (sqrt) term
        frequency weighting and L2 normalization. Two texts that share
        vocabulary land close together in cosine space, which gives a
        working, reproducible semantic-similarity signal without any
        external model download.
        """
        vec = np.zeros(self.dimension, dtype=np.float32)
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vec
        counts: dict[int, float] = {}
        for tok in tokens:
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            idx1 = h % self.dimension
            idx2 = (h >> 11) % self.dimension  # second, decorrelated bucket
            counts[idx1] = counts.get(idx1, 0.0) + 1.0
            counts[idx2] = counts.get(idx2, 0.0) + 0.5
        for idx, c in counts.items():
            vec[idx] += math.sqrt(c)
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec


_embedder: Embedder | None = None


def get_embedder() -> Embedder:
    """Return a process-wide singleton Embedder (lazily initialized)."""
    global _embedder
    if _embedder is None:
        _embedder = Embedder()
    return _embedder


def cosine_similarity(query_vec: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    """Cosine similarity between a single query vector and a matrix of

    (already L2-normalized) candidate vectors. Returns a 1-D array.
    Accepts a 1-D or 2-D (single-row) query vector.
    """
    if matrix.size == 0 or query_vec.size == 0:
        return np.array([], dtype=np.float32)
    q = np.asarray(query_vec, dtype=np.float32).reshape(-1)
    return matrix @ q
