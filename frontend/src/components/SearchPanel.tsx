import React, { useState } from 'react';
import './SearchPanel.css';
import { Document, SearchResult } from '../types';
import { searchService } from '../services/searchService';

interface SearchPanelProps {
  documents: Document[];
}

const SearchPanel: React.FC<SearchPanelProps> = ({ documents }) => {
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState<string>('');
  const [results, setResults] = useState<SearchResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedDocument, setSelectedDocument] = useState<string>('');
  const [topK, setTopK] = useState(5);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!query.trim()) {
      alert('Please enter a search query');
      return;
    }

    try {
      setLoading(true);
      setAnswer('');
      setResults([]);

      const response = await searchService.answer({
        query,
        topK,
        documentId: selectedDocument || undefined,
        provider: 'ollama',
      });

      setAnswer(response.answer);
      setResults(response.sources);
    } catch (error) {
      console.error('Search error:', error);
      alert('Failed to generate answer. Make sure documents are processed.');
    } finally {
      setLoading(false);
    }
  };

  const getDocumentName = (docId: string): string => {
    const doc = documents.find((d) => d.id === docId);
    return doc ? doc.fileName : 'Unknown';
  };

  return (
    <div className="search-panel">
      <form onSubmit={handleSearch} className="search-form">
        <div className="form-group">
          <label htmlFor="query">Ask a question:</label>
          <textarea
            id="query"
            className="search-input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="e.g., What are the main points discussed in the documents?"
            rows={3}
          />
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="document">Filter by document:</label>
            <select
              id="document"
              className="select-input"
              value={selectedDocument}
              onChange={(e) => setSelectedDocument(e.target.value)}
            >
              <option value="">All documents</option>
              {documents
                .filter((doc) => doc.status === 'completed')
                .map((doc) => (
                  <option key={doc.id} value={doc.id}>
                    {doc.fileName}
                  </option>
                ))}
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="topK">Results:</label>
            <input
              type="number"
              id="topK"
              className="number-input"
              value={topK}
              onChange={(e) => setTopK(parseInt(e.target.value))}
              min={1}
              max={20}
            />
          </div>
        </div>

        <button type="submit" className="search-button" disabled={loading}>
          {loading ? 'Searching...' : '🔍 Search'}
        </button>
      </form>

      {answer && (
        <div className="answer-section">
          <h3>Answer</h3>
          <div className="answer-box">
            <p className="answer-text">{answer}</p>
          </div>
        </div>
      )}

      {results.length > 0 && (
        <div className="search-results">
          <h3>Sources ({results.length})</h3>
          {results.map((result, index) => (
            <div key={result.chunkId} className="result-card">
              <div className="result-header">
                <span className="result-index">#{index + 1}</span>
                <span className="result-similarity">
                  {(result.similarity * 100).toFixed(1)}% match
                </span>
              </div>
              <p className="result-source">
                From: {getDocumentName(result.documentId)} (chunk{' '}
                {result.chunkIndex})
              </p>
              <p className="result-content">{result.content}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default SearchPanel;
