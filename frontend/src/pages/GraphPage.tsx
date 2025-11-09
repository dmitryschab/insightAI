import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import GraphVisualization from '../components/GraphVisualization';
import { graphService, GraphData } from '../services/graphService';
import '../styles/GraphPage.css';

const GraphPage: React.FC = () => {
  const navigate = useNavigate();
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [minConfidence, setMinConfidence] = useState(0.5);
  const [maxNodes, setMaxNodes] = useState(500);

  useEffect(() => {
    loadGraphData();
  }, [minConfidence, maxNodes]);

  const loadGraphData = async () => {
    try {
      setLoading(true);
      setError(null);

      // Fetch unified knowledge graph from backend
      const data = await graphService.getAllGraphData(minConfidence, maxNodes);
      setGraphData(data);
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
    link.download = `knowledge-graph-${new Date().toISOString().split('T')[0]}.json`;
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
          <h1>Knowledge Graph</h1>
          <p className="document-name">All Documents</p>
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
            <span>📚 {graphData.stats.total_documents} documents</span>
          </div>
        </div>
      )}
    </div>
  );
};

export default GraphPage;
