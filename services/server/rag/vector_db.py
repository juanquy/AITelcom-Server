import os
import chromadb
from chromadb.config import Settings
from typing import List, Dict, Any, Optional

class VectorDBService:
    def __init__(self, persist_dir: str = "./data/chroma_db", collection_name: str = "knowledge_base"):
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(name=collection_name)

    def add_documents(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]], embeddings: List[List[float]]):
        """Add documents to the collection."""
        self.collection.add(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings
        )

    def query_similar(self, query_embedding: List[float], n_results: int = 5, where: Optional[Dict] = None) -> Dict[str, Any]:
        """Query for similar documents."""
        return self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where
        )

    def delete_document(self, doc_id: str):
        """Delete a document by ID."""
        self.collection.delete(ids=[doc_id])

    def list_documents(self, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
        """List documents in the collection (limited metadata)."""
        # Chroma doesn't have a direct 'list all with pagination' efficiently for metadata only without fetching everything
        # taking a simpler approach: get first N
        return self.collection.get(limit=limit, offset=offset, include=['metadatas', 'documents'])
        
    def count_documents(self) -> int:
        return self.collection.count()
