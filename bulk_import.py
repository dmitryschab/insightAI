#!/usr/bin/env python3
"""
Bulk Import Script for InsightAI
Extracts ZIP file with multiple courses and uploads all supported documents.
For Windows: handles PDF and DOCX conversion to PDF.
"""

import os
import sys
import zipfile
import tempfile
import shutil
import logging
from pathlib import Path
from typing import List, Tuple
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s'
)
logger = logging.getLogger(__name__)


class BulkImporter:
    """Handles extraction and uploading of documents from ZIP archives."""

    SUPPORTED_FORMATS = {'.pdf', '.docx', '.doc'}
    UPLOAD_TIMEOUT = 1200  # 20 minutes

    def __init__(self, zip_path: str, backend_url: str = "http://localhost:8000/api/documents/upload", max_workers: int = 1):
        """
        Initialize importer.

        Args:
            zip_path: Path to ZIP file
            backend_url: Backend upload endpoint
            max_workers: Max concurrent uploads (1 for stability, increase if needed)
        """
        self.zip_path = Path(zip_path)
        self.backend_url = backend_url
        self.max_workers = max_workers
        self.temp_dir = None
        self.stats = {
            'total_files': 0,
            'pdfs': 0,
            'docx': 0,
            'uploaded': 0,
            'failed': 0,
            'skipped': 0,
            'by_course': {}
        }

    def __enter__(self):
        """Context manager entry."""
        self.temp_dir = tempfile.mkdtemp(prefix="insightai_import_")
        logger.info(f"Created temp directory: {self.temp_dir}")
        return self

    def __exit__(self, *args):
        """Context manager exit - cleanup."""
        if self.temp_dir and os.path.exists(self.temp_dir):
            logger.info("Cleaning up temporary files...")
            shutil.rmtree(self.temp_dir, ignore_errors=True)

    def extract_zip(self) -> Path:
        """
        Extract ZIP file to temporary directory.

        Returns:
            Path to extracted directory
        """
        if not self.zip_path.exists():
            raise FileNotFoundError(f"ZIP file not found: {self.zip_path}")

        logger.info(f"Extracting ZIP: {self.zip_path.name}")

        with zipfile.ZipFile(self.zip_path, 'r') as zip_ref:
            zip_ref.extractall(self.temp_dir)

        # Find the extracted folder (might be inside a subfolder)
        extracted_items = list(Path(self.temp_dir).iterdir())
        if len(extracted_items) == 1 and extracted_items[0].is_dir():
            extract_root = extracted_items[0]
        else:
            extract_root = Path(self.temp_dir)

        logger.info(f"Extracted to: {extract_root}")
        return extract_root

    def find_documents(self, root_dir: Path) -> List[Tuple[Path, str]]:
        """
        Recursively find all supported document files.

        Returns:
            List of (file_path, course_name) tuples
        """
        documents = []

        for file_path in root_dir.rglob('*'):
            if not file_path.is_file():
                continue

            if file_path.suffix.lower() not in self.SUPPORTED_FORMATS:
                continue

            # Extract course name from path (first folder level)
            try:
                relative_path = file_path.relative_to(root_dir)
                parts = relative_path.parts
                course_name = parts[0] if len(parts) > 0 else "Unknown"
            except ValueError:
                course_name = "Unknown"

            documents.append((file_path, course_name))
            self.stats['total_files'] += 1

            # Track by format
            if file_path.suffix.lower() == '.pdf':
                self.stats['pdfs'] += 1
            elif file_path.suffix.lower() in {'.docx', '.doc'}:
                self.stats['docx'] += 1

        logger.info(f"Found {self.stats['pdfs']} PDFs + {self.stats['docx']} DOCX files = {len(documents)} total")
        return sorted(documents)

    def convert_docx_to_pdf(self, docx_path: Path) -> Path:
        """
        Convert DOCX to PDF using python-docx and reportlab.
        Falls back to keeping original if conversion fails.

        Returns:
            Path to PDF file (converted or original DOCX as fallback)
        """
        try:
            # Try importing required libraries
            try:
                from docx import Document
                from docx.shared import Inches, Pt
                from reportlab.lib.pagesizes import letter
                from reportlab.lib.styles import getSampleStyleSheet
                from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
                from reportlab.lib.units import inch
            except ImportError:
                logger.warning(f"python-docx/reportlab not installed. Skipping DOCX conversion.")
                logger.warning(f"Install: pip install python-docx reportlab")
                return None

            output_pdf = docx_path.with_suffix('.pdf')

            # Load DOCX
            doc = Document(docx_path)

            # Create PDF
            pdf = SimpleDocTemplate(str(output_pdf), pagesize=letter)
            story = []
            styles = getSampleStyleSheet()

            for para in doc.paragraphs:
                if para.text.strip():
                    story.append(Paragraph(para.text, styles['BodyText']))
                    story.append(Spacer(1, 0.2 * inch))

            pdf.build(story)
            logger.info(f"✓ Converted DOCX: {docx_path.name}")
            return output_pdf

        except Exception as e:
            logger.warning(f"Could not convert {docx_path.name}: {e}")
            return None

    def upload_document(self, file_path: Path, course_name: str) -> bool:
        """
        Upload single document to backend.

        Returns:
            True if successful
        """
        if not file_path.exists():
            logger.error(f"File not found: {file_path}")
            self.stats['failed'] += 1
            return False

        filename = file_path.name
        file_size_mb = file_path.stat().st_size / (1024 * 1024)

        try:
            with open(file_path, 'rb') as f:
                files = {'file': (filename, f, 'application/pdf')}
                response = requests.post(
                    self.backend_url,
                    files=files,
                    timeout=self.UPLOAD_TIMEOUT
                )

            if response.status_code == 200:
                result = response.json()
                doc_id = result.get('id', 'unknown')
                chunks = result.get('chunkCount', 0)
                status = result.get('status', 'unknown')
                logger.info(f"✅ [{course_name}] {filename} ({file_size_mb:.1f}MB) - Status: {status} | Chunks: {chunks}")

                self.stats['uploaded'] += 1
                self.stats['by_course'][course_name] = self.stats['by_course'].get(course_name, 0) + 1
                return True
            else:
                logger.error(f"❌ [{course_name}] {filename} - HTTP {response.status_code}")
                try:
                    error_detail = response.json().get('detail', 'Unknown error')
                    logger.error(f"   Error: {error_detail}")
                except:
                    pass
                self.stats['failed'] += 1
                return False

        except requests.Timeout:
            logger.error(f"❌ [{course_name}] {filename} - Upload timeout (>20 min)")
            self.stats['failed'] += 1
            return False
        except Exception as e:
            logger.error(f"❌ [{course_name}] {filename} - Upload failed: {e}")
            self.stats['failed'] += 1
            return False

    def run(self):
        """
        Execute the full import process.
        """
        try:
            # Step 1: Extract
            extract_root = self.extract_zip()

            # Step 2: Find documents
            documents = self.find_documents(extract_root)
            if not documents:
                logger.warning("No documents found!")
                return

            # Step 3: Prepare documents (PDFs are ready, convert DOCX if possible)
            logger.info(f"\n📋 Preparing {len(documents)} documents for upload...")
            logger.info("=" * 80)

            prepared_docs = []
            for file_path, course_name in documents:
                suffix = file_path.suffix.lower()

                if suffix == '.pdf':
                    # Already PDF
                    prepared_docs.append((file_path, course_name))
                elif suffix in {'.docx', '.doc'}:
                    # Try to convert
                    logger.info(f"Converting: {file_path.name}")
                    pdf_path = self.convert_docx_to_pdf(file_path)
                    if pdf_path:
                        prepared_docs.append((pdf_path, course_name))
                    else:
                        logger.warning(f"Skipping: {file_path.name} (conversion failed)")
                        self.stats['skipped'] += 1

            logger.info(f"\n🚀 Uploading {len(prepared_docs)} documents to {self.backend_url}")
            logger.info("=" * 80)

            # Step 4: Upload
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = {
                    executor.submit(self.upload_document, path, course): i
                    for i, (path, course) in enumerate(prepared_docs, 1)
                }

                for future in as_completed(futures):
                    try:
                        future.result()
                    except Exception as e:
                        logger.error(f"Upload task failed: {e}")
                        self.stats['failed'] += 1

        except Exception as e:
            logger.error(f"Fatal error: {e}", exc_info=True)

    def print_summary(self):
        """Print import summary."""
        logger.info("\n" + "=" * 80)
        logger.info("📊 IMPORT SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Total found:      {self.stats['total_files']} files")
        logger.info(f"  ├─ PDFs:        {self.stats['pdfs']}")
        logger.info(f"  └─ DOCX:        {self.stats['docx']}")
        logger.info(f"\n✅ Uploaded:      {self.stats['uploaded']}")
        logger.info(f"❌ Failed:        {self.stats['failed']}")
        logger.info(f"⏭️  Skipped:       {self.stats['skipped']}")

        if self.stats['by_course']:
            logger.info(f"\n🎓 Top Courses by Document Count:")
            top_courses = sorted(self.stats['by_course'].items(), key=lambda x: -x[1])[:15]
            for course, count in top_courses:
                course_short = course if len(course) <= 60 else course[:57] + "..."
                logger.info(f"   • {course_short}: {count} docs")

        logger.info("=" * 80)


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        print("Usage: python bulk_import.py <zip_file> [backend_url] [max_workers]")
        print("\nExample:")
        print("  python bulk_import.py '2025-11-08 data export.zip'")
        print("  python bulk_import.py '2025-11-08 data export.zip' http://localhost:8000/api/documents/upload 1")
        sys.exit(1)

    zip_file = sys.argv[1]
    backend_url = sys.argv[2] if len(sys.argv) > 2 else "http://localhost:8000/api/documents/upload"
    max_workers = int(sys.argv[3]) if len(sys.argv) > 3 else 1

    logger.info("🚀 InsightAI Bulk Import from ZIP")
    logger.info("=" * 80)
    logger.info(f"ZIP File: {zip_file}")
    logger.info(f"Backend:  {backend_url}")
    logger.info(f"Workers:  {max_workers}")
    logger.info("=" * 80 + "\n")

    with BulkImporter(zip_file, backend_url, max_workers) as importer:
        importer.run()
        importer.print_summary()

    logger.info("\n✨ Import process complete!")


if __name__ == '__main__':
    main()
