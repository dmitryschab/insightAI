import axios from 'axios';
import { AgentChatRequest, AgentChatResponse } from '../types';

const PYTHON_API_URL = process.env.REACT_APP_PYTHON_API_URL || 'http://localhost:8000';
const DOTNET_API_URL = process.env.REACT_APP_DOTNET_API_URL || 'http://localhost:5000';

const pythonApi = axios.create({
  baseURL: PYTHON_API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

const dotnetApi = axios.create({
  baseURL: DOTNET_API_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

export const agentService = {
  // LangChain agent (Python)
  async chatWithLangChain(request: AgentChatRequest): Promise<AgentChatResponse> {
    const response = await pythonApi.post('/api/agent/chat', {
      message: request.message,
      conversation_history: request.conversationHistory,
    });
    return response.data;
  },

  // Semantic Kernel agent (.NET)
  async chatWithSemanticKernel(request: AgentChatRequest): Promise<AgentChatResponse> {
    const response = await dotnetApi.post('/api/agent/chat', {
      message: request.message,
      conversationHistory: request.conversationHistory,
    });
    return response.data;
  },

  // Get agent info
  async getAgentInfo(framework: 'langchain' | 'semantic-kernel'): Promise<any> {
    if (framework === 'langchain') {
      const response = await pythonApi.get('/api/agent/info');
      return response.data;
    } else {
      const response = await dotnetApi.get('/api/agent/info');
      return response.data;
    }
  },
};
