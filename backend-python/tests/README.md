# InsightAI Backend Tests

## Overview
Comprehensive test suite for the InsightAI backend with >80% coverage target.

## Test Structure

```
tests/
├── conftest.py              # Shared fixtures and configuration
├── test_embedding_service.py    # Unit tests for embedding service
├── test_document_processor.py   # Unit tests for document processor
├── test_agent_service.py       # Unit tests for agent service
└── test_api_integration.py      # Integration tests for API endpoints
```

## Test Categories

Tests are marked with the following categories:

- `@pytest.mark.unit` - Fast unit tests for individual components
- `@pytest.mark.integration` - Integration tests for API endpoints
- `@pytest.mark.slow` - Tests that take longer to run
- `@pytest.mark.requires_db` - Tests requiring database connection
- `@pytest.mark.requires_llm` - Tests requiring LLM connection

## Running Tests

### Run all tests
```bash
pytest
```

### Run with coverage
```bash
pytest --cov=app --cov-report=html --cov-report=term
```

### Run specific test categories
```bash
# Unit tests only (fast)
pytest -m unit

# Integration tests only
pytest -m integration

# Exclude slow tests
pytest -m "not slow"
```

### Run specific test file
```bash
pytest tests/test_embedding_service.py -v
```

### Run specific test
```bash
pytest tests/test_embedding_service.py::TestEmbedText::test_embed_text_ollama -v
```

## Coverage Requirements

- Minimum coverage: 80%
- Coverage reports generated in `htmlcov/` directory
- Open `htmlcov/index.html` to view detailed coverage report

## Test Fixtures

### Database
- `db_session` - Clean SQLite database for each test
- `mock_db_session` - Mocked database for API tests

### Services
- `mock_llm` - Mocked LLM for testing
- `mock_embeddings` - Mocked embedding service
- `mock_agent_service` - Mocked agent service

### Data
- `sample_document_chunks` - Sample document chunks
- `sample_embeddings` - Sample embedding vectors

## Writing New Tests

### Unit Test Example
```python
@pytest.mark.unit
def test_my_function(mock_settings):
    \"\"\"Test description\"\"\"
    result = my_function()
    assert result == expected_value
```

### Integration Test Example
```python
@pytest.mark.integration
def test_api_endpoint(client, mock_db_session):
    \"\"\"Test API endpoint\"\"\"
    response = client.post("/api/endpoint", json={"data": "value"})
    assert response.status_code == 200
```

## CI/CD Integration

Tests run automatically on:
- Pull requests
- Main branch commits
- Pre-deployment

Failure to meet 80% coverage will fail the CI/CD pipeline.

## Troubleshooting

### Import Errors
If you get import errors, make sure you're in the backend-python directory:
```bash
cd /path/to/insightai/backend-python
export PYTHONPATH=$PYTHONPATH:$(pwd)
pytest
```

### Database Issues
Tests use SQLite for speed. If you need PostgreSQL:
```bash
pytest -m "requires_db" --db-url="postgresql://..."
```

### Slow Tests
Skip slow tests during development:
```bash
pytest -m "not slow"
```
