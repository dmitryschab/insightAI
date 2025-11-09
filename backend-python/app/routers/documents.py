from fastapi import APIRouter, HTTPException, Depends, Form, UploadFile, File
from sqlalchemy.orm import Session
from typing import List
import logging
import uuid
import time
import os
import shutil

from langsmith import traceable
from app.database import get_db, DocumentEmbedding, Document
from app.services.document_processor import DocumentProcessor
from app.services.embedding_service import EmbeddingService
from app.services.entity_extraction_service import EntityExtractionService
from app.services.relationship_extraction_service import RelationshipExtractionService
from app.services.observability_service import observability
from app.config import settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/process-document")
@traceable(name="process_document", run_type="chain")
async def process_document(
    document_id: str = Form(...),
    file_path: str = Form(...),
    db: Session = Depends(get_db)
):
    """Process document: extract text, chunk, and generate embeddings."""
    start_time = time.time()

    try:
        # Initialize services
        processor = DocumentProcessor()
        provider = "ollama" if settings.use_ollama else "openai"
        embedding_service = EmbeddingService(provider=provider)

        # Process document
        logger.info(f"Processing document {document_id} from {file_path}")
        chunks = processor.process_document(file_path)

        # Generate embeddings for each chunk in batches
        chunk_contents = [chunk["content"] for chunk in chunks]

        # Process in larger batches for better performance
        batch_size = 100
        all_embeddings = []
        for i in range(0, len(chunk_contents), batch_size):
            batch = chunk_contents[i:i + batch_size]
            batch_embeddings = embedding_service.embed_documents(batch)
            all_embeddings.extend(batch_embeddings)

        # Bulk insert embeddings for better database performance
        doc_embeddings = []
        import json
        for i, (chunk, embedding) in enumerate(zip(chunks, all_embeddings)):
            doc_embedding = DocumentEmbedding(
                id=uuid.uuid4(),
                document_id=uuid.UUID(document_id),
                content=chunk["content"],
                embedding=embedding,
                chunk_index=chunk["chunk_index"],
                chunk_metadata=json.dumps(chunk.get("metadata", {}))
            )
            doc_embeddings.append(doc_embedding)

        db.bulk_save_objects(doc_embeddings)
        db.commit()

        # Extract entities if Graph RAG is enabled
        entities_extracted = 0
        if settings.enable_graph_rag and settings.enable_entity_extraction:
            try:
                entity_service = EntityExtractionService(db)
                for embedding_obj in doc_embeddings:
                    entity_ids = entity_service.extract_and_store(
                        text=embedding_obj.content,
                        chunk_id=str(embedding_obj.id),
                        document_id=document_id,
                        use_llm_fallback=settings.use_llm_entity_fallback
                    )
                    entities_extracted += len(entity_ids)
                logger.info(f"Extracted {entities_extracted} entities for document {document_id}")

                # Extract relationships between entities
                logger.info(f"Checking if relationship extraction should run: entities_extracted={entities_extracted}")
                if entities_extracted > 0:
                    logger.info(f"Starting relationship extraction for document {document_id}")
                    try:
                        relationship_service = RelationshipExtractionService(db)
                        relationships_extracted = 0
                        for embedding_obj in doc_embeddings:
                            rel_count = relationship_service.extract_and_store_chunk_relationships(
                                chunk_text=embedding_obj.content,
                                chunk_id=str(embedding_obj.id),
                                document_id=document_id,
                                use_llm=settings.use_llm_entity_fallback
                            )
                            relationships_extracted += rel_count
                        logger.info(f"Extracted {relationships_extracted} relationships for document {document_id}")
                    except Exception as rel_error:
                        logger.warning(f"Relationship extraction failed for document {document_id}: {rel_error}")

            except Exception as entity_error:
                logger.warning(f"Entity extraction failed for document {document_id}: {entity_error}")
                # Don't fail the whole process if entity extraction fails

        # Calculate metrics
        latency_ms = (time.time() - start_time) * 1000

        # Log metrics
        observability.log_metric("document_processing_latency_ms", latency_ms, {
            "document_id": document_id,
            "chunks_count": len(chunks),
            "provider": provider
        })

        observability.log_metric("chunks_processed", len(chunks), {
            "document_id": document_id,
            "provider": provider
        })

        logger.info(f"Stored {len(all_embeddings)} embeddings for document {document_id} in {latency_ms:.2f}ms")

        return {
            "status": "success",
            "document_id": document_id,
            "chunks_processed": len(chunks),
            "latency_ms": round(latency_ms, 2)
        }

    except Exception as e:
        latency_ms = (time.time() - start_time) * 1000
        logger.error(f"Error processing document {document_id}: {e}")

        # Log error metric
        observability.log_metric("document_processing_error", 1, {
            "document_id": document_id,
            "error": str(e)[:100]
        })

        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents/{document_id}/chunks")
async def get_document_chunks(
    document_id: str,
    db: Session = Depends(get_db)
):
    """Retrieve all chunks for a document."""
    try:
        chunks = db.query(DocumentEmbedding).filter(
            DocumentEmbedding.document_id == uuid.UUID(document_id)
        ).order_by(DocumentEmbedding.chunk_index).all()

        return {
            "document_id": document_id,
            "chunk_count": len(chunks),
            "chunks": [
                {
                    "chunk_id": str(chunk.id),
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content,
                    "metadata": chunk.chunk_metadata
                }
                for chunk in chunks
            ]
        }

    except Exception as e:
        logger.error(f"Error retrieving chunks for document {document_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents")
async def list_documents(db: Session = Depends(get_db)):
    """List all documents."""
    try:
        documents = db.query(Document).order_by(Document.UploadedAt.desc()).all()
        return {
            "documents": [
                {
                    "id": str(doc.Id),
                    "fileName": doc.FileName,
                    "filePath": doc.FilePath,
                    "contentType": doc.ContentType,
                    "fileSize": doc.FileSize,
                    "uploadedAt": doc.UploadedAt.isoformat() if doc.UploadedAt else None,
                    "status": doc.Status,
                    "chunkCount": doc.ChunkCount
                }
                for doc in documents
            ]
        }
    except Exception as e:
        logger.error(f"Error listing documents: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/documents/{document_id}")
async def get_document(document_id: str, db: Session = Depends(get_db)):
    """Get a specific document by ID."""
    try:
        document = db.query(Document).filter(Document.Id == uuid.UUID(document_id)).first()
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        return {
            "id": str(document.Id),
            "fileName": document.FileName,
            "filePath": document.FilePath,
            "contentType": document.ContentType,
            "fileSize": document.FileSize,
            "uploadedAt": document.UploadedAt.isoformat() if document.UploadedAt else None,
            "status": document.Status,
            "chunkCount": document.ChunkCount
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting document {document_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/documents/upload")
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Upload a new document."""
    try:
        # Create uploads directory if it doesn't exist
        upload_dir = "/app/uploads"
        os.makedirs(upload_dir, exist_ok=True)

        # Generate unique ID and save file
        doc_id = uuid.uuid4()
        file_path = os.path.join(upload_dir, f"{doc_id}_{file.filename}")

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Get file size
        file_size = os.path.getsize(file_path)

        # Create document record
        document = Document(
            Id=doc_id,
            FileName=file.filename,
            FilePath=file_path,
            ContentType=file.content_type or "application/octet-stream",
            FileSize=file_size,
            Status="uploaded",
            ChunkCount=0
        )

        db.add(document)
        db.commit()
        db.refresh(document)

        logger.info(f"Uploaded document: {file.filename} ({file_size} bytes)")

        # Process document in background (could use celery/background tasks in production)
        # For now, process immediately
        try:
            processor = DocumentProcessor()
            provider = "ollama" if settings.use_ollama else "openai"
            embedding_service = EmbeddingService(provider=provider)

            chunks = processor.process_document(file_path)
            chunk_contents = [chunk["content"] for chunk in chunks]

            # Generate embeddings
            batch_size = 100
            all_embeddings = []
            for i in range(0, len(chunk_contents), batch_size):
                batch = chunk_contents[i:i + batch_size]
                batch_embeddings = embedding_service.embed_documents(batch)
                all_embeddings.extend(batch_embeddings)

            # Store embeddings
            doc_embeddings = []
            import json
            for i, (chunk, embedding) in enumerate(zip(chunks, all_embeddings)):
                doc_embedding = DocumentEmbedding(
                    id=uuid.uuid4(),
                    document_id=doc_id,
                    content=chunk["content"],
                    embedding=embedding,
                    chunk_index=chunk["chunk_index"],
                    chunk_metadata=json.dumps(chunk.get("metadata", {}))
                )
                doc_embeddings.append(doc_embedding)

            db.bulk_save_objects(doc_embeddings)
            db.commit()  # Commit embeddings before entity extraction
            db.refresh(document)  # Refresh to ensure document exists in DB

            # Extract entities if Graph RAG is enabled
            entities_extracted = 0
            if settings.enable_graph_rag and settings.enable_entity_extraction:
                try:
                    entity_service = EntityExtractionService(db)
                    for embedding_obj in doc_embeddings:
                        entity_ids = entity_service.extract_and_store(
                            text=embedding_obj.content,
                            chunk_id=str(embedding_obj.id),
                            document_id=str(doc_id),
                            use_llm_fallback=settings.use_llm_entity_fallback
                        )
                        entities_extracted += len(entity_ids)
                    logger.info(f"Extracted {entities_extracted} entities for document {doc_id}")

                    # Extract relationships between entities
                    if entities_extracted > 0:
                        try:
                            relationship_service = RelationshipExtractionService(db)
                            relationships_extracted = 0
                            for embedding_obj in doc_embeddings:
                                rel_count = relationship_service.extract_and_store_chunk_relationships(
                                    chunk_text=embedding_obj.content,
                                    chunk_id=str(embedding_obj.id),
                                    document_id=str(doc_id),
                                    use_llm=settings.use_llm_entity_fallback
                                )
                                relationships_extracted += rel_count
                            logger.info(f"Extracted {relationships_extracted} relationships for document {doc_id}")
                        except Exception as rel_error:
                            logger.warning(f"Relationship extraction failed for document {doc_id}: {rel_error}")

                except Exception as entity_error:
                    logger.warning(f"Entity extraction failed for document {doc_id}: {entity_error}")
                    # Don't fail the whole process if entity extraction fails

            # Update document status
            document.Status = "processed"
            document.ChunkCount = len(chunks)
            db.commit()

            logger.info(f"Processed document {doc_id}: {len(chunks)} chunks, {entities_extracted} entities")

        except Exception as proc_error:
            logger.error(f"Error processing document {doc_id}: {proc_error}")
            document.Status = "error"
            db.commit()

        return {
            "id": str(document.Id),
            "fileName": document.FileName,
            "status": document.Status,
            "chunkCount": document.ChunkCount
        }

    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str, db: Session = Depends(get_db)):
    """Delete a document and its embeddings."""
    try:
        # Find document
        document = db.query(Document).filter(Document.Id == uuid.UUID(document_id)).first()
        if not document:
            raise HTTPException(status_code=404, detail="Document not found")

        # Delete file if it exists
        if os.path.exists(document.FilePath):
            os.remove(document.FilePath)

        # Delete embeddings
        db.query(DocumentEmbedding).filter(
            DocumentEmbedding.document_id == uuid.UUID(document_id)
        ).delete()

        # Delete document record
        db.delete(document)
        db.commit()

        logger.info(f"Deleted document {document_id}")

        return {"status": "success", "message": "Document deleted"}

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting document {document_id}: {e}")
        db.rollback()
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/extract-relationships-all")
async def extract_relationships_for_all_documents(
    db: Session = Depends(get_db)
):
    """Extract relationships for all documents that have entities."""
    try:
        logger.info("Starting relationship extraction for all documents")

        # Get all processed documents
        documents = db.query(Document).filter(
            Document.Status.in_(["processed", "completed"])
        ).all()

        total_documents = len(documents)
        total_relationships = 0
        processed_count = 0

        relationship_service = RelationshipExtractionService(db)

        for document in documents:
            try:
                doc_id = str(document.Id)
                logger.info(f"Processing document {doc_id}")

                # Get all chunks for this document
                doc_embeddings = db.query(DocumentEmbedding).filter(
                    DocumentEmbedding.document_id == document.Id
                ).all()

                if not doc_embeddings:
                    logger.info(f"No chunks found for document {doc_id}")
                    continue

                doc_relationships = 0
                for embedding_obj in doc_embeddings:
                    try:
                        rel_count = relationship_service.extract_and_store_chunk_relationships(
                            chunk_text=embedding_obj.content,
                            chunk_id=str(embedding_obj.id),
                            document_id=doc_id,
                            use_llm=settings.use_llm_entity_fallback
                        )
                        doc_relationships += rel_count
                    except Exception as chunk_error:
                        logger.warning(f"Error processing chunk {embedding_obj.id}: {chunk_error}")
                        continue

                total_relationships += doc_relationships
                processed_count += 1
                logger.info(f"Extracted {doc_relationships} relationships for document {doc_id}")

            except Exception as doc_error:
                logger.warning(f"Error processing document {document.Id}: {doc_error}")
                continue

        logger.info(f"Relationship extraction complete: {processed_count}/{total_documents} documents, {total_relationships} relationships")

        return {
            "status": "success",
            "total_documents": total_documents,
            "processed_documents": processed_count,
            "total_relationships_extracted": total_relationships
        }

    except Exception as e:
        logger.error(f"Error in bulk relationship extraction: {e}")
        raise HTTPException(status_code=500, detail=str(e))
