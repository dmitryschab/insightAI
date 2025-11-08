import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import GraphVisualization from '../components/GraphVisualization';
import { documentService } from '../services/documentService';
import '../styles/GraphPage.css';

interface GraphData {
  document_id: string;
  nodes: Array<{
    id: string;
    label: string;
    title: string;
    type: string;
    color: string;
    font: { size: number };
    size: number;
  }>;
  edges: Array<{
    from: string;
    to: string;
    label: string;
    title: string;
    value: number;
    width: number;
    color: { color: string };
    font: { size: number };
  }>;
  stats: {
    total_entities: number;
    total_relationships: number;
    entity_types: Record<string, number>;
  };
}

const GraphPage: React.FC = () => {
  const { documentId } = useParams<{ documentId: string }>();
  const navigate = useNavigate();
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [document, setDocument] = useState<any>(null);
  const [minConfidence, setMinConfidence] = useState(0.5);
  const [maxNodes, setMaxNodes] = useState(200);

  useEffect(() => {
    if (!documentId) {
      setError('No document ID provided');
      return;
    }

    loadGraphData();
  }, [documentId, minConfidence, maxNodes]);

  const loadGraphData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch graph data from backend
      const response = await fetch(
        `/api/graphs/document/${documentId}?min_confidence=${minConfidence}&max_nodes=${maxNodes}`
      );

      if (!response.ok) {
        throw new Error(`Failed to load graph: ${response.statusText}`);
      }

      const data = await response.json();
      setGraphData(data);

      // Also load document info for display
      try {
        const docs = await documentService.getDocuments();
        const doc = docs.find((d) => d.id === documentId);
        setDocument(doc);
      } catch (err) {
        console.error('Failed to load document info:', err);
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'Unknown error';
      setError(message);
      console.error('Error loading graph:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleNodeClick = (nodeId: string) => {
    console.log('Clicked node:', nodeId);
    // Could expand to show node neighborhood or details
  };

  const handleExport = () => {
    if (!graphData) return;

    const dataStr = JSON.stringify(graphData, null, 2);
    const dataBlob = new Blob([dataStr], { type: 'application/json' });
    const url = URL.createObjectURL(dataBlob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `graph-${documentId}-${new Date().toISOString().split('T')[0]}.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="graph-page">
      <div className="graph-page-header">
        <button className="back-button" onClick={() => navigate('/documents')}>
          ← Back to Documents
        </button>

        <div className="page-title">
          <h1>Entity-Relationship Graph</h1>
          {document && <p className="document-name">{document.fileName}</p>}
        </div>

        <div className="controls">
          <div className="control-group">
            <label htmlFor="confidence">Min Confidence:</label>
            <input
              id="confidence"
              type="range"
              min="0"
              max="1"
              step="0.1"
              value={minConfidence}
              onChange={(e) => setMinConfidence(parseFloat(e.target.value))}
            />
            <span>{minConfidence.toFixed(1)}</span>
          </div>

          <div className="control-group">
            <label htmlFor="max-nodes">Max Nodes:</label>
            <select
              id="max-nodes"
              value={maxNodes}
              onChange={(e) => setMaxNodes(parseInt(e.target.value))}
            >
              <option value={50}>50</option>
              <option value={100}>100</option>
              <option value={200}>200</option>
              <option value={500}>500</option>
              <option value={1000}>1000</option>
            </select>
          </div>

          <button className="export-button" onClick={handleExport} disabled={!graphData}>
            📥 Export JSON
          </button>

          <button className="refresh-button" onClick={loadGraphData} disabled={loading}>
            {loading ? '⟳ Loading...' : '🔄 Refresh'}
          </button>
        </div>
      </div>

      <div className="graph-page-content">
        {error && (
          <div className="error-message">
            <p>⚠️ Error: {error}</p>
            <button onClick={loadGraphData}>Retry</button>
          </div>
        )}

        {graphData && (
          <GraphVisualization
            data={graphData}
            onNodeClick={handleNodeClick}
            loading={loading}
          />
        )}

        {loading && !graphData && (
          <div className="loading-placeholder">
            <div className="spinner"></div>
            <p>Loading graph data...</p>
          </div>
        )}
      </div>

      {graphData && (
        <div className="graph-footer">
          <div className="stats-summary">
            <span>📊 {graphData.stats.total_entities} entities</span>
            <span>🔗 {graphData.stats.total_relationships} relationships</span>
            <span>📈 Density: {(graphData.stats.total_relationships / graphData.stats.total_entities).toFixed(2)}</span>
          </div>
        </div>
      )}
    </div>
  );
};

export default GraphPage;
