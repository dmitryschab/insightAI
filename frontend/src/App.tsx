import React, { useState, useEffect } from 'react';
import './App.css';
import DocumentUpload from './components/DocumentUpload';
import DocumentList from './components/DocumentList';
import SearchPanel from './components/SearchPanel';
import AgentChat from './components/AgentChat';
import { Document } from './types';
import { documentService } from './services/documentService';

function App() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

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

  return (
    <div className="App">
      <header className="App-header">
        <h1>InsightAI</h1>
        <p>AI-Powered Document Intelligence Platform</p>
      </header>

      <main className="App-main">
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
            <h2>Your Documents</h2>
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

export default App;
