import React, { useState } from 'react';
import { Document, Page, pdfjs } from 'react-pdf';
import 'react-pdf/dist/esm/Page/AnnotationLayer.css';
import 'react-pdf/dist/esm/Page/TextLayer.css';
import './PDFViewer.css';

// Configure PDF.js worker
pdfjs.GlobalWorkerOptions.workerSrc = `//cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjs.version}/pdf.worker.min.js`;

interface PDFViewerProps {
  documentId: string;
  filename: string;
  pageNumber?: number;
  onClose: () => void;
}

const PDFViewer: React.FC<PDFViewerProps> = ({
  documentId,
  filename,
  pageNumber = 1,
  onClose,
}) => {
  const [numPages, setNumPages] = useState<number | null>(null);
  const [currentPage, setCurrentPage] = useState(pageNumber || 1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [scale, setScale] = useState(1.0);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);

  const pdfUrl = `http://localhost:5000/api/documents/${documentId}/view`;

  // Fetch PDF and create a Blob URL to avoid Web Worker detachment issues
  React.useEffect(() => {
    let currentBlobUrl: string | null = null;

    const fetchPDF = async () => {
      try {
        console.log('===== PDF FETCH START =====');
        console.log('Document ID:', documentId);
        console.log('PDF URL:', pdfUrl);

        setLoading(true);
        setError(null);
        setBlobUrl(null);

        console.log('Fetching PDF from URL...');
        const response = await fetch(pdfUrl);
        console.log('Response status:', response.status);
        console.log('Response headers:', Object.fromEntries(response.headers.entries()));

        if (!response.ok) {
          throw new Error(`HTTP error! status: ${response.status}`);
        }

        console.log('Converting to blob...');
        const blob = await response.blob();
        console.log('Blob size:', blob.size, 'bytes');
        console.log('Blob type:', blob.type);

        // Create a Blob URL instead of passing raw buffer
        // This avoids Worker detachment issues with react-pdf
        const url = URL.createObjectURL(blob);
        console.log('Blob URL created:', url);
        currentBlobUrl = url;
        setBlobUrl(url);
        console.log('PDF blob URL set successfully');
        console.log('===== PDF FETCH SUCCESS =====');
      } catch (err) {
        console.error('===== PDF FETCH ERROR =====');
        console.error('Error type:', err instanceof Error ? err.constructor.name : typeof err);
        console.error('Error message:', err instanceof Error ? err.message : String(err));
        console.error('Full error:', err);
        setError(err instanceof Error ? err.message : 'Failed to fetch PDF');
        setLoading(false);
      }
    };

    fetchPDF();

    // Cleanup: revoke the blob URL when component unmounts
    return () => {
      if (currentBlobUrl) {
        URL.revokeObjectURL(currentBlobUrl);
        console.log('Blob URL revoked');
      }
    };
  }, [documentId, pdfUrl]);

  // Sync currentPage with pageNumber prop changes
  React.useEffect(() => {
    if (pageNumber) {
      setCurrentPage(pageNumber);
    }
  }, [pageNumber]);

  function onDocumentLoadSuccess({ numPages }: { numPages: number }) {
    setNumPages(numPages);
    setLoading(false);
    // Ensure we're on the correct page after document loads
    if (pageNumber && pageNumber <= numPages) {
      setCurrentPage(pageNumber);
    }
  }

  function onDocumentLoadError(error: Error) {
    console.error('Error loading PDF:', error);
    console.error('PDF URL:', pdfUrl);
    console.error('Document ID:', documentId);
    setError(`Failed to load PDF: ${error.message}`);
    setLoading(false);
  }

  // Configure options for PDF.js - memoized to prevent unnecessary re-renders
  const options = React.useMemo(() => ({
    cMapUrl: `https://unpkg.com/pdfjs-dist@${pdfjs.version}/cmaps/`,
    cMapPacked: true,
    standardFontDataUrl: `https://unpkg.com/pdfjs-dist@${pdfjs.version}/standard_fonts/`,
  }), []);

  const goToPrevPage = React.useCallback(() => {
    setCurrentPage((prev) => Math.max(prev - 1, 1));
  }, []);

  const goToNextPage = React.useCallback(() => {
    setCurrentPage((prev) => Math.min(prev + 1, numPages || prev));
  }, [numPages]);

  const zoomIn = React.useCallback(() => {
    setScale((prev) => Math.min(prev + 0.2, 2.0));
  }, []);

  const zoomOut = React.useCallback(() => {
    setScale((prev) => Math.max(prev - 0.2, 0.5));
  }, []);

  const goToPage = React.useCallback((pageNum: number) => {
    if (pageNum >= 1 && pageNum <= (numPages || 1)) {
      setCurrentPage(pageNum);
    }
  }, [numPages]);

  // Handle keyboard navigation (ESC, arrows) and page input focus
  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't override if user is typing in the page input
      if (document.activeElement instanceof HTMLInputElement) {
        return;
      }

      if (e.key === 'Escape') {
        onClose();
      } else if (e.key === 'ArrowDown' || e.key === 'ArrowRight') {
        goToNextPage();
        e.preventDefault();
      } else if (e.key === 'ArrowUp' || e.key === 'ArrowLeft') {
        goToPrevPage();
        e.preventDefault();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose, goToNextPage, goToPrevPage]);

  return (
    <div className="pdf-viewer-overlay" onClick={onClose}>
      <div className="pdf-viewer-modal" onClick={(e) => e.stopPropagation()}>
        <div className="pdf-viewer-header">
          <div className="pdf-viewer-title">
            <span className="pdf-icon">📄</span>
            <h3>{filename}</h3>
            {numPages && (
              <span className="page-indicator">
                Page {currentPage} of {numPages}
              </span>
            )}
          </div>
          <button className="close-button" onClick={onClose}>
            ✕
          </button>
        </div>

        <div className="pdf-viewer-content">
          {loading && (
            <div className="pdf-loader">
              <div className="spinner"></div>
              <p>Loading PDF...</p>
            </div>
          )}

          {error && (
            <div className="pdf-error">
              <p>{error}</p>
              <a
                href={`http://localhost:5000/api/documents/${documentId}/download`}
                download={filename}
                className="download-link"
              >
                Download PDF instead
              </a>
            </div>
          )}

          {!error && blobUrl && (
            <div className="pdf-document-container">
              <Document
                file={blobUrl}
                options={options}
                onLoadSuccess={onDocumentLoadSuccess}
                onLoadError={onDocumentLoadError}
                loading={<div className="pdf-loader"><div className="spinner"></div></div>}
              >
                <Page
                  pageNumber={currentPage}
                  scale={scale}
                  renderTextLayer={true}
                  renderAnnotationLayer={true}
                />
              </Document>
            </div>
          )}
        </div>

        <div className="pdf-viewer-footer">
          <div className="pdf-controls">
            <button
              onClick={goToPrevPage}
              disabled={currentPage <= 1}
              className="nav-button"
              title="Previous page"
            >
              ◄
            </button>
            <input
              type="number"
              min="1"
              max={numPages || 1}
              value={currentPage}
              onChange={(e) => goToPage(parseInt(e.target.value) || 1)}
              className="page-input"
              title="Jump to page"
            />
            <span className="page-info">
              / {numPages || '?'}
            </span>
            <button
              onClick={goToNextPage}
              disabled={currentPage >= (numPages || 1)}
              className="nav-button"
              title="Next page"
            >
              ►
            </button>
            <div className="zoom-controls">
              <button
                onClick={zoomOut}
                disabled={scale <= 0.5}
                className="zoom-button"
                title="Zoom out"
              >
                -
              </button>
              <span className="zoom-level">{Math.round(scale * 100)}%</span>
              <button
                onClick={zoomIn}
                disabled={scale >= 2.0}
                className="zoom-button"
                title="Zoom in"
              >
                +
              </button>
            </div>
          </div>
          <a
            href={`http://localhost:5000/api/documents/${documentId}/download`}
            download={filename}
            className="download-button"
          >
            ⬇️ Download
          </a>
        </div>
      </div>
    </div>
  );
};

export default PDFViewer;
