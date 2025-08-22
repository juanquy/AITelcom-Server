from typing import Dict, Any, List


class RAGTools:
    def __init__(self) -> None:
        # Placeholder hooks; integrate pgvector/Milvus and loaders later
        pass

    def search(self, query: str, k: int = 5) -> List[Dict[str, Any]]:
        return [
            {
                "source": "runbook://stub",
                "snippet": "RAG not yet wired. Store SOPs here.",
                "score": 0.0,
            }
        ]

