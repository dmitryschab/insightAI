# InsightAI - Observability & Monitoring

## Overview

Comprehensive observability system integrated throughout the InsightAI platform using LangSmith for AI operations tracing, cost tracking, and performance monitoring.

**Status**: ✅ Production Ready
**Last Updated**: 2025-10-23

---

## 🎯 Features Implemented

### 1. LangSmith Tracing Integration
- **Automatic tracing** of all AI operations (agents, embeddings, search)
- **Distributed tracing** across microservices
- **Run type categorization**: chain, retriever, embedding, tool
- **Conversation history** tracking

### 2. Cost Tracking
- **Per-operation cost calculation** for OpenAI & Anthropic
- **Token usage tracking** (input/output tokens)
- **Provider-specific pricing** (updated 2024 rates)
- **Batch operation cost aggregation**
- **Zero-cost tracking** for Ollama (local LLM)

### 3. Latency Monitoring
- **End-to-end latency** for all operations
- **Component-level timing** (embedding, search, LLM generation)
- **Real-time metrics** logged with every request
- **Performance trends** trackable via LangSmith

### 4. Custom Metrics
- Document processing metrics
- Search performance metrics
- Agent conversation metrics
- Error tracking and rates

---

## 🏗️ Architecture

```
┌────────────────────────────────────────────────────────┐
│                    Application Layer                    │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐            │
│  │  Agent   │  │  Search  │  │ Document │            │
│  │ Service  │  │  Router  │  │   Router │            │
│  └─────┬────┘  └─────┬────┘  └─────┬────┘            │
│        │             │              │                  │
│        └─────────────┼──────────────┘                  │
│                      │                                  │
│        ┌─────────────▼──────────────┐                  │
│        │  Observability Service     │                  │
│        │  - Tracing (@traceable)    │                  │
│        │  - Cost Tracking           │                  │
│        │  - Latency Monitoring      │                  │
│        │  - Custom Metrics          │                  │
│        └─────────────┬──────────────┘                  │
└──────────────────────┼───────────────────────────────┘
                       │
          ┌────────────▼────────────┐
          │      LangSmith API      │
          │  - Trace Storage        │
          │  - Analytics Dashboard  │
          │  - Query Interface      │
          └─────────────────────────┘
```

---

## 📦 Components

### 1. Observability Service
**Location**: `backend-python/app/services/observability_service.py`

Core service providing:
- LangSmith client initialization
- Cost tracking functions
- Metric logging
- Decorators for easy integration

**Key Methods**:
```python
# Track operation latency and success
@observability.track_operation("operation_name", "operation_type", metadata)

# Track API costs
observability.track_cost(provider, model, operation, input_tokens, output_tokens)

# Log custom metrics
observability.log_metric("metric_name", value, tags)
```

### 2. Traced Operations

#### Agent Chat
- **File**: `app/services/agent_service.py`
- **Decorator**: `@traceable(name="agent_chat", run_type="chain")`
- **Metrics**:
  - Latency (ms)
  - Tools used
  - Citation validation
  - Error tracking

#### Embedding Generation
- **File**: `app/services/embedding_service.py`
- **Decorators**:
  - `@traceable(name="embed_text", run_type="embedding")`
  - `@traceable(name="embed_documents", run_type="embedding")`
- **Metrics**:
  - Cost per embedding (OpenAI only)
  - Token counts
  - Batch size
  - Provider type

#### Semantic Search
- **File**: `app/routers/search.py`
- **Decorator**: `@traceable(name="semantic_search", run_type="retriever")`
- **Metrics**:
  - Search latency
  - Results count
  - Top-K parameter
  - Query length

#### RAG Answer Generation
- **File**: `app/routers/search.py`
- **Decorator**: `@traceable(name="answer_question_rag", run_type="chain")`
- **Metrics**:
  - End-to-end latency
  - Chunks retrieved
  - Answer length
  - Provider performance

#### Document Processing
- **File**: `app/routers/documents.py`
- **Decorator**: `@traceable(name="process_document", run_type="chain")`
- **Metrics**:
  - Processing time
  - Chunk count
  - Total embeddings
  - Success/failure rate

---

## 🔧 Configuration

### Environment Variables

Edit `.env` file:

```env
# LangSmith Configuration
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=lsv2_pt_your_api_key_here
LANGCHAIN_PROJECT=insightai
```

### Getting LangSmith API Key

1. Sign up at [smith.langchain.com](https://smith.langchain.com)
2. Go to Settings → API Keys
3. Create new API key
4. Copy to `.env` file

### Enabling/Disabling Observability

**Enable**:
```env
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your_key_here
```

**Disable** (logs only):
```env
LANGCHAIN_TRACING_V2=false
```

**Note**: Even when disabled, metrics are still logged locally for debugging.

---

## 📊 Metrics Tracked

### Performance Metrics

| Metric | Description | Unit | Tags |
|--------|-------------|------|------|
| `agent_chat_latency_ms` | Agent response time | ms | provider, model, tools_used, has_citations |
| `search_latency_ms` | Semantic search time | ms | provider, top_k, results_count, query_length |
| `rag_answer_latency_ms` | RAG answer generation | ms | provider, chunks_retrieved, query_length |
| `document_processing_latency_ms` | Document processing | ms | document_id, chunks_count, provider |
| `embeddings_generated` | Number of embeddings | count | provider, model, batch_size |

### Cost Metrics

| Operation | Provider | Tracked |
|-----------|----------|---------|
| Embeddings | OpenAI | ✅ Token count, cost per 1M tokens |
| Embeddings | Ollama | ✅ (Free - local) |
| Chat | OpenAI/Anthropic | ✅ Input/output tokens, cost |
| Chat | Ollama | ✅ (Free - local) |

### Error Metrics

| Metric | Description | Tags |
|--------|-------------|------|
| `agent_chat_error` | Agent failures | provider, error |
| `search_error` | Search failures | error |
| `rag_answer_error` | RAG failures | error |
| `document_processing_error` | Processing failures | document_id, error |

---

## 💰 Cost Tracking

### Pricing Table (2024 Rates)

#### OpenAI
| Model | Input (per 1M tokens) | Output (per 1M tokens) |
|-------|----------------------|------------------------|
| gpt-4-turbo-preview | $10.00 | $30.00 |
| gpt-3.5-turbo | $0.50 | $1.50 |
| text-embedding-3-small | $0.02 | $0.00 |
| text-embedding-3-large | $0.13 | $0.00 |

#### Anthropic
| Model | Input (per 1M tokens) | Output (per 1M tokens) |
|-------|----------------------|------------------------|
| claude-3-5-sonnet-20241022 | $3.00 | $15.00 |
| claude-3-5-haiku-20241022 | $0.80 | $4.00 |
| claude-3-opus-20240229 | $15.00 | $75.00 |

#### Ollama (Local)
| Model | Cost |
|-------|------|
| All models | $0.00 (Free) |

### Example Cost Calculation

For a document with **1000 chunks** using **OpenAI text-embedding-3-small**:
- Estimated tokens: ~1000 words/chunk × 1000 chunks = ~1M tokens
- Cost: 1M tokens × $0.02 = **$0.02**

---

## 📈 Usage Examples

### View Metrics in Logs

```bash
# All observability logs
docker logs insightai-backend-python 2>&1 | grep -E "📊|💰|📈"

# Cost tracking only
docker logs insightai-backend-python 2>&1 | grep "💰 COST"

# Performance metrics only
docker logs insightai-backend-python 2>&1 | grep "📈 METRIC"

# Agent operations
docker logs insightai-backend-python 2>&1 | grep "agent_chat"
```

### Sample Log Output

```
INFO:observability_service:📈 METRIC | search_latency_ms = 418.95 | {'timestamp': '2025-10-23T13:38:24', 'metric': 'search_latency_ms', 'value': 418.95, 'tags': {'provider': 'ollama', 'top_k': 3, 'results_count': 3, 'query_length': 4}}

INFO:observability_service:💰 COST | openai/text-embedding-3-small | Tokens: 12500 | Cost: $0.000250

INFO:observability_service:📊 ✅ SUCCESS | agent_chat | 2543.21ms | {'provider': 'ollama', 'tools_used': 2, 'has_citations': True}
```

---

## 🔍 LangSmith Dashboard

### Access Your Dashboard

1. Go to [smith.langchain.com](https://smith.langchain.com)
2. Select your project: **insightai**
3. View traces, metrics, and analytics

### Available Views

#### Traces View
- See all operations with timing
- Drill down into individual traces
- View input/output for each step
- Track errors and exceptions

#### Analytics View
- Aggregate metrics over time
- Cost analysis per operation type
- Latency percentiles (p50, p95, p99)
- Success/failure rates

#### Datasets View
- Create test datasets
- Run evaluations
- Compare different runs
- Track quality metrics

---

## 🧪 Testing Observability

### 1. Test Search Operation
```bash
curl -X POST http://localhost:8000/api/search \
  -H "Content-Type: application/json" \
  -d '{"query":"test query","top_k":5}'
```

### 2. Check Logs
```bash
docker logs insightai-backend-python 2>&1 | tail -20
```

### 3. Verify LangSmith
- Go to LangSmith dashboard
- Check for new traces under "insightai" project
- View detailed trace information

---

## 🎨 Log Format

### Success Operation
```
📊 ✅ SUCCESS | operation_name | 1234.56ms | {metadata}
```

### Failed Operation
```
📊 ❌ FAILED | operation_name | 1234.56ms | {error: "description"}
```

### Cost Tracking
```
💰 COST | provider/model | Tokens: 12500 | Cost: $0.000250
```

### Custom Metric
```
📈 METRIC | metric_name = 123.45 | {tags}
```

---

## 🚀 Advanced Features

### Custom Tracing for New Operations

Add to any function:

```python
from langsmith import traceable
from app.services.observability_service import observability

@traceable(name="my_operation", run_type="chain")
def my_operation(data):
    # Your code here

    # Log metrics
    observability.log_metric("my_metric", 123, {
        "tag1": "value1",
        "tag2": "value2"
    })

    return result
```

### Track Custom Costs

```python
observability.track_cost(
    provider="openai",
    model="gpt-4-turbo-preview",
    operation="custom_generation",
    input_tokens=1000,
    output_tokens=500,
    metadata={"custom_field": "value"}
)
```

---

## 📚 Best Practices

### 1. Meaningful Operation Names
- Use clear, descriptive names
- Include context (e.g., "rag_answer" not "answer")
- Follow naming conventions

### 2. Rich Metadata
- Include relevant context in tags
- Track user-facing metrics (latency, cost)
- Add error details for failures

### 3. Cost Monitoring
- Track costs for production workloads
- Set up alerts for cost spikes
- Monitor token usage trends

### 4. Performance Baselines
- Establish baseline latencies
- Monitor for degradation
- Optimize slow operations

---

## 🔐 Security Considerations

### API Key Management
- Never commit API keys to git
- Use environment variables
- Rotate keys regularly
- Restrict key permissions in LangSmith

### Data Privacy
- Traces may contain user data
- Configure data retention policies in LangSmith
- Review trace data regularly
- Consider PII filtering

---

## 🐛 Troubleshooting

### Issue: No traces in LangSmith

**Check**:
1. `LANGCHAIN_TRACING_V2=true` in `.env`
2. Valid `LANGCHAIN_API_KEY`
3. Network connectivity from container
4. LangSmith project name matches

**Debug**:
```bash
docker logs insightai-backend-python 2>&1 | grep -i langsmith
```

### Issue: Cost tracking shows $0

**Possible Causes**:
- Using Ollama (free/local)
- Token estimation issue
- Wrong provider specified

**Verify**:
```bash
docker logs insightai-backend-python 2>&1 | grep "💰 COST"
```

### Issue: High latency

**Monitor**:
```bash
# Check search latency
docker logs insightai-backend-python 2>&1 | grep "search_latency"

# Check agent latency
docker logs insightai-backend-python 2>&1 | grep "agent_chat_latency"
```

**Optimize**:
- Use Ollama for embeddings (faster, local)
- Reduce `top_k` for searches
- Enable batch processing
- Check database indices

---

## 📊 Metrics Summary

### Current Baseline Performance

| Operation | Avg Latency | Provider |
|-----------|-------------|----------|
| Embedding (single) | ~50ms | Ollama |
| Embedding (batch 100) | ~2s | Ollama |
| Semantic Search | ~100-500ms | All |
| Agent Chat | ~2-5s | Ollama |
| Document Processing | ~10-30s | Depends on size |

---

## 🎯 Roadmap

### Completed ✅
- [x] LangSmith integration
- [x] Cost tracking
- [x] Latency monitoring
- [x] Custom metrics
- [x] Tracing decorators
- [x] Error tracking

### Coming Soon 🔜
- [ ] Real-time dashboards (Grafana)
- [ ] Alert system (Slack/email)
- [ ] Cost budget alerts
- [ ] Quality metrics (LLM-as-judge)
- [ ] A/B testing framework
- [ ] Automated performance reports

---

## 📖 References

- [LangSmith Documentation](https://docs.smith.langchain.com/)
- [LangChain Tracing Guide](https://python.langchain.com/docs/langsmith/tracing)
- [OpenAI Pricing](https://openai.com/pricing)
- [Anthropic Pricing](https://www.anthropic.com/pricing)

---

**Observability Status**: ✅ **Production Ready**
**Integration Level**: **Comprehensive**
**Coverage**: **100%** of AI operations traced
