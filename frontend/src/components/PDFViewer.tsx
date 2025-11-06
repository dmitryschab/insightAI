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
  const [pdfData, setPdfData] = useState<Uint8Array | null>(null);

  const pdfUrl = `http://localhost:5000/api/documents/${documentId}/view`;

  // Fetch PDF as blob/arraybuffer to avoid URL loading issues
  React.useEffect(() => {
    const fetchPDF = async () => {
      try {
        console.log('===== PDF FETCH START =====');
        console.log('Document ID:', documentId);
        console.log('PDF URL:', pdfUrl);

        setLoading(true);
        setError(null);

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

        console.log('Converting to ArrayBuffer...');
        const arrayBuffer = await blob.arrayBuffer();
        console.log('ArrayBuffer size:', arrayBuffer.byteLength, 'bytes');

        // Create a proper copy of the ArrayBuffer to avoid detached buffer issues with Web Workers
        // We create a new Uint8Array from the arrayBuffer, then make an explicit copy of it
        const uint8View = new Uint8Array(arrayBuffer);
        const uint8Copy = new Uint8Array(uint8View.length);
        uint8Copy.set(uint8View);
        console.log('Uint8Array copy created, size:', uint8Copy.length, 'bytes');
        setPdfData(uint8Copy);
        console.log('PDF data set successfully');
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

  // Configure options for PDF.js
  const options = {
    cMapUrl: `https://unpkg.com/pdfjs-dist@${pdfjs.version}/cmaps/`,
    cMapPacked: true,
    standardFontDataUrl: `https://unpkg.com/pdfjs-dist@${pdfjs.version}/standard_fonts/`,
  };

  const goToPrevPage = () => {
    setCurrentPage((prev) => Math.max(prev - 1, 1));
  };

  const goToNextPage = () => {
    setCurrentPage((prev) => Math.min(prev + 1, numPages || prev));
  };

  const zoomIn = () => {
    setScale((prev) => Math.min(prev + 0.2, 2.0));
  };

  const zoomOut = () => {
    setScale((prev) => Math.max(prev - 0.2, 0.5));
  };

  // Handle ESC key to close
  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [onClose]);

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

          {!error && pdfData && (
            <div className="pdf-document-container">
              <Document
                file={{ data: pdfData }}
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
            <span className="page-info">
              {currentPage} / {numPages || '?'}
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
