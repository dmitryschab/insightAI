import axios from 'axios';
import { SearchResult, SearchRequest, AnswerRequest, AnswerResponse } from '../types';

const PYTHON_API_URL = process.env.REACT_APP_PYTHON_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: PYTHON_API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const searchService = {
  async search(request: SearchRequest): Promise<SearchResult[]> {
    const response = await api.post('/api/search', {
      query: request.query,
      top_k: request.topK,
      document_id: request.documentId,
      provider: request.provider,
    });
    return response.data;
  },

  async answer(request: AnswerRequest): Promise<AnswerResponse> {
    const response = await api.post('/api/answer', {
      query: request.query,
      top_k: request.topK,
      document_id: request.documentId,
      provider: request.provider,
    });
    return response.data;
  },
};
