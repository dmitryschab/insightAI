import axios from 'axios';
import { Document } from '../types';

const API_BASE_URL = process.env.REACT_APP_DOTNET_API_URL || 'http://localhost:5000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const documentService = {
  async getDocuments(): Promise<Document[]> {
    const response = await api.get('/api/documents');
    return response.data;
  },

  async getDocument(id: string): Promise<Document> {
    const response = await api.get(`/api/documents/${id}`);
    return response.data;
  },

  async uploadDocument(file: File): Promise<Document> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post('/api/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },

  async deleteDocument(id: string): Promise<void> {
    await api.delete(`/api/documents/${id}`);
  },
};
