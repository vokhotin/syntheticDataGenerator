# Phase 1: Synthetic Data Generation Engine — Design

**Date:** 2026-05-17
**Status:** Approved

---

## Overview

A Django REST API that accepts SQL DDL files, generates realistic synthetic data using Gemini 2.0 Flash via streaming, lets users preview and refine the output, then applies a full dataset to a target PostgreSQL database. Phase 1 covers the core data generation engine only; the UI is out of scope and will live in a separate repo.

---

## Architecture

### Approach

Django WSGI (uWSGI) with `StreamingHttpResponse` for Server-Sent Events (SSE). A single Django app `data_generation` owns all domain logic. Services follow the `BaseService` pattern from the reference repo (`act()` as single entrypoint, inputs set in `__init__`).

### Project Layout

```
src/
├── apps/
│   └── data_generation/
│       ├── api/
│       │   ├── serializers.py
│       │   └── views.py
│       ├── services/
│       │   ├── schema_extractor.py   # Parses DDL via Gemini function calling
│       │   ├── data_generator.py     # Streams preview rows from Gemini → PreviewData
│       │   ├── schema_applier.py     # Executes DDL to create tables in DB
│       │   └── data_applier.py       # Full generation + moves data to ApprovedData
│       ├── llm/
│       │   ├── client.py             # Google GenAI SDK client (Vertex AI auth)
│       │   └── prompts.py            # Prompt templates
│       ├── migrations/
│       ├── models.py
│       ├── urls.py
│       ├── apps.py
│       └── tests/
│           ├── conftest.py
│           ├── test_schema_extractor.py
│           ├── test_data_generator.py
│           ├── test_data_applier.py
│           └── api/
│               ├── test_upload.py
│               ├── test_generate.py
│               ├── test_apply.py
│               └── test_modify.py
├── core/
│   ├── conf/                  # Split settings (django-split-settings)
│   ├── services.py            # BaseService base class
│   └── settings.py
manage.py
```

### Tooling

Mirrors the education-backend reference repo exactly:
- **uv** — dependency management
- **ruff** — linting and formatting
- **mypy** — static type checking
- **pytest-django** — test runner
- **django-environ** — environment variable loading
- **django-split-settings** — settings modularisation
- **djangorestframework** — API layer
- **drf-spectacular** — OpenAPI schema generation

---

## Infrastructure & Environments

### Local (Docker Compose)

```yaml
services:
  app:          # Django + uWSGI
  postgres:     # PostgreSQL 15 (application DB)
  langfuse:     # Langfuse server (self-hosted, official image)
  langfuse-db:  # PostgreSQL for Langfuse
```

Vertex AI auth locally uses Application Default Credentials. Developers run `gcloud auth application-default login` once; credentials are mounted into the container via `GOOGLE_APPLICATION_CREDENTIALS` pointing to a service account key file, or via the standard ADC path.

### GCP

- **Cloud Run** — Django app (scales to zero, no cluster management)
- **Cloud SQL (PostgreSQL 15)** — application database
- **Vertex AI** — Gemini 2.0 Flash endpoint
- **Langfuse** — self-hosted on Cloud Run or Langfuse Cloud

Vertex AI auth on GCP uses Workload Identity attached to the Cloud Run service account — no key files, no code difference from local.

A single `ENVIRONMENT` env var (`local` / `production`) switches settings modules.

### Dockerfile

Multi-stage build (same pattern as education-backend):
1. `deps-compile` stage: uv exports `requirements.txt`
2. `base` stage: installs deps into slim Python image, copies `src/`
3. `web` target: runs uWSGI

---

## Data Models

```python
class UploadedFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    file_name = models.CharField(max_length=255)
    content = models.TextField()              # raw DDL text
    uploaded_at = models.DateTimeField(auto_now_add=True)


class GeneratedDataSet(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending"
        GENERATING = "generating"
        DONE = "done"
        FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    file = models.ForeignKey(UploadedFile, on_delete=models.CASCADE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    temperature = models.IntegerField(default=70)             # 0–100, converted to 0.0–1.0 for Gemini
    max_tokens = models.IntegerField(null=True, blank=True)   # None = unlimited
    last_modify_prompt = models.TextField(blank=True)         # stores the most recent /modify prompt for reference
    created_at = models.DateTimeField(auto_now_add=True)


class PreviewData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    dataset = models.ForeignKey(GeneratedDataSet, on_delete=models.CASCADE)
    table_name = models.CharField(max_length=255)
    row_data = models.JSONField()             # one row per record


class ApprovedData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    dataset = models.ForeignKey(GeneratedDataSet, on_delete=models.CASCADE)
    table_name = models.CharField(max_length=255)
    row_data = models.JSONField()
```

---

## API Design

Base path: `/api/v1/generate-synthetic-data/`

### `POST /upload`

Upload a DDL file and save it.

- **Body:** `multipart/form-data` with `file` field
- **Accepted extensions:** `.sql`, `.txt`, `.ddl`
- **Validation:** extension check, non-empty content
- **Response 201:**
  ```json
  {"id": "<UUID>"}
  ```
- **Response 400:** invalid extension or empty file

---

### `GET /generate`

Generate 3 preview rows per table using Gemini with streaming.

- **Query params:**
  - `fileId` (required) — UUID of an `UploadedFile`
  - `temperature` (optional, integer 0–100, default `70`; converted to 0.0–1.0 before passing to Gemini)
  - `maxTokens` (optional, default `null` = unlimited)
- **Creates** a `GeneratedDataSet` record
- **Response:** `text/event-stream` (SSE)

SSE event sequence:
```
data: {"event": "start", "generatedId": "<UUID>"}

data: {"event": "row", "table": "authors", "row": {"author_id": 1, "first_name": "Jane", ...}}

data: {"event": "row", "table": "books", "row": {...}}

data: {"event": "done"}
```

On error mid-stream:
```
data: {"event": "error", "message": "Generation failed: ..."}
```

Rows are written to `PreviewData` as they stream. `GeneratedDataSet.status` is set to `done` on completion, `failed` on error.

---

### `POST /apply`

Generate the full dataset and apply it to the database.

- **Body:**
  ```json
  {
      "generatedId": "<UUID>",
      "fileId": "<UUID>",
      "rowsPerTable": 100
  }
  ```
- **Validation:** `rowsPerTable` must be between 1 and 1000 inclusive
- **Response 400** if `rowsPerTable > 1000`:
  ```json
  {"error": "Row limit exceeded. Maximum allowed is 1000 rows per table."}
  ```
- **On success:**
  1. Calls Gemini (synchronous, non-streaming) to generate `rowsPerTable` rows per table using the schema and settings stored in `GeneratedDataSet`
  2. Executes DDL from `UploadedFile.content` to create tables in PostgreSQL
  3. Inserts rows into `ApprovedData` and into the newly created tables
  4. Deletes `PreviewData` rows for that dataset
- **Response 200:**
  ```json
  {"status": "applied"}
  ```

---

### `POST /modify`

Refine existing preview data via an LLM prompt.

- **Body:**
  ```json
  {
      "generatedId": "<UUID>",
      "prompt": "Make all first names Russian names."
  }
  ```
- Fetches current `PreviewData` rows, sends them + prompt to Gemini with streaming
- Replaces `PreviewData` rows in-place with LLM output
- **Response:** `text/event-stream` (same SSE format as `/generate`)

---

### Generation flow summary

| Step | Endpoint | Gemini call | Rows | Output |
|---|---|---|---|---|
| Preview | `GET /generate` | streaming | 3/table | `PreviewData` |
| Refine | `POST /modify` | streaming | replaces preview | `PreviewData` |
| Finalize | `POST /apply` | synchronous | 1–1000/table | `ApprovedData` + real tables |

---

## LLM Integration

### Gemini Client (`llm/client.py`)

```python
import google.genai as genai

client = genai.Client(vertexai=True, project=settings.GCP_PROJECT, location=settings.GCP_LOCATION)
```

Single module-level client, initialized at import time. Auth is automatic: ADC locally, Workload Identity on Cloud Run.

### Schema Extraction (`services/schema_extractor.py`)

A single non-streaming Gemini call with **structured output** (`response_schema`) converts raw DDL into a typed schema:

```python
class Column(BaseModel):
    name: str
    type: str
    nullable: bool
    unique: bool
    foreign_key: str | None   # e.g. "authors.author_id"

class Table(BaseModel):
    name: str
    columns: list[Column]
    depends_on: list[str]     # table names this table FK-references

class ParsedSchema(BaseModel):
    tables: list[Table]       # ordered: parents before children
```

Gemini receives the raw DDL and returns a `ParsedSchema`. The `depends_on` field drives FK-safe generation order.

### Data Generation (`services/data_generator.py`)

For each table in `depends_on` order:

1. Build prompt: table schema + already-generated parent rows (for valid FK values) + optional user prompt
2. Call Gemini with `response_schema=list[RowModel]` and streaming enabled
3. Parse each streamed chunk → write row to `PreviewData` → yield SSE event

Temperature and `max_tokens` from `GeneratedDataSet` are forwarded to every Gemini call.

### Observability (Langfuse)

Every Gemini call is wrapped in a Langfuse trace:
- One trace per API request (`/generate`, `/apply`, `/modify`)
- One span per Gemini call (schema extraction + per-table generation)
- Logged: prompt, model name, token counts, latency

---

## Error Handling

Typed exception hierarchy:

```python
class DataGenerationException(Exception): ...
class DDLParseException(DataGenerationException): ...
class GenerationLimitExceeded(DataGenerationException): ...
class SchemaApplyException(DataGenerationException): ...
```

A custom DRF exception handler maps these to HTTP responses. SSE streams that fail mid-generation emit a terminal error event before closing and set `GeneratedDataSet.status = "failed"`.

---

## Testing

Style mirrors education-backend: pytest + pytest-django, `pytestmark = pytest.mark.django_db`, `mixer` for fixture factories.

All Gemini calls are **mocked at the `llm/client.py` boundary** — tests never hit the real API.

| Layer | Coverage |
|---|---|
| Schema extraction | Mock returns `ParsedSchema`; verify FK-ordered table list |
| `DataGenerator` | Mock streams 3 rows/table; verify `PreviewData` created, SSE events correct |
| Apply validation | `rowsPerTable=1001` → 400; `rowsPerTable=1000` → passes |
| `SchemaApplier` | DDL executed against test DB; tables exist after call |
| `DataApplier` | `PreviewData` → `ApprovedData`; `PreviewData` emptied |
| Upload API | Valid file → 201 + UUID; invalid extension → 400 |
| Modify | Existing `PreviewData` replaced by mock LLM output |

Both unit tests (mocked DB + mocked Gemini) and integration tests (real test DB, mocked Gemini) are included.

---

## Out of Scope (Phase 1)

- UI (separate repo, later phase)
- Natural language querying (Phase 2+)
- Authentication / multi-tenancy
- Phase 2 and Phase 3 APIs
