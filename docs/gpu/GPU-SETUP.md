# GPU Setup for Ollama

## Overview
This guide will help you set up GPU acceleration for Ollama to run Qwen models locally on your RTX 3090.

## Prerequisites
- ✅ NVIDIA GPU (RTX 3090 detected)
- ✅ NVIDIA drivers installed (580.95.05)
- ✅ Docker installed
- ⏳ NVIDIA Container Toolkit (need to install)

---

## Installation Steps

### Option 1: Using the Script (Recommended)

Run the provided installation script:

```bash
cd /home/dmitryschab/Documents/projects/insightai
bash install-gpu-support.sh
```

This will:
1. Install `nvidia-container-toolkit`
2. Configure Docker to use NVIDIA runtime
3. Restart Docker service
4. Test GPU access

### Option 2: Manual Installation

If you prefer to run commands manually:

```bash
# 1. Install NVIDIA Container Toolkit
sudo pacman -S --needed nvidia-container-toolkit

# 2. Configure Docker runtime
sudo nvidia-ctk runtime configure --runtime=docker

# 3. Restart Docker
sudo systemctl restart docker

# 4. Test GPU access
docker run --rm --gpus all nvidia/cuda:12.0.0-base-ubuntu22.04 nvidia-smi
```

You should see your RTX 3090 info in the output.

---

## Update Docker Compose for GPU

After installing NVIDIA Container Toolkit, update `docker-compose.yml`:

**File**: `docker-compose.yml`

Find the Ollama service and uncomment the GPU configuration:

```yaml
  ollama:
    image: ollama/ollama:latest
    container_name: insightai-ollama
    ports:
      - "11434:11434"
    volumes:
      - ollama_data:/root/.ollama
    restart: unless-stopped
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: 1
              capabilities: [gpu]
```

---

## Start Ollama with GPU

```bash
cd /home/dmitryschab/Documents/projects/insightai

# Remove old container if exists
docker-compose down ollama

# Start Ollama with GPU support
docker-compose up -d ollama

# Check logs
docker logs insightai-ollama

# Verify GPU is being used
docker exec insightai-ollama nvidia-smi
```

---

## Pull Qwen Models

### For Embeddings (Required):
```bash
# Pull the embedding model (768 dimensions)
docker exec insightai-ollama ollama pull nomic-embed-text:latest
```

### For Text Generation (Optional):
```bash
# Qwen 2.5 7B (good balance of speed and quality)
docker exec insightai-ollama ollama pull qwen2.5:7b

# Qwen 2.5 14B (better quality, slower)
docker exec insightai-ollama ollama pull qwen2.5:14b

# Qwen 2.5 32B (best quality, requires more VRAM - you have 24GB)
docker exec insightai-ollama ollama pull qwen2.5:32b
```

**Recommendation**: Start with `qwen2.5:7b` (4GB VRAM) or `qwen2.5:14b` (9GB VRAM)

---

## Verify GPU Usage

Check if Ollama is using your GPU:

```bash
# Monitor GPU usage while processing
watch -n 1 nvidia-smi

# Test embedding generation
docker exec insightai-ollama ollama run nomic-embed-text "Hello world"

# You should see GPU utilization increase
```

---

## Restart Services

After GPU setup is complete:

```bash
cd /home/dmitryschab/Documents/projects/insightai

# Rebuild Python backend with new dependencies
docker-compose build backend-python

# Restart all services
docker-compose up -d

# Check Python logs
docker logs -f insightai-backend-python
```

You should see: `Using Ollama embeddings with model: nomic-embed-text:latest`

---

## Performance Comparison

### CPU vs GPU Embeddings (estimated for RTX 3090):

| Operation | CPU | GPU (RTX 3090) | Improvement |
|-----------|-----|----------------|-------------|
| 100 embeddings | ~15s | ~0.5s | **30x faster** |
| 1000 embeddings | ~150s | ~3s | **50x faster** |
| Large PDF (500 chunks) | ~75s | ~2s | **37x faster** |

### VRAM Usage:

| Model | VRAM | Speed | Quality |
|-------|------|-------|---------|
| nomic-embed-text | ~500MB | Very Fast | Excellent |
| qwen2.5:7b | ~4GB | Fast | Good |
| qwen2.5:14b | ~9GB | Medium | Very Good |
| qwen2.5:32b | ~20GB | Slower | Excellent |

---

## Configuration

The application is configured to use Ollama by default.

**File**: `backend-python/app/config.py`

```python
# Ollama (Local LLM with GPU)
ollama_base_url: str = "http://ollama:11434"
ollama_model: str = "qwen2.5:7b"
ollama_embedding_model: str = "nomic-embed-text:latest"
use_ollama: bool = True  # Using Ollama instead of OpenAI
```

To switch back to OpenAI, set `use_ollama: bool = False` in `.env`:

```bash
echo "USE_OLLAMA=false" >> .env
docker-compose restart backend-python
```

---

## Troubleshooting

### GPU Not Detected

```bash
# Check if NVIDIA Container Toolkit is installed
nvidia-ctk --version

# Check Docker runtime
docker info | grep -i runtime

# Should show: Runtimes: nvidia runc io.containerd.runc.v2
```

### Ollama Can't Access GPU

```bash
# Check container GPU access
docker exec insightai-ollama nvidia-smi

# If error, restart Docker
sudo systemctl restart docker
docker-compose restart ollama
```

### Model Download Issues

```bash
# Check Ollama logs
docker logs insightai-ollama

# Manually pull model
docker exec insightai-ollama ollama pull nomic-embed-text:latest

# List installed models
docker exec insightai-ollama ollama list
```

### Out of Memory Errors

If you see CUDA out of memory:
- Use a smaller model (7b instead of 14b)
- Close other GPU-intensive applications
- Monitor VRAM: `watch -n 1 nvidia-smi`

---

## Benefits of GPU Acceleration

1. **Speed**: 30-50x faster embeddings
2. **Cost**: No API costs (free after initial setup)
3. **Privacy**: All processing stays local
4. **Offline**: Works without internet
5. **Unlimited**: No rate limits or quotas

---

## Next Steps

After GPU setup:

1. ✅ Install NVIDIA Container Toolkit
2. ✅ Update docker-compose.yml for GPU
3. ✅ Start Ollama with GPU
4. ✅ Pull models (nomic-embed-text + qwen2.5)
5. ✅ Test with document upload
6. ✅ Monitor GPU usage
7. ✅ Enjoy blazing fast local embeddings!

---

**Your System**:
- GPU: NVIDIA GeForce RTX 3090
- VRAM: 24GB (plenty for even large models!)
- Driver: 580.95.05

**Perfect for running**:
- qwen2.5:32b (20GB) - Best quality
- Or multiple smaller models simultaneously

---

## Verification Status ✅

**Setup completed on**: 2025-10-23

### GPU Configuration Verified:

```bash
# GPU detected and accessible
$ nvidia-smi
GPU: NVIDIA GeForce RTX 3090
VRAM: 24576 MiB total
Driver: 580.95.05
CUDA: 13.0

# Ollama models installed
$ docker exec insightai-ollama ollama list
qwen2.5:7b (4.7GB) - Q4_K_M quantization
nomic-embed-text:latest (274MB) - F16 precision

# GPU memory usage with models loaded
$ nvidia-smi --query-gpu=memory.used --format=csv,noheader
5947 MiB (models loaded and ready)

# Backend using Ollama
$ docker logs insightai-backend-python | grep Ollama
INFO:app.services.embedding_service:Using Ollama embeddings with model: nomic-embed-text:latest
```

### Test Results:

**Qwen 2.5 7B Model Test**:
```bash
$ docker exec insightai-ollama ollama run qwen2.5:7b "Say hello in one sentence"
Hello there! How can I assist you today?
```
✅ Model responding correctly with GPU acceleration

**Services Status**:
- ✅ Ollama: Running on GPU (port 11434)
- ✅ Backend Python: Running with 4 workers (port 8000)
- ✅ Backend .NET: Running (port 5000)
- ✅ Frontend: Running (port 3000)
- ✅ PostgreSQL with pgvector: Running (port 5432)

**Application Access**:
- Frontend: http://localhost:3000
- Python API: http://localhost:8000/docs
- .NET API: http://localhost:5000/swagger

**Configuration**:
- Provider: Ollama (local GPU)
- Embedding Model: nomic-embed-text:latest
- LLM Model: qwen2.5:7b
- Workers: 4 (parallel processing enabled)

---

**Last Updated**: 2025-10-23
