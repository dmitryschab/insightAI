# InsightAI - AI-Powered Document Intelligence Platform

A full-stack application demonstrating modern AI engineering practices with RAG, agentic workflows, and comprehensive observability.

## Tech Stack

- **Frontend**: React + TypeScript
- **Backend API**: .NET Core (C#) Web API
- **AI Service**: Python FastAPI
- **Database**: PostgreSQL with pgvector
- **AI Frameworks**: LangChain, Semantic Kernel
- **Observability**: LangSmith/Langfuse
- **Containerization**: Docker + Docker Compose

## Features

### Phase 1: Document Upload & Processing
- Upload documents (PDF, TXT, MD)
- Text extraction and chunking
- Generate embeddings using OpenAI/Anthropic
- Store in vector database with metadata

### Phase 2: RAG-Powered Q&A System
- Semantic search across documents
- Context-aware answers with citations
- Multiple AI provider support

## Project Structure

```
insightai/
├── backend-dotnet/      # .NET Core Web API
├── backend-python/      # Python FastAPI for AI operations
├── frontend/            # React + TypeScript
├── docs/               # Documentation
├── docker-compose.yml  # Container orchestration
└── README.md
```

## Getting Started

See [claude.md](claude.md) for detailed setup instructions and development log.
