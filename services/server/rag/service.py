from typing import List, Dict, Any, Optional
from .embeddings import EmbeddingService
from .vector_db import VectorDBService
from .ingestion import IngestionService

class RagService:
    def __init__(self, persist_dir: str = "./data/chroma_db"):
        self.embedding_service = EmbeddingService()
        self.vector_db = VectorDBService(persist_dir=persist_dir)
        self.ingestion_service = IngestionService()

    def ingest_url(self, url: str) -> Dict[str, Any]:
        """Ingest content from a URL."""
        text = self.ingestion_service.fetch_url(url)
        # Store full text as a doc? Or just chunks?
        # Chunking handled by process_document
        docs = self.ingestion_service.process_document(text, source=url)
        
        # Generate embeddings
        texts = [d["text"] for d in docs]
        embeddings = self.embedding_service.embed_batch(texts)
        
        # Add to DB
        ids = [d["id"] for d in docs]
        documents = [d["text"] for d in docs]
        metadatas = [d["metadata"] for d in docs]
        
        self.vector_db.add_documents(ids, documents, metadatas, embeddings)
        
        return {"status": "success", "chunks_added": len(docs), "url": url}

    def ingest_text(self, content: str, source: str, metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        """Ingest raw text."""
        docs = self.ingestion_service.process_document(content, source=source, metadata=metadata)
        
        texts = [d["text"] for d in docs]
        if not texts:
            return {"status": "skipped", "reason": "empty content"}
            
        embeddings = self.embedding_service.embed_batch(texts)
        
        ids = [d["id"] for d in docs]
        documents = [d["text"] for d in docs]
        metadatas = [d["metadata"] for d in docs]
        
        self.vector_db.add_documents(ids, documents, metadatas, embeddings)
        return {"status": "success", "chunks_added": len(docs), "source": source}

    def ingest_file(self, file_content: bytes, filename: str) -> Dict[str, Any]:
        """Ingest a file (PDF, TXT, DOCX)."""
        # Parse file content to text
        text = self.ingestion_service.parse_file(file_content, filename)
        
        if not text or not text.strip():
            return {"status": "skipped", "reason": "empty content after parsing"}
        
        # Use filename as source
        docs = self.ingestion_service.process_document(text, source=filename, metadata={"filename": filename})
        
        texts = [d["text"] for d in docs]
        if not texts:
            return {"status": "skipped", "reason": "no chunks after processing"}
            
        embeddings = self.embedding_service.embed_batch(texts)
        
        ids = [d["id"] for d in docs]
        documents = [d["text"] for d in docs]
        metadatas = [d["metadata"] for d in docs]
        
        self.vector_db.add_documents(ids, documents, metadatas, embeddings)
        return {"status": "success", "chunks_added": len(docs), "filename": filename}

    def search(self, query: str, k: int = 5) -> Dict[str, Any]:
        """Search for relevant documents."""
        embedding = self.embedding_service.embed_text(query)
        results = self.vector_db.query_similar(embedding, n_results=k)
        return results
        
    def list_documents(self, limit: int = 100, offset: int = 0) -> Dict[str, Any]:
        return self.vector_db.list_documents(limit, offset)
        
    def delete_document(self, doc_id: str):
        self.vector_db.delete_document(doc_id)
