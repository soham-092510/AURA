# AURA API Reference (v0.1)

Base path: `/api/v1`

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | Live status of Ollama, SQLite, document/report counts, and honest capability flags |
| `GET` | `/models` | Lists detected local Ollama models and cloud adapter status |
| `GET` | `/privacy` | Active local-first privacy policy |
| `GET` | `/audit` | Recent permission-tagged audit events |
| `POST` | `/chat` | Send conversation through `ModelGateway` (local-first; 403 if cloud blocked, 503 if Ollama offline) |
| `POST` | `/claims/extract` | Extract atomic claims (optional LLM with deterministic fallback) |
| `POST` | `/claims/check` | Check a single claim against deterministic tools, context, docs, and history |
| `POST` | `/verify` | Full end-to-end verification pipeline with SQLite report persistence |
| `POST` | `/documents/upload` | Securely ingest `.txt`, `.md`, `.markdown`, or `.pdf` (size + extension validated) |
| `GET` | `/documents` | List uploaded documents |
| `DELETE` | `/documents/{doc_id}` | Remove document, chunks, and stored file |
| `GET` | `/reports` | List report summaries (newest first) |
| `GET` | `/reports/{report_id}` | Fetch full report including claim verdicts and evidence passages |

Interactive OpenAPI docs are served at `http://127.0.0.1:8000/docs` when the backend is running.
