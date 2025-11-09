#!/usr/bin/env python3
"""
Script to extract entities from existing documents that don't have any entities yet.
"""
import sys
import os

# Add backend-python to path
sys.path.append(os.path.join(os.path.dirname(__file__), 'backend-python'))

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.services.entity_extraction_service import EntityExtractionService
from app.services.relationship_extraction_service import RelationshipExtractionService
from app.config import settings
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Connect to database
DATABASE_URL = "postgresql://insightai_user:insightai_pass@postgres:5432/insightai"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)

def main():
    db = SessionLocal()

    try:
        # Get all documents without entities
        result = db.execute(text("""
            SELECT d."Id", d."FileName"
            FROM "Documents" d
            WHERE NOT EXISTS (
                SELECT 1 FROM document_entities e WHERE e.document_id::text = d."Id"::text
            )
            AND d."Status" = 'processed'
            ORDER BY d."UploadedAt" DESC
        """))

        documents_without_entities = result.fetchall()
        total_docs = len(documents_without_entities)

        logger.info(f"Found {total_docs} documents without entities")

        if total_docs == 0:
            logger.info("No documents need processing")
            return

        # Ask for confirmation
        print(f"\nThis will process {total_docs} documents for entity extraction.")
        response = input("Continue? (yes/no): ")
        if response.lower() != 'yes':
            print("Aborted")
            return

        entity_service = EntityExtractionService(db)
        relationship_service = RelationshipExtractionService(db)

        total_entities = 0
        total_relationships = 0

        for idx, (doc_id, filename) in enumerate(documents_without_entities, 1):
            logger.info(f"Processing {idx}/{total_docs}: {filename} ({doc_id})")

            # Get all chunks for this document
            chunks_result = db.execute(text("""
                SELECT id, content
                FROM document_embeddings
                WHERE document_id = :doc_id
                ORDER BY chunk_index
            """), {"doc_id": str(doc_id)})

            chunks = chunks_result.fetchall()
            doc_entities = 0
            doc_relationships = 0

            # Extract entities for each chunk
            for chunk_id, content in chunks:
                entity_ids = entity_service.extract_and_store(
                    text=content,
                    chunk_id=str(chunk_id),
                    document_id=str(doc_id),
                    use_llm_fallback=settings.use_llm_entity_fallback
                )
                doc_entities += len(entity_ids)

            logger.info(f"  Extracted {doc_entities} entities")
            total_entities += doc_entities

            # Extract relationships if we have entities
            if doc_entities > 0:
                for chunk_id, content in chunks:
                    rel_count = relationship_service.extract_and_store_chunk_relationships(
                        chunk_text=content,
                        chunk_id=str(chunk_id),
                        document_id=str(doc_id),
                        use_llm=settings.use_llm_entity_fallback
                    )
                    doc_relationships += rel_count

                logger.info(f"  Extracted {doc_relationships} relationships")
                total_relationships += doc_relationships

            # Commit after each document
            db.commit()

            if idx % 10 == 0:
                logger.info(f"Progress: {idx}/{total_docs} documents processed, {total_entities} entities, {total_relationships} relationships")

        logger.info(f"\nComplete! Processed {total_docs} documents")
        logger.info(f"Total entities extracted: {total_entities}")
        logger.info(f"Total relationships extracted: {total_relationships}")

    except Exception as e:
        logger.error(f"Error: {e}")
        db.rollback()
        raise
    finally:
        db.close()

if __name__ == "__main__":
    main()
