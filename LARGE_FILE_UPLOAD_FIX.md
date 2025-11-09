# Large File Upload Fix Guide

## Common Issues with 20MB+ PDFs

When uploading large PDFs (20MB+), you may encounter:

1. **Request body size limits**
2. **Timeout errors** (processing takes too long)
3. **Memory issues**
4. **Network timeouts**

## Solutions

### 1. Increase Uvicorn Body Size Limit

Edit `backend-python/Dockerfile`:

```dockerfile
# Change the CMD line from:
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]

# To:
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--limit-max-requests", "1000", "--timeout-keep-alive", "300"]
```

### 2. Add File Size Configuration

Create/edit `backend-python/app/config.py` to add:

```python
# File upload settings
MAX_UPLOAD_SIZE = 100 * 1024 * 1024  # 100MB
UPLOAD_TIMEOUT = 600  # 10 minutes
```

### 3. Increase Request Timeout

Edit `docker-compose.yml` - add environment variable:

```yaml
backend-python:
  environment:
    - REQUEST_TIMEOUT=600
```

### 4. Optimize Graph RAG for Large Documents

For large documents, you may want to:

**Option A: Disable LLM fallback for faster processing**

Edit `backend-python/app/config.py`:
```python
use_llm_entity_fallback = False  # Use only spaCy, skip Claude
```

**Option B: Process in batches**

The system already chunks documents, but for very large files you can adjust chunk size in `backend-python/app/services/document_processor.py`.

### 5. Quick Fix - Apply All Changes

Run these commands:

```bash
# 1. Update Dockerfile
cat > backend-python/Dockerfile << 'EOF'
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create uploads directory
RUN mkdir -p /app/uploads

EXPOSE 8000

# Increased timeout and request limits
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--timeout-keep-alive", "600", "--limit-max-requests", "10000"]
EOF

# 2. Rebuild and restart
docker compose build backend-python
docker compose up -d backend-python
```

### 6. Alternative: Upload via CLI (Bypasses Frontend Limits)

```bash
# Upload directly to backend API with longer timeout
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@your-large-file.pdf" \
  --max-time 600 \
  -H "Accept: application/json"
```

## Diagnostic Steps

### Step 1: Check what error you're getting

```bash
# Watch backend logs while uploading
docker logs -f insightai-backend-python
```

### Step 2: Test with smaller file first

```bash
# Upload a small PDF to verify the pipeline works
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@test_graph_rag.txt"
```

### Step 3: Check container resources

```bash
# Check if container is running out of memory
docker stats insightai-backend-python
```

## Expected Processing Times

For a 20MB PDF (~50-100 pages):
- **PDF parsing**: 5-10 seconds
- **Chunking**: 2-5 seconds
- **Embedding generation**: 30-60 seconds
- **Entity extraction** (with LLM): 2-5 minutes
- **Relationship extraction** (with LLM): 3-6 minutes

**Total: 6-12 minutes**

## Recommendations for Large Files

### For Production:
1. **Add async processing** - Return immediately, process in background
2. **Add progress updates** - WebSocket or polling endpoint
3. **Disable LLM fallback** - Use only spaCy (faster)
4. **Increase chunk size** - Reduce total chunks
5. **Add file size validation** - Reject files > 50MB upfront

### Quick Settings for Large Files:

Edit `backend-python/app/config.py`:

```python
# Faster processing for large files
use_llm_entity_fallback = False  # Disable Claude
enable_relationship_extraction = True  # Can disable this too if needed

# Adjust chunk size
chunk_size = 2000  # Larger chunks = fewer API calls
chunk_overlap = 400
```

## Error Messages & Solutions

| Error | Cause | Solution |
|-------|-------|----------|
| "413 Request Entity Too Large" | Body size limit | Increase uvicorn `--limit-max-requests` |
| "504 Gateway Timeout" | Processing timeout | Increase `--timeout-keep-alive` |
| "Connection reset" | Network timeout | Use CLI upload or increase frontend timeout |
| "Out of memory" | Large file in memory | Increase Docker memory limit |
| No response after 60s | Default timeout | Apply timeout fixes above |

## Apply the Fix Now

Run this script:

```bash
#!/bin/bash
echo "Applying large file upload fixes..."

# Update Dockerfile with increased limits
sed -i 's/CMD \["uvicorn".*/CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--timeout-keep-alive", "600", "--limit-max-requests", "10000"]/' backend-python/Dockerfile

# Rebuild and restart
docker compose build backend-python
docker compose restart backend-python

echo "✅ Applied fixes. Try uploading your file now."
echo "Processing a 20MB PDF may take 6-12 minutes."
```

## Monitor Upload Progress

In one terminal:
```bash
docker logs -f insightai-backend-python
```

In another terminal:
```bash
# Upload your large file
curl -X POST http://localhost:8000/api/documents/upload \
  -F "file=@your-20mb-file.pdf" \
  --max-time 900 \
  -v
```

You should see logs showing:
- "Uploaded document: filename.pdf"
- "Created X chunks"
- "Stored X entities for chunk..."
- "Extracted X entities for document"
- "Extracted X relationships for document"
