import React, { useEffect, useRef, useState } from 'react';
import { Network, Options } from 'vis-network';
import 'vis-network/styles/vis-network.css';
import './GraphVisualization.css';

interface GraphNode {
  id: string;
  label: string;
  title: string;
  type: string;
  color: string;
  font: { size: number };
  size: number;
  borderWidth?: number;
}

interface GraphEdge {
  from: string;
  to: string;
  label: string;
  title: string;
  value: number;
  width: number;
  color: { color: string };
  font: { size: number };
}

interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: {
    total_entities: number;
    total_relationships: number;
    entity_types?: Record<string, number>;
  };
}

interface GraphVisualizationProps {
  data: GraphData;
  onNodeClick?: (nodeId: string) => void;
  loading?: boolean;
}

const GraphVisualization: React.FC<GraphVisualizationProps> = ({
  data,
  onNodeClick,
  loading = false,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const networkRef = useRef<Network | null>(null);
  const [selectedNode, setSelectedNode] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || !data.nodes.length) return;

    // Prepare data for Vis Network
    const nodes = data.nodes.map((node) => ({
      ...node,
      physics: true,
    }));

    const edges = data.edges.map((edge) => ({
      ...edge,
      smooth: { type: 'continuous' },
      arrows: 'to',
    }));

    // Network options
    const options: Options = {
      physics: {
        enabled: true,
        solver: 'forceAtlas2Based',
        forceAtlas2Based: {
          gravitationalConstant: -26,
          centralGravity: 0.005,
          springLength: 200,
          springConstant: 0.08,
        },
        max_velocity: 50,
        stabilization: { iterations: 200 },
        timestep: 0.35,
        adaptiveTimestep: true,
      },
      interaction: {
        navigationButtons: true,
        keyboard: true,
        zoomView: true,
        dragView: true,
      },
      plugins: {
        clustering: true,
      },
    };

    // Create network
    const networkData = { nodes, edges };
    networkRef.current = new Network(containerRef.current, networkData, options);

    // Event listeners
    networkRef.current.on('click', (params) => {
      if (params.nodes.length > 0) {
        const nodeId = params.nodes[0];
        setSelectedNode(nodeId);
        onNodeClick?.(nodeId);
      }
    });

    // Fit network on load
    setTimeout(() => {
      networkRef.current?.fit({ animation: true });
    }, 500);

    return () => {
      networkRef.current?.destroy();
    };
  }, [data, onNodeClick]);

  if (loading) {
    return (
      <div className="graph-container loading">
        <div className="spinner"></div>
        <p>Loading graph...</p>
      </div>
    );
  }

  if (!data.nodes.length) {
    return (
      <div className="graph-container empty">
        <p>No entities or relationships found</p>
      </div>
    );
  }

  return (
    <div className="graph-visualization-wrapper">
      <div className="graph-header">
        <h3>Entity-Relationship Graph</h3>
        <div className="graph-stats">
          <span>🔵 Entities: {data.stats.total_entities}</span>
          <span>↔️ Relationships: {data.stats.total_relationships}</span>
        </div>
      </div>

      {data.stats.entity_types && Object.keys(data.stats.entity_types).length > 0 && (
        <div className="entity-types-legend">
          <h4>Entity Types:</h4>
          <div className="legend-items">
            {Object.entries(data.stats.entity_types).map(([type, count]) => (
              <div key={type} className="legend-item">
                <span className="type-name">{type}</span>
                <span className="type-count">({count})</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="graph-container" ref={containerRef}></div>

      {selectedNode && (
        <div className="graph-info-panel">
          <div className="panel-header">
            <h4>Node Information</h4>
            <button onClick={() => setSelectedNode(null)}>×</button>
          </div>
          <div className="panel-content">
            <p>
              <strong>ID:</strong> {selectedNode}
            </p>
            <p className="info-tip">Click on nodes to view details</p>
          </div>
        </div>
      )}
    </div>
  );
};

export default GraphVisualization;
