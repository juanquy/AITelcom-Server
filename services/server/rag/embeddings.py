from typing import List
from sentence_transformers import SentenceTransformer

class EmbeddingService:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        # Use NVIDIA GPU via CUDA for faster embeddings
        self.model = SentenceTransformer(model_name, device='cuda')

    def embed_text(self, text: str) -> List[float]:
        """Generate embedding for a single text string."""
        return self.model.encode(text).tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for a batch of texts."""
        return self.model.encode(texts).tolist()
