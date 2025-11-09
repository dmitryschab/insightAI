import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import DocumentUpload from '../components/DocumentUpload';
import DocumentList from '../components/DocumentList';
import SearchPanel from '../components/SearchPanel';
import AgentChat from '../components/AgentChat';
import { Document } from '../types';
import { documentService } from '../services/documentService';
import '../styles/DocumentsPage.css';

function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    loadDocuments();
  }, []);

  const loadDocuments = async () => {
    try {
      setLoading(true);
      const docs = await documentService.getDocuments();
      setDocuments(docs);
      setError(null);
    } catch (err) {
      setError('Failed to load documents');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleDocumentUpload = async (file: File) => {
    try {
      await documentService.uploadDocument(file);
      await loadDocuments();
    } catch (err) {
      setError('Failed to upload document');
      console.error(err);
    }
  };

  const handleDocumentDelete = async (id: string) => {
    try {
      await documentService.deleteDocument(id);
      await loadDocuments();
    } catch (err) {
      setError('Failed to delete document');
      console.error(err);
    }
  };

  const handleViewGraph = () => {
    navigate('/graph');
  };

  return (
    <div className="documents-page">
      <header className="documents-header">
        <div className="header-content">
          <h1>InsightAI</h1>
          <p>AI-Powered Document Intelligence Platform</p>
        </div>
        <nav className="header-nav">
          <a href="/documents" className="nav-link active">Documents</a>
          <button className="nav-button" onClick={handleViewGraph}>
            📊 Knowledge Graph
          </button>
        </nav>
      </header>

      <main className="documents-main">
        {error && (
          <div className="error-banner">
            {error}
            <button onClick={() => setError(null)}>×</button>
          </div>
        )}

        <div className="grid-container">
          <div className="upload-section">
            <h2>Upload Documents</h2>
            <DocumentUpload onUpload={handleDocumentUpload} />
          </div>

          <div className="documents-section">
            <div className="section-header">
              <h2>Your Documents</h2>
              <div className="document-stats">
                {documents.length > 0 && (
                  <span className="stat-badge">{documents.length} documents</span>
                )}
              </div>
            </div>
            <DocumentList
              documents={documents}
              loading={loading}
              onDelete={handleDocumentDelete}
              onRefresh={loadDocuments}
            />
          </div>

          <div className="search-section">
            <h2>Search & Ask Questions</h2>
            <SearchPanel documents={documents} />
          </div>

          <div className="agent-section">
            <h2>AI Agent Chat</h2>
            <AgentChat />
          </div>
        </div>
      </main>
    </div>
  );
}

export default DocumentsPage;
