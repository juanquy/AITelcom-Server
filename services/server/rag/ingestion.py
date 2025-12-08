import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Any
import uuid
import re
import io

class IngestionService:
    def __init__(self):
        pass

    def parse_file(self, file_content: bytes, filename: str) -> str:
        """Parse file content based on file extension and return text."""
        filename_lower = filename.lower()
        
        if filename_lower.endswith('.txt'):
            # Plain text file
            try:
                return file_content.decode('utf-8')
            except UnicodeDecodeError:
                return file_content.decode('latin-1')
        
        elif filename_lower.endswith('.pdf'):
            # PDF file using pypdf
            try:
                from pypdf import PdfReader
                reader = PdfReader(io.BytesIO(file_content))
                text_parts = []
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                return '\n\n'.join(text_parts)
            except Exception as e:
                raise Exception(f"Failed to parse PDF: {str(e)}")
        
        elif filename_lower.endswith('.docx'):
            # Word document using python-docx
            try:
                from docx import Document
                doc = Document(io.BytesIO(file_content))
                text_parts = []
                for paragraph in doc.paragraphs:
                    if paragraph.text.strip():
                        text_parts.append(paragraph.text)
                return '\n\n'.join(text_parts)
            except Exception as e:
                raise Exception(f"Failed to parse Word document: {str(e)}")
        
        elif filename_lower.endswith('.doc'):
            # Old Word format - try textract or fall back to error
            raise Exception("Legacy .doc format not supported. Please convert to .docx")
        
        else:
            raise Exception(f"Unsupported file type: {filename}. Supported: .txt, .pdf, .docx")

    def fetch_url(self, url: str) -> str:
        """Fetch content from a URL and return cleaned text."""
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        try:
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Remove scripts and styles
            for script in soup(["script", "style", "nav", "footer", "header"]):
                script.extract()
            
            text = soup.get_text()
            
            # Compress whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            text = '\n'.join(chunk for chunk in chunks if chunk)
            return text
        except Exception as e:
            raise Exception(f"Failed to fetch URL {url}: {str(e)}")

    def chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        """Split text into chunks with overlap."""
        if not text:
            return []
            
        chunks = []
        start = 0
        text_len = len(text)
        
        while start < text_len:
            end = start + chunk_size
            
            # If we are not at the end of text, try to find a sentence break or newline
            if end < text_len:
                # Look for last newline in the chunk window
                last_newline = text.rfind('\n', start, end)
                if last_newline != -1 and last_newline > start + chunk_size // 2:
                    end = last_newline + 1
                else:
                    # Look for last period
                    last_period = text.rfind('.', start, end)
                    if last_period != -1 and last_period > start + chunk_size // 2:
                        end = last_period + 1
            
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            
            start = end - overlap
            if start < 0:
                start = 0
                
        return chunks

    def process_document(self, content: str, source: str, metadata: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Process content into chunks ready for vector DB."""
        chunks = self.chunk_text(content)
        docs = []
        for i, chunk in enumerate(chunks):
            doc_id = str(uuid.uuid4())
            meta = (metadata or {}).copy()
            meta.update({
                "source": source,
                "chunk_index": i,
                "total_chunks": len(chunks)
            })
            docs.append({
                "id": doc_id,
                "text": chunk,
                "metadata": meta
            })
        return docs
