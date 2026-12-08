# Granary Assistant support endpoint

The support API is `POST /api/granary-support/ask/`. It accepts a question (up to 500 characters), a `customer` or `farmer` role, a whitelisted page-context identifier (or `null`), and verified `topic_ids`.

Ollama runs locally. The backend defaults to `http://127.0.0.1:11434`, model `llama3.2:1b`, and a 20-second response timeout. These values can be overridden in `backend/.env`:

```dotenv
GRANARY_OLLAMA_BASE_URL=http://127.0.0.1:11434
GRANARY_OLLAMA_MODEL=llama3.2:1b
GRANARY_OLLAMA_TIMEOUT_SECONDS=20
```

Install Ollama and ensure the configured model is already present (`ollama list`). The application does not download models. The configured URL must be a local HTTP endpoint.

The model only selects an allowed topic identifier. Django returns that topic's server-controlled answer; generated factual text is never shown. The endpoint does not query customer, farmer, order, payment, or verification records. Requests containing common personal-data patterns are not forwarded to Ollama. Administrative-page requests receive general navigation guidance without calling the model.

Anonymous requests are limited to 5 per minute and authenticated requests to 15 per minute. Ollama failures return a generic service code; the frontend then uses the existing local knowledge matcher in Basic support mode.
