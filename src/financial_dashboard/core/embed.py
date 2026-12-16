"""Text to vectors, on this machine: a small model on the CPU, no service and no key.

Optional (the `search` extra). Without the library or the model file every function says so with
None, and the search that uses it falls back to matching words.
"""

import logging
import threading
from functools import cache

import numpy as np

from financial_dashboard.core.settings import settings

log = logging.getLogger(__name__)

MODEL = "BAAI/bge-small-en-v1.5"
DIM = 384
THREADS = 4  # leave the laptop room to breathe
_lock = threading.Lock()


@cache
def _model(download: bool):
    try:
        from fastembed import TextEmbedding
    except ImportError:
        log.info("fastembed is not installed: searching by words only")
        return None
    try:
        # reading never goes to the network; only the index job may fetch the model file
        return TextEmbedding(
            MODEL,
            cache_dir=str(settings.data_dir / "models"),
            threads=THREADS,
            local_files_only=not download,
        )
    except Exception as exc:  # a missing or damaged model file must not break a page
        log.warning("embedding model not available (%s): searching by words only", exc)
        return None


def passages(texts: list[str], download: bool = True) -> np.ndarray | None:
    """One unit vector per text, as float16 (half the size, no change to the ranking)."""
    m = _model(download)
    if m is None or not texts:
        return None
    return np.array(list(m.embed(texts, batch_size=64)), dtype=np.float16)


def query(text: str) -> np.ndarray | None:
    m = _model(False)
    if m is None:
        return None
    with _lock:
        return np.asarray(next(iter(m.query_embed(text))), dtype=np.float32)


def sentence(text: str) -> np.ndarray | None:
    """One sentence, for comparing with other sentences rather than searching passages."""
    m = _model(False)
    if m is None:
        return None
    with _lock:
        return np.asarray(next(iter(m.embed([text]))), dtype=np.float32)
