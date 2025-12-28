# InsightAI - AI-Powered Document Intelligence Platform

A full-stack, production-ready application demonstrating modern AI engineering practices with Graph RAG (Retrieval-Augmented Generation), agentic workflows, and comprehensive observability.

## Features

### Graph RAG Implementation
- **Knowledge Graph Construction**: Automatic extraction of entities and relationships from documents
- **Hybrid Search**: Combines vector similarity, graph traversal, and keyword search
- **Entity Extraction**: Multi-method approach using spaCy NER, Claude LLM, and regex patterns
- **Community Detection**: Automatic grouping of related entities using Louvain algorithm
- **Graph Visualization**: Interactive entity-relationship graphs with vis-network

### Document Processing
- **Multi-format Support**: PDF, TXT, and Markdown documents
- **Intelligent Chunking**: Text segmentation with overlap for context preservation
- **Vector Embeddings**: Support for OpenAI, Anthropic, and local models via Ollama
- **Metadata Management**: Document tracking with timestamps and processing status

### RAG-Powered Q&A System
- **Semantic Search**: pgvector-powered similarity search across documents
- **Context-Aware Answers**: LLM-generated responses with source citations
- **Multiple AI Providers**: OpenAI, Anthropic (Claude), and Ollama (local GPU)
- **Citation System**: Automatic source tracking with document and chunk references

### Agentic Workflows
- **Tool-Using Agents**: LangChain-powered agents with function calling
- **Multi-step Reasoning**: Complex query decomposition and planning
- **Conversational Memory**: Context-aware multi-turn conversations

### Production-Ready Observability
- **LangSmith Integration**: Optional cloud-based trace visualization
- **Local Metrics**: Comprehensive logging with latency and cost tracking
- **Performance Monitoring**: Real-time metrics for all operations
- **Error Tracking**: Structured error logging with full context

## Tech Stack

### Frontend
- **React 18.2** + **TypeScript 4.9**
- **React Router DOM 7.9** for navigation
- **Axios** for HTTP client
- **react-pdf 7.7** + **pdfjs-dist 3.11** for PDF viewing
- **vis-network 10.0** for graph visualization
- **Playwright** and **Jest** for testing

### Backend (.NET)
- **.NET 8.0** Web API
- **Entity Framework Core 8.0** with PostgreSQL
- **Semantic Kernel 1.0** (Microsoft AI SDK)
- **Swagger/OpenAPI** documentation

### Backend (Python)
- **FastAPI 0.109** + **Uvicorn**
- **SQLAlchemy 2.0** ORM with PostgreSQL
- **LangChain 0.1** for AI orchestration
- **OpenAI**, **Anthropic**, and **Ollama** API integrations
- **spaCy 3.7** for NLP and entity extraction
- **NetworkX 3.2** for graph analysis
- **pgvector** for vector similarity search
- **sentence-transformers 2.3** for embeddings

### Infrastructure
- **Docker** + **Docker Compose** for containerization
- **PostgreSQL** with pgvector extension
- **Ollama** for local LLM with GPU support

## Quick Start

### Prerequisites
- **Docker** and **Docker Compose** installed
- (Optional) **NVIDIA GPU** with CUDA for local LLM acceleration
- **API Keys** (at least one):
  - OpenAI API key, or
  - Anthropic API key, or
  - Local Ollama setup (no API key needed)

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd insightai
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   ```

   Edit `.env` and add your API keys:
   ```env
   # Choose at least one AI provider
   OPENAI_API_KEY=your_openai_api_key_here
   ANTHROPIC_API_KEY=your_anthropic_api_key_here

   # Database (defaults work for local development)
   POSTGRES_DB=insightai
   POSTGRES_USER=insightai_user
   POSTGRES_PASSWORD=insightai_pass

   # Optional: LangSmith observability
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_API_KEY=your_langsmith_api_key_here
   LANGCHAIN_PROJECT=insightai
   ```

3. **Start the application**
   ```bash
   docker-compose up -d
   ```

4. **Access the application**
   - **Frontend**: http://localhost:3000
   - **API Documentation**: http://localhost:8000/docs (Python FastAPI)
   - **API Documentation**: http://localhost:5000/swagger (.NET)

### First Steps

1. **Upload a document** through the UI or API
2. **Wait for processing** (entity extraction runs automatically)
3. **Ask questions** using the chat interface
4. **Explore the graph** to visualize entity relationships

## Project Structure

```
insightai/
├── frontend/                 # React + TypeScript SPA
│   ├── src/
│   │   ├── components/      # React components
│   │   ├── pages/           # Page components
│   │   └── services/        # API clients
│   └── public/
│
├── backend-dotnet/          # .NET Core Web API
│   ├── Controllers/         # API endpoints
│   ├── Services/            # Business logic
│   └── Models/              # Data models
│
├── backend-python/          # Python FastAPI for AI operations
│   ├── app/
│   │   ├── routers/        # API routes
│   │   ├── services/       # AI services
│   │   ├── models/         # Database models
│   │   └── config.py       # Configuration
│   ├── migrations/         # Database migrations
│   ├── tests/              # Unit & integration tests
│   └── evaluations/        # LLM evaluation framework
│
├── docs/                    # Comprehensive documentation
│   ├── guides/             # Setup and usage guides
│   ├── evaluation/         # Testing and evaluation docs
│   ├── observability/      # Monitoring and logging
│   └── gpu/                # GPU setup for local LLM
│
├── docker-compose.yml      # Container orchestration
├── .env.example            # Environment template
└── README.md               # This file
```

## Configuration

### Graph RAG Settings
Configure in `backend-python/app/config.py`:
- `enable_graph_rag`: Enable/disable Graph RAG features
- `hybrid_vector_weight`: Weight for vector similarity (default: 0.5)
- `hybrid_graph_weight`: Weight for graph search (default: 0.3)
- `hybrid_keyword_weight`: Weight for keyword search (default: 0.2)
- `entity_similarity_threshold`: Threshold for entity deduplication (default: 0.85)
- `max_graph_traversal_depth`: Maximum hops for graph expansion (default: 3)

### AI Provider Selection
Choose your preferred LLM provider:
- **OpenAI**: Best quality, requires API key, paid
- **Anthropic (Claude)**: Excellent quality, requires API key, paid
- **Ollama**: Free, runs locally, requires GPU for good performance

## Testing

### Python Backend Tests
```bash
cd backend-python

# Run all tests
pytest

# Run with coverage
pytest --cov=app --cov-report=html

# Run specific test categories
pytest -m unit              # Unit tests only
pytest -m integration       # Integration tests
```

### LLM Evaluation
```bash
cd backend-python

# Run evaluation on golden dataset
python -m evaluations.eval_runner --dataset golden_qa

# Compare prompt versions
python -m evaluations.eval_runner --prompt-versions v1,v2
```

See [docs/guides/QUICK_START_GUIDE.md](docs/guides/QUICK_START_GUIDE.md) for detailed testing instructions.

## Documentation

- **[GRAPH-RAG-IMPLEMENTATION-SUMMARY.md](docs/GRAPH-RAG-IMPLEMENTATION-SUMMARY.md)** - Graph RAG overview and architecture
- **[QUICK_START_GUIDE.md](docs/guides/QUICK_START_GUIDE.md)** - Testing and evaluation guide
- **[OBSERVABILITY.md](docs/observability/OBSERVABILITY.md)** - Monitoring and logging setup
- **[GPU-SETUP.md](docs/gpu/GPU-SETUP.md)** - GPU configuration for local LLM
- **[CITATION-SYSTEM.md](docs/citation/CITATION-SYSTEM.md)** - Citation and source tracking
- **[AGENT-IMPLEMENTATIONS.md](docs/agents/AGENT-IMPLEMENTATIONS.md)** - Agentic workflow patterns

## Development

### Running Services Individually

**Frontend**:
```bash
cd frontend
npm install
npm start
```

**.NET Backend**:
```bash
cd backend-dotnet
dotnet restore
dotnet run
```

**Python Backend**:
```bash
cd backend-python
pip install -r requirements.txt
uvicorn app.main:app --reload
```

### Database Migrations
```bash
cd backend-python
# Migrations are applied automatically on startup
# Manual migration files in: migrations/
```

## Production Deployment

### Environment Variables
Ensure all required environment variables are set:
- Database credentials (change defaults!)
- AI provider API keys
- Optional observability settings

### Security Considerations
- Change default database password
- Use secrets management for API keys
- Enable HTTPS in production
- Configure CORS appropriately
- Review and restrict API endpoints

### Scaling
- Database: Use managed PostgreSQL with pgvector support
- AI Backend: Scale Python FastAPI horizontally
- Frontend: Serve static build through CDN
- Caching: Add Redis for frequently accessed data

## Performance

### Expected Metrics
- **Document Upload**: ~2-5 seconds for typical PDF
- **Entity Extraction**: ~1-3 seconds per document
- **Semantic Search**: ~100-300ms
- **Agent Response**: ~1-3 seconds (varies by LLM provider)

### GPU Acceleration
For local LLM usage with Ollama:
- Requires NVIDIA GPU with 8GB+ VRAM
- See [docs/gpu/GPU-SETUP.md](docs/gpu/GPU-SETUP.md) for setup
- Recommended models: qwen2.5:7b, llama3.1:8b

## Contributing

Contributions are welcome! Please:
1. Fork the repository
2. Create a feature branch
3. Add tests for new features
4. Ensure all tests pass
5. Submit a pull request

## License

MIT License - see LICENSE file for details

## Architecture Highlights

### Graph RAG Flow
```
Document Upload
    ↓
Text Extraction & Chunking
    ↓
Vector Embeddings ←→ Entity Extraction
    ↓                       ↓
Vector Store          Knowledge Graph
    ↓                       ↓
    └──→ Hybrid Search ←───┘
              ↓
        LLM Generation
              ↓
      Answer + Citations
```

### Multi-Layer Retrieval
1. **Vector Layer**: Semantic similarity using embeddings
2. **Graph Layer**: Entity relationships and connections
3. **Keyword Layer**: Traditional full-text search
4. **Fusion**: Weighted score combination for optimal results

## Acknowledgments

Built with:
- [LangChain](https://langchain.com) for AI orchestration
- [Semantic Kernel](https://github.com/microsoft/semantic-kernel) for .NET AI
- [FastAPI](https://fastapi.tiangolo.com) for Python backend
- [React](https://react.dev) for frontend
- [PostgreSQL](https://postgresql.org) + [pgvector](https://github.com/pgvector/pgvector) for vector database

## Support

For questions, issues, or feature requests, please open an issue on GitHub.
