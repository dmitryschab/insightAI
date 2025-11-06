"""Unit tests for DocumentProcessor"""
import pytest
from unittest.mock import MagicMock, patch, mock_open
from pathlib import Path
from app.services.document_processor import DocumentProcessor


@pytest.fixture
def mock_settings():
    """Mock settings for testing"""
    with patch('app.services.document_processor.settings') as mock:
        mock.chunk_size = 1000
        mock.chunk_overlap = 200
        yield mock


@pytest.fixture
def processor(mock_settings):
    """Create DocumentProcessor instance"""
    return DocumentProcessor()


@pytest.fixture
def mock_document():
    """Mock document object from LangChain loader"""
    doc = MagicMock()
    doc.page_content = "This is a test document content."
    doc.metadata = {"page": 1, "source": "test.pdf"}
    return doc


class TestDocumentProcessorInitialization:
    """Test DocumentProcessor initialization"""

    @pytest.mark.unit
    def test_initialization(self, processor, mock_settings):
        """Test that processor initializes with correct settings"""
        assert processor.text_splitter is not None
        # Text splitter should use settings values
        # Note: We can't directly access chunk_size due to private attributes,
        # but we can verify initialization succeeds


class TestLoadDocument:
    """Test load_document method"""

    @pytest.mark.unit
    def test_load_txt_document(self, processor):
        """Test loading .txt document"""
        with patch('app.services.document_processor.TextLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader
            mock_loader.load.return_value = [
                MagicMock(page_content="Text content", metadata={"source": "test.txt"})
            ]

            docs = processor.load_document("test.txt")

            assert len(docs) == 1
            mock_loader_class.assert_called_once_with("test.txt")
            mock_loader.load.assert_called_once()

    @pytest.mark.unit
    def test_load_pdf_document(self, processor):
        """Test loading .pdf document"""
        with patch('app.services.document_processor.PyPDFLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader
            mock_loader.load.return_value = [
                MagicMock(page_content="Page 1", metadata={"page": 0, "source": "test.pdf"}),
                MagicMock(page_content="Page 2", metadata={"page": 1, "source": "test.pdf"})
            ]

            docs = processor.load_document("test.pdf")

            assert len(docs) == 2
            mock_loader_class.assert_called_once_with("test.pdf")
            mock_loader.load.assert_called_once()

    @pytest.mark.unit
    def test_load_markdown_document(self, processor):
        """Test loading .md document"""
        with patch('app.services.document_processor.UnstructuredMarkdownLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader
            mock_loader.load.return_value = [
                MagicMock(page_content="# Markdown", metadata={"source": "test.md"})
            ]

            docs = processor.load_document("test.md")

            assert len(docs) == 1
            mock_loader_class.assert_called_once_with("test.md")

    @pytest.mark.unit
    def test_load_unsupported_file_type(self, processor):
        """Test loading unsupported file type raises error"""
        with pytest.raises(ValueError, match="Unsupported file type: .docx"):
            processor.load_document("test.docx")

    @pytest.mark.unit
    def test_load_document_error_handling(self, processor):
        """Test error handling when loading document fails"""
        with patch('app.services.document_processor.TextLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader
            mock_loader.load.side_effect = Exception("File not found")

            with pytest.raises(Exception, match="File not found"):
                processor.load_document("nonexistent.txt")

    @pytest.mark.unit
    def test_load_document_case_insensitive_extension(self, processor):
        """Test that file extension matching is case-insensitive"""
        with patch('app.services.document_processor.PyPDFLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader
            mock_loader.load.return_value = []

            # Should work with uppercase extension
            processor.load_document("TEST.PDF")
            mock_loader_class.assert_called_with("TEST.PDF")


class TestChunkDocument:
    """Test chunk_document method"""

    @pytest.mark.unit
    def test_chunk_single_document(self, processor):
        """Test chunking a single document"""
        # Create mock documents
        mock_docs = [
            MagicMock(
                page_content="This is a long text that will be chunked. " * 50,
                metadata={"page": 1, "source": "test.pdf"}
            )
        ]

        with patch.object(processor.text_splitter, 'split_documents') as mock_split:
            # Create mock chunks
            mock_chunks = [
                MagicMock(
                    page_content="Chunk 1 content",
                    metadata={"page": 1, "source": "test.pdf"}
                ),
                MagicMock(
                    page_content="Chunk 2 content",
                    metadata={"page": 1, "source": "test.pdf"}
                )
            ]
            mock_split.return_value = mock_chunks

            result = processor.chunk_document(mock_docs)

            assert len(result) == 2
            assert result[0]["content"] == "Chunk 1 content"
            assert result[0]["chunk_index"] == 0
            assert result[0]["page_number"] == 1
            assert result[0]["metadata"]["page"] == 1
            assert result[0]["metadata"]["source"] == "test.pdf"

            assert result[1]["content"] == "Chunk 2 content"
            assert result[1]["chunk_index"] == 1
            assert result[1]["page_number"] == 1

    @pytest.mark.unit
    def test_chunk_multi_page_document(self, processor):
        """Test chunking document with multiple pages"""
        mock_docs = [
            MagicMock(
                page_content="Page 1 content",
                metadata={"page": 0, "source": "test.pdf"}
            ),
            MagicMock(
                page_content="Page 2 content",
                metadata={"page": 1, "source": "test.pdf"}
            )
        ]

        with patch.object(processor.text_splitter, 'split_documents') as mock_split:
            mock_chunks = [
                MagicMock(
                    page_content="Chunk from page 1",
                    metadata={"page": 0, "source": "test.pdf"}
                ),
                MagicMock(
                    page_content="Chunk from page 2",
                    metadata={"page": 1, "source": "test.pdf"}
                )
            ]
            mock_split.return_value = mock_chunks

            result = processor.chunk_document(mock_docs)

            assert len(result) == 2
            assert result[0]["page_number"] == 0
            assert result[1]["page_number"] == 1

    @pytest.mark.unit
    def test_chunk_document_without_page_metadata(self, processor):
        """Test chunking document without page metadata (e.g., .txt files)"""
        mock_docs = [
            MagicMock(
                page_content="Text content",
                metadata={"source": "test.txt"}
            )
        ]

        with patch.object(processor.text_splitter, 'split_documents') as mock_split:
            mock_chunks = [
                MagicMock(
                    page_content="Chunk content",
                    metadata={"source": "test.txt"}
                )
            ]
            mock_split.return_value = mock_chunks

            result = processor.chunk_document(mock_docs)

            assert len(result) == 1
            assert result[0]["page_number"] is None
            assert result[0]["metadata"]["page"] is None

    @pytest.mark.unit
    def test_chunk_document_preserves_metadata(self, processor):
        """Test that chunking preserves document metadata"""
        mock_docs = [
            MagicMock(
                page_content="Content",
                metadata={"page": 5, "source": "/path/to/doc.pdf", "custom": "value"}
            )
        ]

        with patch.object(processor.text_splitter, 'split_documents') as mock_split:
            mock_chunks = [
                MagicMock(
                    page_content="Chunk",
                    metadata={"page": 5, "source": "/path/to/doc.pdf", "custom": "value"}
                )
            ]
            mock_split.return_value = mock_chunks

            result = processor.chunk_document(mock_docs)

            assert result[0]["metadata"]["source"] == "/path/to/doc.pdf"
            assert result[0]["metadata"]["page"] == 5

    @pytest.mark.unit
    def test_chunk_document_error_handling(self, processor):
        """Test error handling when chunking fails"""
        mock_docs = [MagicMock()]

        with patch.object(processor.text_splitter, 'split_documents') as mock_split:
            mock_split.side_effect = Exception("Chunking error")

            with pytest.raises(Exception, match="Chunking error"):
                processor.chunk_document(mock_docs)

    @pytest.mark.unit
    def test_chunk_empty_document_list(self, processor):
        """Test chunking empty document list"""
        with patch.object(processor.text_splitter, 'split_documents') as mock_split:
            mock_split.return_value = []

            result = processor.chunk_document([])

            assert result == []


class TestProcessDocument:
    """Test process_document end-to-end method"""

    @pytest.mark.unit
    def test_process_document_success(self, processor):
        """Test successful end-to-end document processing"""
        with patch.object(processor, 'load_document') as mock_load, \
             patch.object(processor, 'chunk_document') as mock_chunk:

            # Mock loaded documents
            mock_docs = [
                MagicMock(page_content="Content", metadata={"page": 1})
            ]
            mock_load.return_value = mock_docs

            # Mock chunks
            mock_chunks = [
                {
                    "content": "Chunk 1",
                    "chunk_index": 0,
                    "page_number": 1,
                    "metadata": {"page": 1, "source": "test.pdf", "chunk_index": 0}
                }
            ]
            mock_chunk.return_value = mock_chunks

            result = processor.process_document("test.pdf")

            assert result == mock_chunks
            mock_load.assert_called_once_with("test.pdf")
            mock_chunk.assert_called_once_with(mock_docs)

    @pytest.mark.unit
    def test_process_document_propagates_load_error(self, processor):
        """Test that process_document propagates loading errors"""
        with patch.object(processor, 'load_document') as mock_load:
            mock_load.side_effect = ValueError("Unsupported file type")

            with pytest.raises(ValueError, match="Unsupported file type"):
                processor.process_document("test.unknown")

    @pytest.mark.unit
    def test_process_document_propagates_chunk_error(self, processor):
        """Test that process_document propagates chunking errors"""
        with patch.object(processor, 'load_document') as mock_load, \
             patch.object(processor, 'chunk_document') as mock_chunk:

            mock_load.return_value = [MagicMock()]
            mock_chunk.side_effect = Exception("Chunking failed")

            with pytest.raises(Exception, match="Chunking failed"):
                processor.process_document("test.pdf")


class TestDocumentProcessorIntegration:
    """Integration tests for DocumentProcessor"""

    @pytest.mark.integration
    def test_process_pdf_with_multiple_pages(self, processor):
        """Test processing multi-page PDF"""
        with patch('app.services.document_processor.PyPDFLoader') as mock_loader_class:
            # Mock PDF loader
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader

            # Create realistic PDF documents
            mock_docs = [
                MagicMock(
                    page_content="Page 1: Introduction to machine learning. " * 100,
                    metadata={"page": 0, "source": "ml_guide.pdf"}
                ),
                MagicMock(
                    page_content="Page 2: Supervised learning algorithms. " * 100,
                    metadata={"page": 1, "source": "ml_guide.pdf"}
                )
            ]
            mock_loader.load.return_value = mock_docs

            # Process document (will use real text splitter)
            result = processor.process_document("ml_guide.pdf")

            # Verify chunks were created
            assert len(result) > 0
            # All chunks should have required fields
            for chunk in result:
                assert "content" in chunk
                assert "chunk_index" in chunk
                assert "page_number" in chunk
                assert "metadata" in chunk
                assert chunk["metadata"]["source"] == "ml_guide.pdf"

    @pytest.mark.integration
    def test_chunk_size_configuration(self, processor, mock_settings):
        """Test that chunk size setting is respected"""
        # Set a very small chunk size
        mock_settings.chunk_size = 50
        mock_settings.chunk_overlap = 10

        # Create new processor with small chunks
        small_processor = DocumentProcessor()

        with patch('app.services.document_processor.TextLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader

            # Create document with long content
            long_content = "This is a sentence. " * 50
            mock_loader.load.return_value = [
                MagicMock(page_content=long_content, metadata={"source": "test.txt"})
            ]

            result = small_processor.process_document("test.txt")

            # With small chunk size, should create multiple chunks
            assert len(result) > 1

    @pytest.mark.integration
    def test_metadata_preservation_through_pipeline(self, processor):
        """Test that metadata is preserved through load and chunk pipeline"""
        with patch('app.services.document_processor.PyPDFLoader') as mock_loader_class:
            mock_loader = MagicMock()
            mock_loader_class.return_value = mock_loader

            source_path = "/documents/important.pdf"
            mock_loader.load.return_value = [
                MagicMock(
                    page_content="Content",
                    metadata={"page": 42, "source": source_path}
                )
            ]

            result = processor.process_document("important.pdf")

            # Verify all chunks preserve metadata
            for chunk in result:
                assert chunk["metadata"]["source"] == source_path
                assert chunk["page_number"] == 42
                assert "chunk_index" in chunk["metadata"]
