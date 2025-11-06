import os
from typing import List, Dict, Any
import logging
from pathlib import Path

from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import (
    TextLoader,
    PyPDFLoader,
    UnstructuredMarkdownLoader
)

from app.config import settings

logger = logging.getLogger(__name__)


class DocumentProcessor:
    def __init__(self):
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", " ", ""]
        )

    def load_document(self, file_path: str) -> List[Dict[str, Any]]:
        """Load and parse document based on file type."""
        extension = Path(file_path).suffix.lower()

        try:
            if extension == ".txt":
                loader = TextLoader(file_path)
            elif extension == ".pdf":
                loader = PyPDFLoader(file_path)
            elif extension == ".md":
                loader = UnstructuredMarkdownLoader(file_path)
            else:
                raise ValueError(f"Unsupported file type: {extension}")

            documents = loader.load()
            logger.info(f"Loaded {len(documents)} pages from {file_path}")
            return documents

        except Exception as e:
            logger.error(f"Error loading document {file_path}: {e}")
            raise

    def chunk_document(self, documents: List[Any]) -> List[Dict[str, Any]]:
        """Split document into chunks with page number tracking."""
        try:
            chunks = self.text_splitter.split_documents(documents)

            result = []
            for i, chunk in enumerate(chunks):
                # Extract page number from metadata (PyPDFLoader includes this)
                page_num = chunk.metadata.get('page', None)

                # Build metadata including page number
                metadata = {
                    'page': page_num,
                    'source': chunk.metadata.get('source', ''),
                    'chunk_index': i
                }

                result.append({
                    "content": chunk.page_content,
                    "chunk_index": i,
                    "metadata": metadata,
                    "page_number": page_num  # Explicit field for easy access
                })

            logger.info(f"Created {len(result)} chunks with page tracking")
            return result

        except Exception as e:
            logger.error(f"Error chunking document: {e}")
            raise

    def process_document(self, file_path: str) -> List[Dict[str, Any]]:
        """Load and chunk document in one step."""
        documents = self.load_document(file_path)
        chunks = self.chunk_document(documents)
        return chunks
