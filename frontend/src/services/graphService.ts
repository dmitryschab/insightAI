import axios from 'axios';

const PYTHON_API_URL = process.env.REACT_APP_PYTHON_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: PYTHON_API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export interface GraphData {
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
    total_documents: number;
    entity_types: Record<string, number>;
  };
}

export const graphService = {
  async getAllGraphData(
    minConfidence: number = 0.5,
    maxNodes: number = 500
  ): Promise<GraphData> {
    const response = await api.get('/api/graphs/all', {
      params: {
        min_confidence: minConfidence,
        max_nodes: maxNodes,
      },
    });
    return response.data;
  },
};
