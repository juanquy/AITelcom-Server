import os
import json
import numpy as np
from typing import List, Dict, Any, Optional
import pickle

class VectorDBService:
    def __init__(self, persist_dir: str = "./data/simple_vector_db", collection_name: str = "knowledge_base"):
        self.persist_dir = persist_dir
        self.persist_file = os.path.join(persist_dir, f"{collection_name}.pkl")
        self.documents = [] # List of dicts: {id, text, metadata, embedding}
        self._load()

    def _load(self):
        if os.path.exists(self.persist_file):
            try:
                with open(self.persist_file, "rb") as f:
                    self.documents = pickle.load(f)
            except Exception as e:
                print(f"Error loading vector DB: {e}")
                self.documents = []
        else:
            self.documents = []

    def _save(self):
        os.makedirs(self.persist_dir, exist_ok=True)
        with open(self.persist_file, "wb") as f:
            pickle.dump(self.documents, f)

    def add_documents(self, ids: List[str], documents: List[str], metadatas: List[Dict[str, Any]], embeddings: List[List[float]]):
        """Add documents to the collection."""
        for i, doc_id in enumerate(ids):
            # Check if exists and remove? Simple overwrite for now if needed, or append.
            # We'll just append for simplicity in this phase
            self.documents.append({
                "id": doc_id,
                "document": documents[i],
                "metadata": metadatas[i],
                "embedding": embeddings[i]
            })
        self._save()

    def query_similar(self, query_embedding: List[float], n_results: int = 5, where: Optional[Dict] = None) -> Dict[str, Any]:
        """Query for similar documents using cosine similarity."""
        if not self.documents:
            return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

        # Convert to numpy
        # optimization: cache this matrix if performance becomes an issue
        doc_embeddings = np.array([d["embedding"] for d in self.documents])
        query_vec = np.array(query_embedding)

        # Normalize logic for cosine similarity
        norm_docs = np.linalg.norm(doc_embeddings, axis=1)
        norm_query = np.linalg.norm(query_vec)
        
        # Avoid division by zero
        norm_docs[norm_docs == 0] = 1e-10
        if norm_query == 0:
            norm_query = 1e-10

        # Cosine similarity = dot product / (norm_a * norm_b)
        similarities = np.dot(doc_embeddings, query_vec) / (norm_docs * norm_query)
        
        # Get top indices
        top_indices = np.argsort(similarities)[::-1][:n_results]
        
        results = {
            "ids": [[self.documents[i]["id"] for i in top_indices]],
            "documents": [[self.documents[i]["document"] for i in top_indices]],
            "metadatas": [[self.documents[i]["metadata"] for i in top_indices]],
            "distances": [[float(1.0 - similarities[i]) for i in top_indices]] # Chroma uses distance, 0 is identical
        }
        return results

    def delete_document(self, doc_id: str):
        """Delete a document by ID."""
        self.documents = [d for d in self.documents if d["id"] != doc_id]
        self._save()

    def list_documents(self, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
        """List documents in the collection."""
        docs = self.documents[offset:offset+limit]
        return {
            "ids": [d["id"] for d in docs],
            "documents": [d["document"] for d in docs],
            "metadatas": [d["metadata"] for d in docs]
        }
        
    def count_documents(self) -> int:
        return len(self.documents)
