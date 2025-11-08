import React from 'react';
import './DocumentList.css';
import { Document } from '../types';

interface DocumentListProps {
  documents: Document[];
  loading: boolean;
  onDelete: (id: string) => void;
  onRefresh: () => void;
  onViewGraph?: (documentId: string) => void;
}

const DocumentList: React.FC<DocumentListProps> = ({
  documents,
  loading,
  onDelete,
  onRefresh,
  onViewGraph,
}) => {
  const formatFileSize = (bytes: number): string => {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(2) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
  };

  const formatDate = (dateString: string): string => {
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
  };

  const getStatusBadge = (status: string) => {
    const statusClasses: { [key: string]: string } = {
      pending: 'status-pending',
      processing: 'status-processing',
      completed: 'status-completed',
      failed: 'status-failed',
    };
    return (
      <span className={`status-badge ${statusClasses[status]}`}>
        {status}
      </span>
    );
  };

  if (loading && documents.length === 0) {
    return (
      <div className="loading-container">
        <div className="spinner"></div>
        <p>Loading documents...</p>
      </div>
    );
  }

  return (
    <div className="document-list">
      <div className="list-header">
        <button className="refresh-button" onClick={onRefresh}>
          ↻ Refresh
        </button>
      </div>

      {documents.length === 0 ? (
        <div className="empty-state">
          <p>No documents uploaded yet</p>
          <p className="empty-hint">Upload your first document to get started</p>
        </div>
      ) : (
        <div className="documents">
          {documents.map((doc) => (
            <div key={doc.id} className="document-card">
              <div className="document-header">
                <h3 className="document-name">{doc.fileName}</h3>
                {getStatusBadge(doc.status)}
              </div>

              <div className="document-details">
                <p>
                  <strong>Size:</strong> {formatFileSize(doc.fileSize)}
                </p>
                <p>
                  <strong>Uploaded:</strong> {formatDate(doc.uploadedAt)}
                </p>
                {doc.status === 'completed' && (
                  <p>
                    <strong>Chunks:</strong> {doc.chunkCount}
                  </p>
                )}
              </div>

              <div className="document-actions">
                {doc.status === 'processed' && onViewGraph && (
                  <button
                    className="graph-button"
                    onClick={() => onViewGraph(doc.id)}
                    title="View entity-relationship graph"
                  >
                    📊 Graph
                  </button>
                )}
                <button
                  className="delete-button"
                  onClick={() => {
                    if (window.confirm('Delete this document?')) {
                      onDelete(doc.id);
                    }
                  }}
                >
                  🗑️ Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default DocumentList;
