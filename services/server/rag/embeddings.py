import os
import logging
from typing import List, Optional

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


def _resolve_device(requested: Optional[str] = None) -> str:
    """Return a device this host can actually provide.

    This was pinned to ``device='cuda'``, which made ``import server.main`` raise
    inside ``torch._C._cuda_init()`` ("Found no NVIDIA driver") on any machine
    without an NVIDIA GPU - so CI, containers and CPU-only deploys could not start
    the server at all, since building the app constructs the RAG service.

    Resolution order: explicit argument, RAG_DEVICE, CUDA if torch reports it,
    otherwise CPU.
    """
    if requested:
        return requested

    env = os.getenv("RAG_DEVICE")
    if env:
        return env

    try:
        import torch
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        # torch missing, misinstalled, or a driver that fails to initialise:
        # embeddings are slower on CPU, but the server still boots.
        logger.info("CUDA unavailable, embedding model will run on CPU")
    return "cpu"


class EmbeddingService:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2",
                 device: Optional[str] = None):
        self.device = _resolve_device(device)
        self.model = SentenceTransformer(model_name, device=self.device)

    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text string."""
        return self.model.encode(text).tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a batch of texts."""
        return self.model.encode(texts).tolist()
