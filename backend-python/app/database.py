from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text, Float
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from pgvector.sqlalchemy import Vector
import uuid
from datetime import datetime

from app.config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class Document(Base):
    __tablename__ = "Documents"

    Id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    FileName = Column(String, nullable=False)
    FilePath = Column(String, nullable=False)
    ContentType = Column(String, nullable=False)
    FileSize = Column(Integer, nullable=False)
    UploadedAt = Column(DateTime, default=datetime.utcnow)
    Status = Column(String, nullable=False)
    ChunkCount = Column(Integer, default=0)

    def __repr__(self):
        return f"<Document(Id={self.Id}, FileName={self.FileName})>"


class DocumentEmbedding(Base):
    __tablename__ = "document_embeddings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), nullable=False, index=True)
    chunk_id = Column(UUID(as_uuid=True), nullable=True, index=True)
    content = Column(Text, nullable=False)
    embedding = Column(Vector(768), nullable=False)  # Ollama nomic-embed-text dimension (768) or OpenAI (1536)
    chunk_index = Column(Integer, nullable=False)
    chunk_metadata = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<DocumentEmbedding(id={self.id}, document_id={self.document_id})>"
