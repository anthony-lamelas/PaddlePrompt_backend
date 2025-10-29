# Backend Refactoring Guide

## New Production-Ready Structure

The backend has been refactored into a clean, modular architecture following best practices:

```
PaddlePrompt_backend/
├── api.py                      # Original API (kept for backward compatibility)
├── api_refactored.py          # New refactored API entry point
├── src/
│   ├── config/                # Configuration and global variables
│   │   ├── __init__.py
│   │   └── globals.py         # All prompts, constants, and config values
│   ├── models/                # Pydantic models for validation
│   │   ├── __init__.py
│   │   ├── requests.py        # Request models (QueryRequest, etc.)
│   │   └── responses.py       # Response models (QueryResponse, etc.)
│   ├── routes/                # API route handlers (Blueprints)
│   │   ├── __init__.py
│   │   ├── health_routes.py   # Health check endpoints
│   │   └── query_routes.py    # Query-related endpoints
│   └── services/              # Business logic layer
│       ├── __init__.py
│       ├── query_service.py   # Document query logic
│       └── session_service.py # Session management logic
└── ...
```

## Key Improvements

### 1. **Separation of Concerns**
- **Routes**: Handle HTTP requests/responses
- **Services**: Contain business logic
- **Models**: Validate data with Pydantic
- **Config**: Centralize all configuration

### 2. **Type Safety with Pydantic**
All API requests and responses are validated using Pydantic models:
- `QueryRequest`: Validates incoming queries
- `QueryResponse`: Ensures consistent response format
- Type hints throughout for better IDE support

### 3. **Centralized Configuration** (`src/config/globals.py`)
All magic numbers and prompts are now in one place:
```python
LLM_MODEL = "gpt-3.5-turbo"
LLM_TEMPERATURE = 0.5
MAX_QUESTION_WORDS = 500
SYSTEM_PROMPT = "..."
```

### 4. **Service Layer**
Business logic is separated from HTTP handling:
- `QueryService`: Handles document querying with RAG
- `SessionService`: Manages conversation sessions

### 5. **Blueprint-Based Routing**
Flask Blueprints provide better organization and scalability:
- Easy to add new route modules
- Better testing capabilities
- Clear endpoint grouping

## Migration Guide

### Option 1: Use the Refactored API (Recommended)

Run the new refactored version:
```bash
python api_refactored.py
```

### Option 2: Keep Using Original API

The original `api.py` is still available and unchanged.

### Updating Your Code

If you want to integrate the refactored structure:

1. **Replace `api.py` with `api_refactored.py`**:
   ```bash
   mv api.py api_old.py
   mv api_refactored.py api.py
   ```

2. **Update `wsgi.py`** (already compatible):
   ```python
   from api import app
   ```

## Configuration

All configuration is in `src/config/globals.py`:

- **LLM Settings**: Temperature, model, penalties
- **Retriever Settings**: Number of documents, score threshold
- **API Limits**: Max words, conversation history size
- **Prompts**: System prompts for with/without history

## Benefits

1. **Easier Testing**: Each component can be tested independently
2. **Better Maintainability**: Clear structure makes changes easier
3. **Type Safety**: Pydantic catches errors before runtime
4. **Scalability**: Easy to add new endpoints and features
5. **Documentation**: Self-documenting with Pydantic models and docstrings

## Example: Adding a New Endpoint

1. Create the Pydantic models in `src/models/`
2. Create the service logic in `src/services/`
3. Create the route in `src/routes/`
4. Register the blueprint in `src/routes/__init__.py`

## Environment Variables

Required in `.env`:
```
FLASK_ENV=development  # or production
PINECONE_API_KEY=your_key
OPENAI_API_KEY=your_key
PORT=5000  # optional
```

## Testing

The refactored structure makes testing easier:

```python
from src.services.query_service import QueryService
from src.services.session_service import SessionService

# Test services independently
query_service = QueryService()
result = query_service.query_documents("Test question")
```

## Backward Compatibility

The API endpoints remain exactly the same:
- `/health`
- `/query` (GET, POST, OPTIONS)
- `/clear-session`
- `/sessions-info`

Responses are identical, just with better validation.
