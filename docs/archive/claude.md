# InsightAI - Development Documentation

## Project Overview

**InsightAI** is a full-stack AI-powered document intelligence platform built to demonstrate modern AI engineering practices including:
- Retrieval-Augmented Generation (RAG)
- Vector embeddings and semantic search
- Document processing and chunking
- Multiple AI provider integration
- Full-stack development with .NET, Python, and React

## Tech Stack

### Frontend
- **React 18** with TypeScript
- **Axios** for API calls
- CSS for styling (responsive design)

### Backend - .NET
- **.NET 8.0** with C#
- **ASP.NET Core Web API**
- **Entity Framework Core** with PostgreSQL
- **Swagger/OpenAPI** for documentation

### Backend - Python
- **Python 3.11**
- **FastAPI** for REST APIs
- **LangChain** for AI orchestration
- **SQLAlchemy** with pgvector
- **OpenAI & Anthropic** API integrations

### Database
- **PostgreSQL 16** with **pgvector** extension
- Vector similarity search with cosine distance

### Infrastructure
- **Docker & Docker Compose** for containerization
- Multi-container orchestration

---

## Project Structure

```
insightai/
├── backend-dotnet/              # .NET Core Web API
│   ├── Controllers/             # API Controllers
│   │   └── DocumentsController.cs
│   ├── Data/                    # Database context
│   │   └── ApplicationDbContext.cs
│   ├── Models/                  # Domain models
│   │   └── Document.cs
│   ├── Services/                # Business logic
│   ├── Program.cs               # Application entry point
│   ├── appsettings.json         # Configuration
│   ├── Dockerfile               # Container definition
│   └── InsightAI.API.csproj     # Project file
│
├── backend-python/              # Python FastAPI Service
│   ├── app/
│   │   ├── routers/             # API routes
│   │   │   ├── documents.py     # Document processing endpoints
│   │   │   ├── embeddings.py    # Embedding generation
│   │   │   └── search.py        # Semantic search
│   │   ├── services/            # Core services
│   │   │   ├── document_processor.py  # Text extraction & chunking
│   │   │   └── embedding_service.py   # Embedding generation
│   │   ├── config.py            # Settings management
│   │   ├── database.py          # SQLAlchemy models
│   │   └── main.py              # FastAPI app
│   ├── requirements.txt         # Python dependencies
│   ├── Dockerfile               # Container definition
│   └── init-db.sql              # Database initialization
│
├── frontend/                    # React Application
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── components/          # React components
│   │   │   ├── DocumentUpload.tsx     # File upload
│   │   │   ├── DocumentList.tsx       # Document listing
│   │   │   └── SearchPanel.tsx        # Search interface
│   │   ├── services/            # API services
│   │   │   ├── documentService.ts
│   │   │   └── searchService.ts
│   │   ├── types/               # TypeScript types
│   │   │   └── index.ts
│   │   ├── App.tsx              # Main application
│   │   ├── App.css
│   │   └── index.tsx            # Entry point
│   ├── package.json             # Dependencies
│   ├── tsconfig.json            # TypeScript config
│   └── Dockerfile               # Container definition
│
├── docker-compose.yml           # Container orchestration
├── .env.example                 # Environment variables template
├── .gitignore
├── README.md
└── claude.md                    # This file
```

---

## Features Implemented

### Phase 1: Document Upload & Processing ✅

#### 1. Document Upload (.NET API)
- **Endpoint**: `POST /api/documents/upload`
- **Features**:
  - Multi-format support (TXT, MD, PDF)
  - File validation (type, size)
  - Metadata tracking (filename, size, upload time)
  - Status management (pending, processing, completed, failed)
  - Async processing trigger to Python service

#### 2. Document Processing (Python Service)
- **Endpoint**: `POST /api/process-document`
- **Pipeline**:
  1. **Text Extraction**: Uses LangChain loaders
     - TextLoader for .txt
     - PyPDFLoader for .pdf
     - UnstructuredMarkdownLoader for .md
  2. **Text Chunking**: RecursiveCharacterTextSplitter
     - Chunk size: 1000 characters
     - Overlap: 200 characters
     - Smart splitting on paragraphs, sentences, words
  3. **Embedding Generation**: OpenAI text-embedding-3-small
     - 1536-dimensional vectors
     - Batch processing for efficiency
  4. **Vector Storage**: PostgreSQL with pgvector
     - Stores: content, embedding, metadata, chunk index

#### 3. Semantic Search
- **Endpoint**: `POST /api/search`
- **Features**:
  - Query embedding generation
  - Cosine similarity search
  - Top-K results retrieval
  - Optional document filtering
  - Similarity score calculation

#### 4. Frontend Components
- **DocumentUpload**: Drag-and-drop file upload with **multiple file support**
  - Upload multiple files at once via drag-and-drop or file browser
  - Real-time upload progress with file queue display
  - Sequential upload processing with error handling per file
- **DocumentList**: Display uploaded documents with status
- **SearchPanel**: Semantic search interface with results

---

## Architecture & Data Flow

### Document Upload Flow
```
User → React Frontend → .NET API → File System
                           ↓
                    PostgreSQL (metadata)
                           ↓
                    Python API (async)
                           ↓
            Text Extraction → Chunking → Embeddings
                           ↓
                    PostgreSQL (vectors)
```

### Search Flow
```
User Query → React → Python API → Embedding
                           ↓
              Vector Search (pgvector)
                           ↓
              Top-K Results → Frontend
```

---

## Database Schema

### .NET Database (managed by Entity Framework)

#### Documents Table
```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    content_type VARCHAR(100),
    file_size BIGINT,
    uploaded_at TIMESTAMP,
    status VARCHAR(50),
    chunk_count INTEGER
);
```

#### DocumentChunks Table
```sql
CREATE TABLE document_chunks (
    id UUID PRIMARY KEY,
    document_id UUID REFERENCES documents(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    chunk_index INTEGER,
    start_position INTEGER,
    end_position INTEGER,
    created_at TIMESTAMP
);
```

### Python Database (managed by SQLAlchemy)

#### DocumentEmbeddings Table
```sql
CREATE TABLE document_embeddings (
    id UUID PRIMARY KEY,
    document_id UUID NOT NULL,
    chunk_id UUID,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,  -- pgvector type
    chunk_index INTEGER,
    metadata TEXT,
    created_at TIMESTAMP
);

-- Vector similarity index
CREATE INDEX ON document_embeddings
USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

---

## API Endpoints

### .NET API (Port 5000)

#### Documents
```
GET    /api/documents              # List all documents
GET    /api/documents/{id}         # Get document by ID
POST   /api/documents/upload       # Upload new document
DELETE /api/documents/{id}         # Delete document
```

### Python API (Port 8000)

#### Processing
```
POST   /api/process-document       # Process uploaded document
GET    /api/documents/{id}/chunks  # Get document chunks
```

#### Embeddings
```
POST   /api/embed                  # Generate single embedding
POST   /api/embed-batch            # Generate batch embeddings
```

#### Search
```
POST   /api/search                 # Semantic search
```

---

## Configuration

### Environment Variables

Create a `.env` file in the project root:

```env
# OpenAI
OPENAI_API_KEY=sk-...

# Anthropic (optional)
ANTHROPIC_API_KEY=sk-ant-...

# Database
POSTGRES_DB=insightai
POSTGRES_USER=insightai_user
POSTGRES_PASSWORD=insightai_pass

# LangSmith (optional - for observability)
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=ls_...
LANGCHAIN_PROJECT=insightai
```

---

## Setup & Installation

### Prerequisites
- Docker & Docker Compose
- OpenAI API key (required)
- Anthropic API key (optional)

### Quick Start

1. **Clone and navigate to project**
```bash
cd /home/dmitryschab/Documents/projects/insightai
```

2. **Create environment file**
```bash
cp .env.example .env
# Edit .env and add your API keys
```

3. **Start all services**
```bash
docker-compose up --build
```

4. **Access the application**
- Frontend: http://localhost:3000
- .NET API: http://localhost:5000
- .NET Swagger: http://localhost:5000/swagger
- Python API: http://localhost:8000
- Python Docs: http://localhost:8000/docs

### Service Startup Order
1. PostgreSQL (with pgvector)
2. .NET Backend API
3. Python AI Service
4. React Frontend

---

## Development Workflow

### Local Development (without Docker)

#### .NET Backend
```bash
cd backend-dotnet
dotnet restore
dotnet run
```

#### Python Backend
```bash
cd backend-python
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

#### React Frontend
```bash
cd frontend
npm install
npm start
```

---

## Key Technologies Demonstrated

### From Job Requirements ✅

1. **Full-Stack Development**
   - ✅ .NET (C#) backend services
   - ✅ Python for AI/ML operations
   - ✅ React/TypeScript frontend

2. **Generative AI & RAG**
   - ✅ Document processing pipeline
   - ✅ Text chunking strategies
   - ✅ Embedding generation (OpenAI)
   - ✅ Vector similarity search
   - ✅ RAG architecture implementation

3. **AI Frameworks**
   - ✅ LangChain for document processing
   - 🔄 Semantic Kernel (can be added)
   - 🔄 AutoGen/CrewAI (Phase 2 - agentic systems)

4. **Databases**
   - ✅ PostgreSQL (relational data)
   - ✅ pgvector (vector embeddings)
   - ✅ Schema design & migrations

5. **APIs & Integration**
   - ✅ REST APIs (.NET + Python)
   - ✅ OpenAPI/Swagger documentation
   - ✅ CORS configuration
   - ✅ Async processing

6. **DevOps**
   - ✅ Docker containerization
   - ✅ Docker Compose orchestration
   - ✅ Environment configuration
   - ✅ Health checks

### Observability & Monitoring ✅

- ✅ **LangSmith Integration** - Full tracing of AI operations
- ✅ **Cost Tracking** - Per-operation cost calculation for OpenAI/Anthropic
- ✅ **Latency Monitoring** - Real-time performance metrics
- ✅ **Custom Metrics** - Document processing, search, agent performance
- ✅ **Error Tracking** - Comprehensive error logging and metrics
- 📄 **Documentation**: See [OBSERVABILITY.md](OBSERVABILITY.md) for complete guide

### Still To Implement (Phase 2)

- ✅ Agentic workflows (tool calling, memory, planning) - **COMPLETED**
- 🔄 Prompt management & versioning
- 🔄 Evaluations (LLM-as-judge, A/B testing)
- ✅ Observability (LangSmith integration) - **COMPLETED**
- 🔄 CI/CD pipelines
- 🔄 GraphQL API
- 🔄 Kubernetes deployment
- 🔄 Cloud deployment (Azure/AWS)

---

## Testing the Application

### 1. Upload a Document
- Navigate to http://localhost:3000
- Drag and drop a document or click "Browse Files"
- Supported formats: TXT, MD, PDF

### 2. Monitor Processing
- Watch the document status change:
  - pending → processing → completed
- Refresh the document list to see updates

### 3. Perform Semantic Search
- Once documents are processed (status: completed)
- Enter a question in the search panel
- Adjust the number of results (top-K)
- Optionally filter by specific document
- View results with similarity scores

### Example Queries
- "What are the main topics discussed?"
- "Summarize the key findings"
- "What technical requirements are mentioned?"

---

## Troubleshooting

### Common Issues

1. **Docker containers won't start**
   - Check if ports 3000, 5000, 5432, 8000 are available
   - Run: `docker-compose down -v` and restart

2. **Database connection errors**
   - Ensure PostgreSQL is healthy: `docker-compose ps`
   - Check environment variables in `.env`

3. **OpenAI API errors**
   - Verify your API key is valid
   - Check API rate limits and quota

4. **Document processing fails**
   - Check Python service logs: `docker-compose logs backend-python`
   - Ensure file format is supported

5. **Search returns no results**
   - Confirm documents are in "completed" status
   - Check that embeddings were generated

---

## Performance Considerations

### Optimization Tips

1. **Chunking Strategy**
   - Adjust chunk_size and chunk_overlap in `config.py`
   - Larger chunks: more context, but less precise
   - Smaller chunks: more precise, but less context

2. **Vector Search Performance**
   - Create IVFFlat index for large datasets
   - Tune `lists` parameter based on dataset size
   - Consider HNSW index for better performance

3. **Embedding Generation**
   - Use batch processing for multiple documents
   - Cache embeddings when possible
   - Consider cheaper embedding models for dev/test

4. **API Performance**
   - Implement caching (Redis)
   - Add pagination for large result sets
   - Use connection pooling

---

## Security Considerations

### Current Implementation
- CORS configured for local development
- File type validation
- File size limits (configurable)

### Production Recommendations
- Add authentication & authorization
- Implement rate limiting
- Use HTTPS/TLS
- Encrypt sensitive data at rest
- Sanitize file uploads
- Add input validation
- Implement API key rotation
- Use secrets management (Azure Key Vault, AWS Secrets Manager)

---

## Next Steps (Phase 2)

### Planned Features

1. **Agentic Workflows**
   - Multi-step reasoning agent
   - Tool/function calling
   - Memory management
   - Planning and execution

2. **Prompt Engineering**
   - Prompt library and versioning
   - Template management
   - A/B testing framework

3. **Evaluations**
   - LLM-as-judge implementation
   - Golden dataset creation
   - Rubric-based scoring
   - Quality metrics tracking

4. **Observability**
   - LangSmith integration
   - Cost tracking
   - Latency monitoring
   - Quality dashboards

5. **Advanced RAG**
   - Query rewriting
   - Hypothetical document embeddings
   - Re-ranking
   - Citation generation

---

## Learning Resources

### Technologies Used
- [LangChain Documentation](https://python.langchain.com/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [.NET Documentation](https://learn.microsoft.com/dotnet/)
- [React Documentation](https://react.dev/)
- [pgvector Documentation](https://github.com/pgvector/pgvector)

### RAG & Vector Search
- [Pinecone: What is RAG?](https://www.pinecone.io/learn/retrieval-augmented-generation/)
- [OpenAI: Text Embeddings](https://platform.openai.com/docs/guides/embeddings)
- [PostgreSQL pgvector Guide](https://github.com/pgvector/pgvector#getting-started)

---

## Conclusion

InsightAI demonstrates a production-ready architecture for building AI-powered applications with:
- Modern full-stack development practices
- RAG implementation with vector search
- Microservices architecture
- Container orchestration
- Multiple AI provider integration

The project covers most technologies from the Machine Learning Engineer job description and provides a solid foundation for adding more advanced features like agentic workflows, evaluations, and comprehensive observability.

---

**Created**: 2025-10-22
**Last Updated**: 2025-10-22
**Status**: Phase 1 Complete ✅
