# syntheticDataGenerator

A conversational AI application with two primary functionalities: synthetic data generation and natural language data querying.

## Design

- [Phase 1: Synthetic Data Generation Engine](docs/specs/phase1-data-generation-design.md)

## Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and [Docker Compose](https://docs.docker.com/compose/)
- [gcloud CLI](https://cloud.google.com/sdk/docs/install) (for Vertex AI / Gemini access)

## Running locally

**1. Authenticate with Google Cloud**

```bash
gcloud auth application-default login
```

**2. Copy and fill in environment variables**

```bash
cp .env.example .env
```

Edit `.env` and set `GCP_PROJECT` and `GCP_LOCATION` to your GCP project and region.

**3. Start all services**

```bash
docker compose up
```

This starts:
- `app` — Django API on [http://localhost:8000](http://localhost:8000)
- `postgres` — PostgreSQL 15 on port 5432
- `langfuse` — Observability UI on [http://localhost:3000](http://localhost:3000)
- `langfuse-db` — PostgreSQL for Langfuse

**4. Run migrations**

```bash
docker compose exec app python manage.py migrate
```

## Running tests

```bash
docker compose exec app pytest
```

To run a specific test file:

```bash
docker compose exec app pytest src/apps/data_generation/tests/api/test_upload.py
```

To run with coverage:

```bash
docker compose exec app pytest --cov=apps
```

## API overview

Base URL: `http://localhost:8000/api/v1/generate-synthetic-data/`

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/upload` | Upload a `.sql`, `.txt`, or `.ddl` file |
| `GET` | `/generate` | Stream 3 preview rows per table |
| `POST` | `/modify` | Refine preview data via a prompt |
| `POST` | `/apply` | Generate full dataset and apply to DB |

Full API schema is available at [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/) once the app is running.
