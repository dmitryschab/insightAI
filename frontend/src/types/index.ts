export interface Document {
  id: string;
  fileName: string;
  filePath: string;
  contentType: string;
  fileSize: number;
  uploadedAt: string;
  status: 'pending' | 'processing' | 'completed' | 'failed' | 'processed';
  chunkCount: number;
}

export interface SearchResult {
  chunkId: string;
  documentId: string;
  content: string;
  chunkIndex: number;
  similarity: number;
  metadata?: string;
}

export interface SearchRequest {
  query: string;
  topK: number;
  documentId?: string;
  provider: string;
}

export interface AnswerRequest {
  query: string;
  topK: number;
  documentId?: string;
  provider: string;
}

export interface AnswerResponse {
  answer: string;
  sources: SearchResult[];
}

export interface AgentChatRequest {
  message: string;
  conversationHistory?: ChatMessage[];
}

export interface AgentChatResponse {
  answer: string;
  steps?: Array<{
    tool: string;
    toolInput: string;
    observation: string;
  }>;
  toolsUsed?: string[];
  functionsUsed?: string[];
  model?: string;
  limitWarning?: string;
  hasCitations?: boolean;
  citationWarning?: string;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
}
