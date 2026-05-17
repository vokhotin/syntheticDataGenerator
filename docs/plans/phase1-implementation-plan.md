# Synthetic Data Generator Phase 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Django REST API that accepts SQL DDL files, generates synthetic data via Gemini 2.0 Flash with streaming SSE, and applies it to PostgreSQL.

**Architecture:** Single Django app (`data_generation`) with DRF views. `StreamingHttpResponse` + Server-Sent Events for `/generate` and `/modify`. Gemini structured output (`response_schema=ParsedSchema`) for schema extraction; Gemini streaming (`generate_content_stream`) + JSON mode for row generation; Gemini synchronous call for full dataset apply. All Gemini calls traced via Langfuse.

**Tech Stack:** Python 3.13, Django 5.2, djangorestframework, drf-spectacular, google-genai SDK, Pydantic v2, psycopg v3, Langfuse, gunicorn, Docker, Docker Compose, uv, ruff, mypy, pytest-django, pytest-mock, mixer.

**Design spec:** [docs/specs/phase1-data-generation-design.md](../specs/phase1-data-generation-design.md)

---

## File Map

| File | Responsibility |
|---|---|
| `pyproject.toml` | Dependencies, ruff config, pytest config |
| `mypy.ini` | Type checking configuration |
| `.env.example` | Required environment variables template |
| `Dockerfile` | Multi-stage container build |
| `compose.yml` | Local dev services (app, postgres, langfuse) |
| `conftest.py` | Root pytest plugin registration |
| `src/manage.py` | Django management CLI entry point |
| `src/core/__init__.py` | Empty package marker |
| `src/core/services.py` | `BaseService` abstract class |
| `src/core/exceptions.py` | Custom DRF exception handler |
| `src/core/settings.py` | Split-settings entry point |
| `src/core/wsgi.py` | WSGI entry point for gunicorn |
| `src/core/urls.py` | Root URL configuration |
| `src/core/conf/__init__.py` | Empty package marker |
| `src/core/conf/app.py` | `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` |
| `src/core/conf/db.py` | `DATABASES` from env |
| `src/core/conf/installed_apps.py` | `INSTALLED_APPS` |
| `src/core/conf/middleware.py` | `MIDDLEWARE` |
| `src/core/conf/rest_framework.py` | `REST_FRAMEWORK` settings + exception handler |
| `src/core/conf/gemini.py` | `GCP_PROJECT`, `GCP_LOCATION`, `GEMINI_MODEL` |
| `src/core/conf/langfuse.py` | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` |
| `src/apps/__init__.py` | Empty package marker |
| `src/apps/data_generation/__init__.py` | Empty package marker |
| `src/apps/data_generation/apps.py` | `DataGenerationConfig` |
| `src/apps/data_generation/models.py` | `UploadedFile`, `GeneratedDataSet`, `PreviewData`, `ApprovedData` |
| `src/apps/data_generation/exceptions.py` | `DataGenerationException` hierarchy |
| `src/apps/data_generation/urls.py` | App URL routes |
| `src/apps/data_generation/llm/__init__.py` | Empty package marker |
| `src/apps/data_generation/llm/client.py` | Gemini client singleton (`get_client()`) |
| `src/apps/data_generation/llm/tracer.py` | Langfuse client singleton (`get_langfuse()`) |
| `src/apps/data_generation/llm/prompts.py` | Prompt templates + `build_generation_prompt()` |
| `src/apps/data_generation/services/__init__.py` | Empty package marker |
| `src/apps/data_generation/services/schema_extractor.py` | `ParsedSchema` Pydantic models + `SchemaExtractor` |
| `src/apps/data_generation/services/data_generator.py` | `DataGenerator` (streaming preview, 3 rows/table) |
| `src/apps/data_generation/services/schema_applier.py` | `SchemaApplier` (executes DDL against DB) |
| `src/apps/data_generation/services/data_applier.py` | `DataApplier` (full generation + insert to DB) |
| `src/apps/data_generation/services/data_modifier.py` | `DataModifier` (streaming modify) |
| `src/apps/data_generation/api/__init__.py` | Empty package marker |
| `src/apps/data_generation/api/serializers.py` | Request serializers for all endpoints |
| `src/apps/data_generation/api/views.py` | All API views |
| `src/apps/data_generation/tests/__init__.py` | Empty package marker |
| `src/apps/data_generation/tests/conftest.py` | Shared fixtures: `mock_gemini`, `sample_ddl`, `uploaded_file`, `dataset` |
| `src/apps/data_generation/tests/test_schema_extractor.py` | `SchemaExtractor` unit tests |
| `src/apps/data_generation/tests/test_data_generator.py` | `DataGenerator` unit tests |
| `src/apps/data_generation/tests/test_data_applier.py` | `DataApplier` unit tests |
| `src/apps/data_generation/tests/test_data_modifier.py` | `DataModifier` unit tests |
| `src/apps/data_generation/tests/api/__init__.py` | Empty package marker |
| `src/apps/data_generation/tests/api/test_upload.py` | Upload API integration tests |
| `src/apps/data_generation/tests/api/test_generate.py` | Generate API integration tests |
| `src/apps/data_generation/tests/api/test_apply.py` | Apply API integration tests |
| `src/apps/data_generation/tests/api/test_modify.py` | Modify API integration tests |

---

### Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`
- Create: `mypy.ini`
- Create: `.env.example`
- Modify: `.gitignore`

- [ ] **Step 1: Create `pyproject.toml`**

```toml
[project]
name = "synthetic-data-generator"
version = "0.1.0"
requires-python = ">=3.13"
dependencies = [
    "django>=5.2,<5.3",
    "djangorestframework>=3.14.0,<4.0.0",
    "drf-spectacular>=0.28.0,<1.0.0",
    "django-environ>=0.12.0,<1.0.0",
    "django-split-settings>=1.2.0,<2.0.0",
    "psycopg[binary]>=3.2.9,<4.0.0",
    "google-genai>=1.0.0",
    "langfuse>=3.0.0",
    "pydantic>=2.0.0",
    "whitenoise>=6.5.0,<7.0.0",
    "gunicorn>=23.0.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0.0",
    "pytest-django>=4.9.0",
    "pytest-mock>=3.14.0",
    "pytest-cov>=7.0.0",
    "mixer>=7.2.2",
    "ruff>=0.9.0",
    "mypy>=1.6.0",
    "django-stubs>=5.2.0",
    "djangorestframework-stubs>=3.14.0",
]

[tool.ruff]
line-length = 160
target-version = "py313"

[tool.ruff.lint]
select = ["ALL"]
ignore = [
    "ANN", "D100", "D101", "D102", "D103", "D104", "D105", "D106", "D107",
    "D203", "D213", "E501", "COM812", "ISC001", "RUF012", "S101",
    "TC001", "TC002", "TC003", "TRY003", "EM101", "EM102",
    "FBT001", "FBT002", "FBT003", "PLR2004", "S311",
]

[tool.ruff.lint.isort]
known-local-folder = ["apps", "core"]

[tool.ruff.lint.flake8-tidy-imports]
ban-relative-imports = "all"

[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "core.settings"
pythonpath = ["src"]
addopts = "--reuse-db"
python_files = "test*.py"

[tool.mypy]
plugins = ["mypy_django_plugin.main", "mypy_drf_plugin.main"]
strict = false
ignore_missing_imports = true

[tool.django-stubs]
django_settings_module = "core.settings"
```

- [ ] **Step 2: Create `mypy.ini`**

```ini
[mypy]
plugins = mypy_django_plugin.main, mypy_drf_plugin.main
ignore_missing_imports = True
strict = False

[mypy.plugins.django-stubs]
django_settings_module = "core.settings"
```

- [ ] **Step 3: Create `.env.example`**

```bash
# Django
SECRET_KEY=change-me-in-production
DEBUG=True
ALLOWED_HOSTS=*

# PostgreSQL
POSTGRES_DB=synthetic_data
POSTGRES_USER=postgres
POSTGRES_PASSWORD=secret
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# Google Cloud / Vertex AI
GCP_PROJECT=your-gcp-project-id
GCP_LOCATION=us-central1
GEMINI_MODEL=gemini-2.0-flash-001

# Langfuse
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_HOST=http://langfuse:3000
```

- [ ] **Step 4: Add to `.gitignore`**

Append to existing `.gitignore`:
```
.env
.venv/
__pycache__/
*.py[cod]
*.egg-info/
.mypy_cache/
.ruff_cache/
.pytest_cache/
htmlcov/
```

- [ ] **Step 5: Install dependencies**

```bash
uv sync
```

Expected: `.venv/` created, `uv.lock` generated, no errors.

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml mypy.ini .env.example .gitignore uv.lock
git commit -m "chore: project scaffolding — uv, ruff, mypy, pytest"
```

---

### Task 2: Django core setup

**Files:**
- Create: `src/manage.py`
- Create: `src/core/__init__.py`
- Create: `src/core/services.py`
- Create: `src/core/exceptions.py`
- Create: `src/core/settings.py`
- Create: `src/core/wsgi.py`
- Create: `src/core/urls.py`
- Create: `src/core/conf/__init__.py`
- Create: `src/core/conf/app.py`
- Create: `src/core/conf/db.py`
- Create: `src/core/conf/installed_apps.py`
- Create: `src/core/conf/middleware.py`
- Create: `src/core/conf/rest_framework.py`
- Create: `src/core/conf/gemini.py`
- Create: `src/core/conf/langfuse.py`
- Create: `src/apps/__init__.py`

- [ ] **Step 1: Create `src/manage.py`**

```python
#!/usr/bin/env python
import os
import sys


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Create `src/core/services.py`**

```python
from abc import ABCMeta, abstractmethod
from collections.abc import Callable
from typing import Any


class BaseService(metaclass=ABCMeta):
    def __call__(self) -> Any:
        self.validate()
        return self.act()

    def get_validators(self) -> list[Callable]:
        return []

    def validate(self) -> None:
        for validator in self.get_validators():
            validator()

    @abstractmethod
    def act(self) -> Any:
        raise NotImplementedError
```

- [ ] **Step 3: Create `src/core/exceptions.py`**

```python
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import exception_handler


def custom_exception_handler(exc: Exception, context: dict) -> Response | None:
    from apps.data_generation.exceptions import DataGenerationException, GenerationLimitExceeded

    if isinstance(exc, GenerationLimitExceeded):
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    if isinstance(exc, DataGenerationException):
        return Response({"error": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return exception_handler(exc, context)
```

- [ ] **Step 4: Create `src/core/settings.py`**

```python
from split_settings.tools import include

include(
    "conf/app.py",
    "conf/db.py",
    "conf/installed_apps.py",
    "conf/middleware.py",
    "conf/rest_framework.py",
    "conf/gemini.py",
    "conf/langfuse.py",
)
```

- [ ] **Step 5: Create `src/core/conf/app.py`**

```python
import environ

env = environ.Env()
environ.Env.read_env()

SECRET_KEY = env("SECRET_KEY", default="dev-secret-key-change-in-production")
DEBUG = env.bool("DEBUG", default=True)
ALLOWED_HOSTS: list[str] = env.list("ALLOWED_HOSTS", default=["*"])
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
ROOT_URLCONF = "core.urls"
WSGI_APPLICATION = "core.wsgi.application"
STATIC_URL = "/static/"
```

- [ ] **Step 6: Create `src/core/conf/db.py`**

```python
import environ

env = environ.Env()

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="synthetic_data"),
        "USER": env("POSTGRES_USER", default="postgres"),
        "PASSWORD": env("POSTGRES_PASSWORD", default="secret"),
        "HOST": env("POSTGRES_HOST", default="localhost"),
        "PORT": env("POSTGRES_PORT", default="5432"),
    }
}
```

- [ ] **Step 7: Create `src/core/conf/installed_apps.py`**

```python
INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "drf_spectacular",
    "apps.data_generation",
]
```

- [ ] **Step 8: Create `src/core/conf/middleware.py`**

```python
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]
```

- [ ] **Step 9: Create `src/core/conf/rest_framework.py`**

```python
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.custom_exception_handler",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Synthetic Data Generator API",
    "VERSION": "1.0.0",
}
```

- [ ] **Step 10: Create `src/core/conf/gemini.py`**

```python
import environ

env = environ.Env()

GCP_PROJECT: str = env("GCP_PROJECT", default="")
GCP_LOCATION: str = env("GCP_LOCATION", default="us-central1")
GEMINI_MODEL: str = env("GEMINI_MODEL", default="gemini-2.0-flash-001")
```

- [ ] **Step 11: Create `src/core/conf/langfuse.py`**

```python
import environ

env = environ.Env()

LANGFUSE_PUBLIC_KEY: str = env("LANGFUSE_PUBLIC_KEY", default="")
LANGFUSE_SECRET_KEY: str = env("LANGFUSE_SECRET_KEY", default="")
LANGFUSE_HOST: str = env("LANGFUSE_HOST", default="http://localhost:3000")
```

- [ ] **Step 12: Create `src/core/wsgi.py`**

```python
import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
application = get_wsgi_application()
```

- [ ] **Step 13: Create `src/core/urls.py`**

```python
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/schema/swagger-ui/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/v1/generate-synthetic-data/", include("apps.data_generation.urls")),
]
```

- [ ] **Step 14: Create empty package markers**

```bash
touch src/core/__init__.py src/core/conf/__init__.py src/apps/__init__.py
```

- [ ] **Step 15: Verify Django starts**

```bash
cd src && python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 16: Commit**

```bash
git add src/
git commit -m "feat: Django core setup with split settings and BaseService"
```

---

### Task 3: Docker setup

**Files:**
- Create: `Dockerfile`
- Create: `compose.yml`

- [ ] **Step 1: Create `Dockerfile`**

```dockerfile
ARG PYTHON_VERSION=3.13

FROM ghcr.io/astral-sh/uv:0.6-alpine AS deps-compile
WORKDIR /
COPY uv.lock pyproject.toml /
RUN uv export --no-dev -o /requirements.txt

FROM python:${PYTHON_VERSION}-slim-bookworm AS base
ENV PYTHONUTF8=1
ENV PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir --upgrade pip
COPY --from=deps-compile /requirements.txt /
RUN pip install --no-cache-dir -r /requirements.txt

WORKDIR /src
COPY src /src

ARG RELEASE=unset
ENV RELEASE=$RELEASE

FROM base AS web
HEALTHCHECK CMD python manage.py check || exit 1
CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "120"]
```

- [ ] **Step 2: Create `compose.yml`**

```yaml
services:
  app:
    build:
      context: .
      target: web
    ports:
      - "8000:8000"
    env_file:
      - .env
    volumes:
      - ~/.config/gcloud:/root/.config/gcloud:ro
    depends_on:
      - postgres

  postgres:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: synthetic_data
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: secret
    ports:
      - "5432:5432"
    volumes:
      - db-data:/var/lib/postgresql/data

  langfuse-db:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: langfuse
      POSTGRES_USER: langfuse
      POSTGRES_PASSWORD: langfuse_secret
    volumes:
      - langfuse-db-data:/var/lib/postgresql/data

  langfuse:
    image: langfuse/langfuse:3
    depends_on:
      - langfuse-db
    ports:
      - "3000:3000"
    environment:
      DATABASE_URL: postgresql://langfuse:langfuse_secret@langfuse-db:5432/langfuse
      NEXTAUTH_SECRET: local-dev-secret-change-me
      NEXTAUTH_URL: http://localhost:3000
      SALT: local-dev-salt-change-me
      TELEMETRY_ENABLED: "false"

volumes:
  db-data:
  langfuse-db-data:
```

- [ ] **Step 3: Copy `.env.example` to `.env` and fill in values**

```bash
cp .env.example .env
```

Set `GCP_PROJECT` to your GCP project ID. Leave other values as defaults for local dev.

- [ ] **Step 4: Verify Docker build**

```bash
docker compose build
```

Expected: Build completes without errors.

- [ ] **Step 5: Commit**

```bash
git add Dockerfile compose.yml
git commit -m "feat: Docker and Docker Compose setup"
```

---

### Task 4: data_generation app — models and exceptions

**Files:**
- Create: `src/apps/data_generation/__init__.py`
- Create: `src/apps/data_generation/apps.py`
- Create: `src/apps/data_generation/models.py`
- Create: `src/apps/data_generation/exceptions.py`
- Create: `src/apps/data_generation/migrations/__init__.py`

- [ ] **Step 1: Create `src/apps/data_generation/apps.py`**

```python
from django.apps import AppConfig


class DataGenerationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.data_generation"
```

- [ ] **Step 2: Create `src/apps/data_generation/exceptions.py`**

```python
class DataGenerationException(Exception):
    pass


class DDLParseException(DataGenerationException):
    pass


class GenerationLimitExceeded(DataGenerationException):
    pass


class SchemaApplyException(DataGenerationException):
    pass
```

- [ ] **Step 3: Create `src/apps/data_generation/models.py`**

```python
import uuid

from django.db import models


class UploadedFile(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255)
    content = models.TextField()
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "uploaded_files"


class GeneratedDataSet(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        GENERATING = "generating", "Generating"
        DONE = "done", "Done"
        FAILED = "failed", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file = models.ForeignKey(UploadedFile, on_delete=models.CASCADE, related_name="datasets")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    temperature = models.IntegerField(default=70)
    max_tokens = models.IntegerField(null=True, blank=True)
    last_modify_prompt = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "generated_datasets"


class PreviewData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dataset = models.ForeignKey(GeneratedDataSet, on_delete=models.CASCADE, related_name="preview_rows")
    table_name = models.CharField(max_length=255)
    row_data = models.JSONField()

    class Meta:
        db_table = "preview_data"


class ApprovedData(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    dataset = models.ForeignKey(GeneratedDataSet, on_delete=models.CASCADE, related_name="approved_rows")
    table_name = models.CharField(max_length=255)
    row_data = models.JSONField()

    class Meta:
        db_table = "approved_data"
```

- [ ] **Step 4: Create empty package markers**

```bash
touch src/apps/data_generation/__init__.py src/apps/data_generation/migrations/__init__.py
```

- [ ] **Step 5: Generate migration**

```bash
cd src && python manage.py makemigrations data_generation
```

Expected: `Migrations for 'data_generation': apps/data_generation/migrations/0001_initial.py`

- [ ] **Step 6: Verify migration runs against local Postgres**

Start Postgres first if not running:
```bash
docker compose up postgres -d
```

Then:
```bash
cd src && python manage.py migrate
```

Expected: All migrations applied without errors.

- [ ] **Step 7: Commit**

```bash
git add src/apps/
git commit -m "feat: data_generation app — models and exceptions"
```

---

### Task 5: Test infrastructure

**Files:**
- Create: `conftest.py`
- Create: `src/apps/data_generation/tests/__init__.py`
- Create: `src/apps/data_generation/tests/conftest.py`
- Create: `src/apps/data_generation/tests/api/__init__.py`

- [ ] **Step 1: Create root `conftest.py`**

```python
pytest_plugins: list[str] = []
```

- [ ] **Step 2: Create `src/apps/data_generation/tests/conftest.py`**

```python
import json
from unittest.mock import MagicMock

import pytest
from mixer.backend.django import mixer

from apps.data_generation.models import GeneratedDataSet, UploadedFile
from apps.data_generation.services.schema_extractor import Column, ParsedSchema, Table

pytestmark = pytest.mark.django_db

SAMPLE_DDL = """\
CREATE TABLE authors (
    author_id INT PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL
);

CREATE TABLE books (
    book_id INT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    author_id INT REFERENCES authors(author_id)
);
"""

SAMPLE_SCHEMA = ParsedSchema(
    tables=[
        Table(
            name="authors",
            columns=[
                Column(name="author_id", type="INT", nullable=False, unique=True),
                Column(name="first_name", type="VARCHAR(100)", nullable=False, unique=False),
                Column(name="last_name", type="VARCHAR(100)", nullable=False, unique=False),
            ],
            depends_on=[],
        ),
        Table(
            name="books",
            columns=[
                Column(name="book_id", type="INT", nullable=False, unique=True),
                Column(name="title", type="VARCHAR(255)", nullable=False, unique=False),
                Column(
                    name="author_id",
                    type="INT",
                    nullable=True,
                    unique=False,
                    foreign_key="authors.author_id",
                ),
            ],
            depends_on=["authors"],
        ),
    ]
)

SAMPLE_AUTHORS = [
    {"author_id": 1, "first_name": "Jane", "last_name": "Austen"},
    {"author_id": 2, "first_name": "George", "last_name": "Orwell"},
    {"author_id": 3, "first_name": "Mark", "last_name": "Twain"},
]

SAMPLE_BOOKS = [
    {"book_id": 1, "title": "Pride and Prejudice", "author_id": 1},
    {"book_id": 2, "title": "1984", "author_id": 2},
    {"book_id": 3, "title": "Adventures of Tom Sawyer", "author_id": 3},
]


def _make_stream_chunks(data: list[dict]) -> list[MagicMock]:
    """Create mock streaming chunks that yield JSON text."""
    full_json = json.dumps(data)
    chunk = MagicMock()
    chunk.text = full_json
    return [chunk]


@pytest.fixture
def sample_ddl() -> str:
    return SAMPLE_DDL


@pytest.fixture
def uploaded_file(sample_ddl: str) -> UploadedFile:
    return mixer.blend(UploadedFile, content=sample_ddl, file_name="schema.sql")


@pytest.fixture
def dataset(uploaded_file: UploadedFile) -> GeneratedDataSet:
    return mixer.blend(
        GeneratedDataSet,
        file=uploaded_file,
        status=GeneratedDataSet.Status.PENDING,
        temperature=70,
        max_tokens=None,
    )


@pytest.fixture
def mock_gemini(mocker) -> MagicMock:
    """
    Patches get_client in every service module.
    - generate_content returns ParsedSchema for schema extraction calls
    - generate_content_stream returns JSON rows for generation calls
    """
    mock_client = MagicMock()

    # Schema extraction: structured output
    schema_response = MagicMock()
    schema_response.parsed = SAMPLE_SCHEMA
    mock_client.models.generate_content.return_value = schema_response

    # Row generation: streaming JSON
    mock_client.models.generate_content_stream.side_effect = [
        iter(_make_stream_chunks(SAMPLE_AUTHORS)),
        iter(_make_stream_chunks(SAMPLE_BOOKS)),
        iter(_make_stream_chunks(SAMPLE_AUTHORS)),  # extra calls for modify/apply
        iter(_make_stream_chunks(SAMPLE_BOOKS)),
    ]

    for module in [
        "apps.data_generation.services.schema_extractor",
        "apps.data_generation.services.data_generator",
        "apps.data_generation.services.data_applier",
        "apps.data_generation.services.data_modifier",
    ]:
        mocker.patch(f"{module}.get_client", return_value=mock_client)

    return mock_client
```

- [ ] **Step 3: Create empty `__init__.py` files**

```bash
touch src/apps/data_generation/tests/__init__.py src/apps/data_generation/tests/api/__init__.py
```

- [ ] **Step 4: Verify pytest discovers tests**

```bash
uv run pytest src/apps/data_generation/tests/ --collect-only
```

Expected: `no tests ran` (no test files yet), no import errors.

- [ ] **Step 5: Commit**

```bash
git add conftest.py src/apps/data_generation/tests/
git commit -m "test: shared fixtures and test infrastructure"
```

---

### Task 6: Gemini client and prompts

**Files:**
- Create: `src/apps/data_generation/llm/__init__.py`
- Create: `src/apps/data_generation/llm/client.py`
- Create: `src/apps/data_generation/llm/tracer.py`
- Create: `src/apps/data_generation/llm/prompts.py`

- [ ] **Step 1: Create `src/apps/data_generation/llm/client.py`**

```python
import google.genai as genai
from django.conf import settings

_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(
            vertexai=True,
            project=settings.GCP_PROJECT,
            location=settings.GCP_LOCATION,
        )
    return _client
```

- [ ] **Step 2: Create `src/apps/data_generation/llm/tracer.py`**

```python
from django.conf import settings
from langfuse import Langfuse

_langfuse: Langfuse | None = None


def get_langfuse() -> Langfuse:
    global _langfuse
    if _langfuse is None:
        _langfuse = Langfuse(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            host=settings.LANGFUSE_HOST,
        )
    return _langfuse
```

- [ ] **Step 3: Create `src/apps/data_generation/llm/prompts.py`**

```python
from __future__ import annotations

import json

SCHEMA_EXTRACTION_PROMPT = """\
You are a SQL schema analyst. Given the DDL statements below, extract the complete schema structure.

DDL:
{ddl}

Return a JSON object matching the required schema. The tables list MUST be ordered so that tables
with no foreign key dependencies appear first, followed by tables that reference them.

For each column, set foreign_key to "referenced_table.referenced_column" if it is a FK, else null.
For each table, depends_on lists every table name that this table has a FK pointing to.
"""

DATA_GENERATION_PROMPT = """\
You are a synthetic data generator. Generate exactly {count} realistic rows for this table.

Table schema (JSON):
{table_schema}

{parent_context}
Requirements:
- Generate exactly {count} rows as a JSON array of objects
- Data must be realistic and internally consistent
- For FK columns, use only values that appear in the parent rows provided above
- Column names in each row must exactly match the schema

{user_prompt}
"""

MODIFY_PROMPT = """\
You are a data modification assistant. Modify the synthetic data below according to the instructions.

Current data (JSON object: table name → array of rows):
{current_data}

Instructions:
{instruction}

Return the complete modified dataset as a JSON object with the same structure.
Preserve all tables and maintain referential integrity between FK and PK columns.
"""


def build_generation_prompt(
    table_schema_json: str,
    parent_rows: dict[str, list[dict]],
    count: int,
    user_prompt: str = "",
) -> str:
    parent_context = ""
    if parent_rows:
        parent_context = f"Parent table rows for FK reference:\n{json.dumps(parent_rows, indent=2)}\n"
    extra = f"Additional instructions: {user_prompt}" if user_prompt else ""
    return DATA_GENERATION_PROMPT.format(
        count=count,
        table_schema=table_schema_json,
        parent_context=parent_context,
        user_prompt=extra,
    )
```

- [ ] **Step 4: Create empty `__init__.py`**

```bash
touch src/apps/data_generation/llm/__init__.py
```

- [ ] **Step 5: Commit**

```bash
git add src/apps/data_generation/llm/
git commit -m "feat: Gemini client singleton and Langfuse tracer"
```

---

### Task 7: Schema extractor service

**Files:**
- Create: `src/apps/data_generation/services/__init__.py`
- Create: `src/apps/data_generation/services/schema_extractor.py`
- Create: `src/apps/data_generation/tests/test_schema_extractor.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/test_schema_extractor.py`:
```python
import pytest

from apps.data_generation.exceptions import DDLParseException
from apps.data_generation.services.schema_extractor import SchemaExtractor
from apps.data_generation.tests.conftest import SAMPLE_SCHEMA

pytestmark = pytest.mark.django_db


def test_schema_extractor_returns_parsed_schema(mock_gemini, sample_ddl):
    result = SchemaExtractor(sample_ddl)()
    assert result == SAMPLE_SCHEMA


def test_schema_extractor_orders_tables_by_dependency(mock_gemini, sample_ddl):
    result = SchemaExtractor(sample_ddl)()
    table_names = [t.name for t in result.tables]
    assert table_names.index("authors") < table_names.index("books")


def test_schema_extractor_raises_on_gemini_error(mocker, sample_ddl):
    mock_client = mocker.patch(
        "apps.data_generation.services.schema_extractor.get_client"
    )
    mock_client.return_value.models.generate_content.side_effect = RuntimeError("API error")

    with pytest.raises(DDLParseException, match="Failed to parse DDL schema"):
        SchemaExtractor(sample_ddl)()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest src/apps/data_generation/tests/test_schema_extractor.py -v
```

Expected: `ImportError` or `ModuleNotFoundError` for `schema_extractor`.

- [ ] **Step 3: Create `src/apps/data_generation/services/schema_extractor.py`**

```python
from __future__ import annotations

from google.genai import types
from pydantic import BaseModel

from apps.data_generation.exceptions import DDLParseException
from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import SCHEMA_EXTRACTION_PROMPT
from apps.data_generation.llm.tracer import get_langfuse
from core.services import BaseService
from django.conf import settings


class Column(BaseModel):
    name: str
    type: str
    nullable: bool
    unique: bool
    foreign_key: str | None = None


class Table(BaseModel):
    name: str
    columns: list[Column]
    depends_on: list[str] = []


class ParsedSchema(BaseModel):
    tables: list[Table]


class SchemaExtractor(BaseService):
    def __init__(self, ddl: str) -> None:
        self.ddl = ddl

    def act(self) -> ParsedSchema:
        lf = get_langfuse()
        generation = lf.generation(
            name="extract-schema",
            model=settings.GEMINI_MODEL,
            input=self.ddl,
        )
        client = get_client()
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=SCHEMA_EXTRACTION_PROMPT.format(ddl=self.ddl),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ParsedSchema,
                ),
            )
            result: ParsedSchema = response.parsed
            generation.end(output=result.model_dump_json())
            return result
        except DDLParseException:
            raise
        except Exception as exc:
            generation.end(level="ERROR", status_message=str(exc))
            raise DDLParseException(f"Failed to parse DDL schema: {exc}") from exc
```

- [ ] **Step 4: Create empty `__init__.py`**

```bash
touch src/apps/data_generation/services/__init__.py
```

- [ ] **Step 5: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/test_schema_extractor.py -v
```

Expected: 3 tests PASS.

- [ ] **Step 6: Commit**

```bash
git add src/apps/data_generation/services/ src/apps/data_generation/tests/test_schema_extractor.py
git commit -m "feat: SchemaExtractor service with Gemini structured output"
```

---

### Task 8: Data generator service (streaming preview)

**Files:**
- Create: `src/apps/data_generation/services/data_generator.py`
- Create: `src/apps/data_generation/tests/test_data_generator.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/test_data_generator.py`:
```python
import json

import pytest

from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.data_generator import DataGenerator
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS

pytestmark = pytest.mark.django_db


def _consume(generator) -> list[dict]:
    events = []
    for sse_line in generator:
        if sse_line.startswith("data: "):
            events.append(json.loads(sse_line[6:]))
    return events


def test_data_generator_yields_start_event(mock_gemini, dataset, sample_ddl):
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    assert events[0]["event"] == "start"
    assert events[0]["generatedId"] == str(dataset.id)


def test_data_generator_yields_row_events(mock_gemini, dataset, sample_ddl):
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    row_events = [e for e in events if e["event"] == "row"]
    assert len(row_events) == 6  # 3 authors + 3 books


def test_data_generator_yields_done_event(mock_gemini, dataset, sample_ddl):
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    assert events[-1]["event"] == "done"


def test_data_generator_creates_preview_data_rows(mock_gemini, dataset, sample_ddl):
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    list(gen)  # consume fully
    assert PreviewData.objects.filter(dataset=dataset, table_name="authors").count() == 3
    assert PreviewData.objects.filter(dataset=dataset, table_name="books").count() == 3


def test_data_generator_sets_status_done(mock_gemini, dataset, sample_ddl):
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    list(gen)
    dataset.refresh_from_db()
    assert dataset.status == GeneratedDataSet.Status.DONE


def test_data_generator_yields_error_event_on_failure(mocker, dataset, sample_ddl):
    mocker.patch(
        "apps.data_generation.services.schema_extractor.get_client",
        side_effect=RuntimeError("boom"),
    )
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    assert any(e["event"] == "error" for e in events)
    dataset.refresh_from_db()
    assert dataset.status == GeneratedDataSet.Status.FAILED
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest src/apps/data_generation/tests/test_data_generator.py -v
```

Expected: `ImportError` for `data_generator`.

- [ ] **Step 3: Create `src/apps/data_generation/services/data_generator.py`**

```python
from __future__ import annotations

import json
from collections.abc import Generator
from typing import Any

from django.conf import settings
from google.genai import types

from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import build_generation_prompt
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.schema_extractor import SchemaExtractor, Table
from core.services import BaseService

PREVIEW_ROWS_COUNT = 3


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


class DataGenerator(BaseService):
    def __init__(self, dataset: GeneratedDataSet, ddl: str) -> None:
        self.dataset = dataset
        self.ddl = ddl

    def act(self) -> Generator[str, None, None]:
        dataset = self.dataset
        dataset.status = GeneratedDataSet.Status.GENERATING
        dataset.save(update_fields=["status"])

        yield _sse({"event": "start", "generatedId": str(dataset.id)})

        try:
            schema = SchemaExtractor(self.ddl)()
            all_rows: dict[str, list[dict[str, Any]]] = {}

            for table in schema.tables:
                parent_rows = {dep: all_rows[dep] for dep in table.depends_on if dep in all_rows}
                rows = self._stream_table_rows(table, parent_rows)
                all_rows[table.name] = rows
                for row in rows:
                    yield _sse({"event": "row", "table": table.name, "row": row})

            dataset.status = GeneratedDataSet.Status.DONE
            dataset.save(update_fields=["status"])
            yield _sse({"event": "done"})

        except Exception as exc:
            dataset.status = GeneratedDataSet.Status.FAILED
            dataset.save(update_fields=["status"])
            yield _sse({"event": "error", "message": str(exc)})

    def _stream_table_rows(
        self,
        table: Table,
        parent_rows: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        lf = get_langfuse()
        prompt = build_generation_prompt(
            table_schema_json=table.model_dump_json(indent=2),
            parent_rows=parent_rows,
            count=PREVIEW_ROWS_COUNT,
            user_prompt=self.dataset.last_modify_prompt,
        )
        generation = lf.generation(
            name=f"generate-{table.name}",
            model=settings.GEMINI_MODEL,
            input=prompt,
        )
        client = get_client()
        full_text = ""
        for chunk in client.models.generate_content_stream(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=self.dataset.temperature / 100,
                max_output_tokens=self.dataset.max_tokens,
            ),
        ):
            if chunk.text:
                full_text += chunk.text

        rows: list[dict[str, Any]] = json.loads(full_text)
        generation.end(output=json.dumps({"rows_count": len(rows)}))

        PreviewData.objects.bulk_create(
            [
                PreviewData(dataset=self.dataset, table_name=table.name, row_data=row)
                for row in rows
            ]
        )
        return rows
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/test_data_generator.py -v
```

Expected: 6 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/apps/data_generation/services/data_generator.py src/apps/data_generation/tests/test_data_generator.py
git commit -m "feat: DataGenerator service with Gemini streaming and SSE"
```

---

### Task 9: Schema applier service

**Files:**
- Create: `src/apps/data_generation/services/schema_applier.py`
- Create: `src/apps/data_generation/tests/test_schema_applier.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/test_schema_applier.py`:
```python
import pytest
from django.db import connection

from apps.data_generation.exceptions import SchemaApplyException
from apps.data_generation.services.schema_applier import SchemaApplier

pytestmark = pytest.mark.django_db(transaction=True)

SIMPLE_DDL = "CREATE TABLE IF NOT EXISTS test_authors_apply (id SERIAL PRIMARY KEY, name TEXT NOT NULL);"


def test_schema_applier_creates_table():
    SchemaApplier(SIMPLE_DDL)()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'test_authors_apply')"
        )
        exists = cursor.fetchone()[0]
    assert exists is True


def test_schema_applier_raises_on_invalid_ddl():
    with pytest.raises(SchemaApplyException):
        SchemaApplier("NOT VALID SQL !!!;")()
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest src/apps/data_generation/tests/test_schema_applier.py -v
```

Expected: `ImportError` for `schema_applier`.

- [ ] **Step 3: Create `src/apps/data_generation/services/schema_applier.py`**

```python
from django.db import connection

from apps.data_generation.exceptions import SchemaApplyException
from core.services import BaseService


class SchemaApplier(BaseService):
    def __init__(self, ddl: str) -> None:
        self.ddl = ddl

    def act(self) -> None:
        try:
            with connection.cursor() as cursor:
                cursor.execute(self.ddl)
        except Exception as exc:
            raise SchemaApplyException(f"Failed to apply schema: {exc}") from exc
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/test_schema_applier.py -v
```

Expected: 2 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/apps/data_generation/services/schema_applier.py src/apps/data_generation/tests/test_schema_applier.py
git commit -m "feat: SchemaApplier service — executes DDL against PostgreSQL"
```

---

### Task 10: Data applier service (full generation)

**Files:**
- Create: `src/apps/data_generation/services/data_applier.py`
- Create: `src/apps/data_generation/tests/test_data_applier.py`

- [ ] **Step 1: Write the failing tests**

`src/apps/data_generation/tests/test_data_applier.py`:
```python
import pytest
from mixer.backend.django import mixer

from apps.data_generation.exceptions import GenerationLimitExceeded
from apps.data_generation.models import ApprovedData, GeneratedDataSet, PreviewData
from apps.data_generation.services.data_applier import MAX_ROWS_PER_TABLE, DataApplier
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS

pytestmark = pytest.mark.django_db


def test_data_applier_raises_when_rows_exceed_limit(dataset, sample_ddl):
    with pytest.raises(GenerationLimitExceeded):
        DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=MAX_ROWS_PER_TABLE + 1)()


def test_data_applier_accepts_max_rows(mock_gemini, dataset, sample_ddl):
    DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=MAX_ROWS_PER_TABLE)()
    assert ApprovedData.objects.filter(dataset=dataset).count() > 0


def test_data_applier_creates_approved_data(mock_gemini, dataset, sample_ddl):
    DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=3)()
    assert ApprovedData.objects.filter(dataset=dataset, table_name="authors").count() == 3
    assert ApprovedData.objects.filter(dataset=dataset, table_name="books").count() == 3


def test_data_applier_clears_preview_data(mock_gemini, dataset, sample_ddl):
    mixer.blend(PreviewData, dataset=dataset, table_name="authors", row_data=SAMPLE_AUTHORS[0])
    DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=3)()
    assert PreviewData.objects.filter(dataset=dataset).count() == 0
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest src/apps/data_generation/tests/test_data_applier.py -v
```

Expected: `ImportError` for `data_applier`.

- [ ] **Step 3: Create `src/apps/data_generation/services/data_applier.py`**

```python
from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.db import connection
from google.genai import types

from apps.data_generation.exceptions import GenerationLimitExceeded
from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import build_generation_prompt
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import ApprovedData, GeneratedDataSet, PreviewData
from apps.data_generation.services.schema_applier import SchemaApplier
from apps.data_generation.services.schema_extractor import SchemaExtractor, Table
from core.services import BaseService

MAX_ROWS_PER_TABLE = 1000


class DataApplier(BaseService):
    def __init__(self, dataset: GeneratedDataSet, ddl: str, rows_per_table: int) -> None:
        self.dataset = dataset
        self.ddl = ddl
        self.rows_per_table = rows_per_table

    def get_validators(self):
        return [self._validate_rows_limit]

    def _validate_rows_limit(self) -> None:
        if self.rows_per_table > MAX_ROWS_PER_TABLE:
            raise GenerationLimitExceeded(
                f"Row limit exceeded. Maximum allowed is {MAX_ROWS_PER_TABLE} rows per table."
            )

    def act(self) -> None:
        schema = SchemaExtractor(self.ddl)()
        all_rows: dict[str, list[dict[str, Any]]] = {}

        for table in schema.tables:
            parent_rows = {dep: all_rows[dep] for dep in table.depends_on if dep in all_rows}
            rows = self._generate_rows(table, parent_rows)
            all_rows[table.name] = rows

        SchemaApplier(self.ddl)()

        approved = [
            ApprovedData(dataset=self.dataset, table_name=table_name, row_data=row)
            for table_name, rows in all_rows.items()
            for row in rows
        ]
        ApprovedData.objects.bulk_create(approved)

        self._insert_rows_to_tables(all_rows)
        PreviewData.objects.filter(dataset=self.dataset).delete()

    def _generate_rows(
        self,
        table: Table,
        parent_rows: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        lf = get_langfuse()
        prompt = build_generation_prompt(
            table_schema_json=table.model_dump_json(indent=2),
            parent_rows=parent_rows,
            count=self.rows_per_table,
        )
        generation = lf.generation(
            name=f"apply-generate-{table.name}",
            model=settings.GEMINI_MODEL,
            input=prompt,
        )
        client = get_client()
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=self.dataset.temperature / 100,
                max_output_tokens=self.dataset.max_tokens,
            ),
        )
        rows: list[dict[str, Any]] = json.loads(response.text)
        generation.end(output=json.dumps({"rows_count": len(rows)}))
        return rows

    def _insert_rows_to_tables(self, all_rows: dict[str, list[dict[str, Any]]]) -> None:
        with connection.cursor() as cursor:
            for table_name, rows in all_rows.items():
                for row in rows:
                    columns = list(row.keys())
                    col_names = ", ".join(f'"{c}"' for c in columns)
                    placeholders = ", ".join(["%s"] * len(columns))
                    values = [row[c] for c in columns]
                    cursor.execute(
                        f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})',
                        values,
                    )
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/test_data_applier.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/apps/data_generation/services/data_applier.py src/apps/data_generation/tests/test_data_applier.py
git commit -m "feat: DataApplier service — full generation and DB apply"
```

---

### Task 11: Data modifier service

**Files:**
- Create: `src/apps/data_generation/services/data_modifier.py`
- Create: `src/apps/data_generation/tests/test_data_modifier.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/test_data_modifier.py`:
```python
import json

import pytest
from mixer.backend.django import mixer

from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.data_modifier import DataModifier
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS

pytestmark = pytest.mark.django_db


def _consume(generator) -> list[dict]:
    return [json.loads(line[6:]) for line in generator if line.startswith("data: ")]


def _seed_preview(dataset, authors=SAMPLE_AUTHORS, books=SAMPLE_BOOKS):
    for row in authors:
        mixer.blend(PreviewData, dataset=dataset, table_name="authors", row_data=row)
    for row in books:
        mixer.blend(PreviewData, dataset=dataset, table_name="books", row_data=row)


@pytest.fixture
def mock_gemini_modify(mocker):
    mock_client = mocker.MagicMock()
    modified = {"authors": SAMPLE_AUTHORS, "books": SAMPLE_BOOKS}
    chunk = mocker.MagicMock()
    chunk.text = json.dumps(modified)
    mock_client.models.generate_content_stream.return_value = iter([chunk])
    mocker.patch("apps.data_generation.services.data_modifier.get_client", return_value=mock_client)
    return mock_client


def test_modifier_yields_row_events(mock_gemini_modify, dataset):
    _seed_preview(dataset)
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    events = _consume(gen)
    row_events = [e for e in events if e["event"] == "row"]
    assert len(row_events) == 6  # 3 authors + 3 books


def test_modifier_yields_done_event(mock_gemini_modify, dataset):
    _seed_preview(dataset)
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    events = _consume(gen)
    assert events[-1]["event"] == "done"


def test_modifier_replaces_preview_data(mock_gemini_modify, dataset):
    _seed_preview(dataset)
    old_ids = set(PreviewData.objects.filter(dataset=dataset).values_list("id", flat=True))
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    list(gen)
    new_ids = set(PreviewData.objects.filter(dataset=dataset).values_list("id", flat=True))
    assert old_ids.isdisjoint(new_ids)


def test_modifier_saves_prompt_to_dataset(mock_gemini_modify, dataset):
    _seed_preview(dataset)
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    list(gen)
    dataset.refresh_from_db()
    assert dataset.last_modify_prompt == "Make names uppercase"
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest src/apps/data_generation/tests/test_data_modifier.py -v
```

Expected: `ImportError` for `data_modifier`.

- [ ] **Step 3: Create `src/apps/data_generation/services/data_modifier.py`**

```python
from __future__ import annotations

import json
from collections.abc import Generator
from typing import Any

from django.conf import settings
from google.genai import types

from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import MODIFY_PROMPT
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.data_generator import _sse
from core.services import BaseService


class DataModifier(BaseService):
    def __init__(self, dataset: GeneratedDataSet, prompt: str) -> None:
        self.dataset = dataset
        self.prompt = prompt

    def act(self) -> Generator[str, None, None]:
        preview_qs = PreviewData.objects.filter(dataset=self.dataset).values("table_name", "row_data")
        current_data: dict[str, list[dict[str, Any]]] = {}
        for record in preview_qs:
            current_data.setdefault(record["table_name"], []).append(record["row_data"])

        lf = get_langfuse()
        contents = MODIFY_PROMPT.format(
            current_data=json.dumps(current_data, indent=2),
            instruction=self.prompt,
        )
        generation = lf.generation(
            name="modify-data",
            model=settings.GEMINI_MODEL,
            input=contents,
        )

        client = get_client()
        full_text = ""
        for chunk in client.models.generate_content_stream(
            model=settings.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=self.dataset.temperature / 100,
            ),
        ):
            if chunk.text:
                full_text += chunk.text

        modified: dict[str, list[dict[str, Any]]] = json.loads(full_text)
        generation.end(output=json.dumps({"tables": list(modified.keys())}))

        PreviewData.objects.filter(dataset=self.dataset).delete()
        for table_name, rows in modified.items():
            for row in rows:
                PreviewData.objects.create(dataset=self.dataset, table_name=table_name, row_data=row)
                yield _sse({"event": "row", "table": table_name, "row": row})

        self.dataset.last_modify_prompt = self.prompt
        self.dataset.save(update_fields=["last_modify_prompt"])
        yield _sse({"event": "done"})
```

- [ ] **Step 4: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/test_data_modifier.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 5: Commit**

```bash
git add src/apps/data_generation/services/data_modifier.py src/apps/data_generation/tests/test_data_modifier.py
git commit -m "feat: DataModifier service — streaming modify via Gemini"
```

---

### Task 12: Upload API

**Files:**
- Create: `src/apps/data_generation/api/__init__.py`
- Create: `src/apps/data_generation/api/serializers.py`
- Create: `src/apps/data_generation/api/views.py`
- Create: `src/apps/data_generation/urls.py`
- Create: `src/apps/data_generation/tests/api/test_upload.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/api/test_upload.py`:
```python
import io

import pytest
from django.test import Client

from apps.data_generation.models import UploadedFile

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def _upload(client, filename="schema.sql", content="CREATE TABLE t (id INT);"):
    f = io.BytesIO(content.encode())
    f.name = filename
    return client.post(
        "/api/v1/generate-synthetic-data/upload",
        {"file": f},
        format="multipart",
    )


def test_upload_valid_sql_returns_201(client):
    response = _upload(client)
    assert response.status_code == 201
    assert "id" in response.json()


def test_upload_creates_uploaded_file_record(client):
    _upload(client)
    assert UploadedFile.objects.count() == 1


def test_upload_stores_file_content(client):
    _upload(client, content="CREATE TABLE authors (id INT);")
    record = UploadedFile.objects.first()
    assert "CREATE TABLE authors" in record.content


def test_upload_returns_uuid(client):
    import uuid
    response = _upload(client)
    uuid.UUID(response.json()["id"])  # raises if not valid UUID


def test_upload_rejects_invalid_extension(client):
    response = _upload(client, filename="schema.csv")
    assert response.status_code == 400


def test_upload_rejects_empty_file(client):
    response = _upload(client, content="")
    assert response.status_code == 400
```

- [ ] **Step 2: Run tests to verify they fail**

```bash
uv run pytest src/apps/data_generation/tests/api/test_upload.py -v
```

Expected: `404` or `ImportError`.

- [ ] **Step 3: Create `src/apps/data_generation/api/serializers.py`**

```python
import os

from rest_framework import serializers

ALLOWED_EXTENSIONS = {".sql", ".txt", ".ddl"}


class UploadFileSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, value):
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
            )
        content = value.read()
        value.seek(0)
        if not content.strip():
            raise serializers.ValidationError("File must not be empty.")
        return value


class ApplySerializer(serializers.Serializer):
    generatedId = serializers.UUIDField()
    fileId = serializers.UUIDField()
    rowsPerTable = serializers.IntegerField(min_value=1, max_value=1000)

    def validate_rowsPerTable(self, value: int) -> int:
        if value > 1000:
            raise serializers.ValidationError(
                "Row limit exceeded. Maximum allowed is 1000 rows per table."
            )
        return value


class ModifySerializer(serializers.Serializer):
    generatedId = serializers.UUIDField()
    prompt = serializers.CharField(min_length=1)
```

- [ ] **Step 4: Create `src/apps/data_generation/api/views.py`** (upload view only for now)

```python
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.data_generation.api.serializers import ApplySerializer, ModifySerializer, UploadFileSerializer
from apps.data_generation.models import GeneratedDataSet, UploadedFile
from apps.data_generation.services.data_applier import DataApplier
from apps.data_generation.services.data_generator import DataGenerator
from apps.data_generation.services.data_modifier import DataModifier


class UploadView(APIView):
    def post(self, request: Request) -> Response:
        serializer = UploadFileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        file = serializer.validated_data["file"]
        content = file.read().decode("utf-8")

        uploaded_file = UploadedFile.objects.create(
            file_name=file.name,
            content=content,
        )
        return Response({"id": str(uploaded_file.id)}, status=status.HTTP_201_CREATED)


class GenerateView(APIView):
    def get(self, request: Request) -> StreamingHttpResponse:
        file_id = request.query_params.get("fileId", "")
        temperature = int(request.query_params.get("temperature", 70))
        max_tokens_raw = request.query_params.get("maxTokens")
        max_tokens = int(max_tokens_raw) if max_tokens_raw else None

        uploaded_file = get_object_or_404(UploadedFile, pk=file_id)
        dataset = GeneratedDataSet.objects.create(
            file=uploaded_file,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        stream = DataGenerator(dataset=dataset, ddl=uploaded_file.content)()
        return StreamingHttpResponse(stream, content_type="text/event-stream")


class ApplyView(APIView):
    def post(self, request: Request) -> Response:
        serializer = ApplySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dataset = get_object_or_404(GeneratedDataSet, pk=serializer.validated_data["generatedId"])
        uploaded_file = get_object_or_404(UploadedFile, pk=serializer.validated_data["fileId"])

        DataApplier(
            dataset=dataset,
            ddl=uploaded_file.content,
            rows_per_table=serializer.validated_data["rowsPerTable"],
        )()
        return Response({"status": "applied"})


class ModifyView(APIView):
    def post(self, request: Request) -> StreamingHttpResponse:
        serializer = ModifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        dataset = get_object_or_404(GeneratedDataSet, pk=serializer.validated_data["generatedId"])

        stream = DataModifier(
            dataset=dataset,
            prompt=serializer.validated_data["prompt"],
        )()
        return StreamingHttpResponse(stream, content_type="text/event-stream")
```

- [ ] **Step 5: Create `src/apps/data_generation/urls.py`**

```python
from django.urls import path

from apps.data_generation.api.views import ApplyView, GenerateView, ModifyView, UploadView

urlpatterns = [
    path("upload", UploadView.as_view(), name="upload"),
    path("generate", GenerateView.as_view(), name="generate"),
    path("apply", ApplyView.as_view(), name="apply"),
    path("modify", ModifyView.as_view(), name="modify"),
]
```

- [ ] **Step 6: Create empty `__init__.py`**

```bash
touch src/apps/data_generation/api/__init__.py
```

- [ ] **Step 7: Run upload tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/api/test_upload.py -v
```

Expected: 6 tests PASS.

- [ ] **Step 8: Commit**

```bash
git add src/apps/data_generation/api/ src/apps/data_generation/urls.py src/apps/data_generation/tests/api/test_upload.py
git commit -m "feat: Upload API — POST /upload with file validation"
```

---

### Task 13: Generate API

**Files:**
- Create: `src/apps/data_generation/tests/api/test_generate.py`

(Views and URLs already created in Task 12.)

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/api/test_generate.py`:
```python
import json

import pytest
from django.test import Client

from apps.data_generation.models import GeneratedDataSet, PreviewData

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def _consume_sse(response) -> list[dict]:
    events = []
    for line in response.streaming_content:
        line = line.decode() if isinstance(line, bytes) else line
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_generate_returns_event_stream(client, mock_gemini, uploaded_file):
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    assert response.status_code == 200
    assert "text/event-stream" in response["Content-Type"]


def test_generate_yields_start_event(client, mock_gemini, uploaded_file):
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    events = _consume_sse(response)
    assert events[0]["event"] == "start"
    assert "generatedId" in events[0]


def test_generate_yields_row_events(client, mock_gemini, uploaded_file):
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    events = _consume_sse(response)
    row_events = [e for e in events if e["event"] == "row"]
    assert len(row_events) == 6  # 3 authors + 3 books


def test_generate_yields_done_event(client, mock_gemini, uploaded_file):
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    events = _consume_sse(response)
    assert events[-1]["event"] == "done"


def test_generate_creates_dataset_record(client, mock_gemini, uploaded_file):
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    _consume_sse(response)
    assert GeneratedDataSet.objects.filter(file=uploaded_file).count() == 1


def test_generate_stores_preview_rows(client, mock_gemini, uploaded_file):
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    _consume_sse(response)
    assert PreviewData.objects.count() == 6


def test_generate_uses_temperature_param(client, mock_gemini, uploaded_file):
    client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}&temperature=80")
    dataset = GeneratedDataSet.objects.first()
    assert dataset.temperature == 80


def test_generate_returns_404_for_unknown_file(client, mock_gemini):
    import uuid
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uuid.uuid4()}")
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/api/test_generate.py -v
```

Expected: 8 tests PASS.

- [ ] **Step 3: Commit**

```bash
git add src/apps/data_generation/tests/api/test_generate.py
git commit -m "test: Generate API SSE endpoint tests"
```

---

### Task 14: Apply API

**Files:**
- Create: `src/apps/data_generation/tests/api/test_apply.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/api/test_apply.py`:
```python
import json

import pytest
from django.test import Client
from mixer.backend.django import mixer

from apps.data_generation.models import ApprovedData, GeneratedDataSet, PreviewData
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def done_dataset(uploaded_file):
    return mixer.blend(GeneratedDataSet, file=uploaded_file, status=GeneratedDataSet.Status.DONE)


def _apply(client, dataset, uploaded_file, rows=3):
    return client.post(
        "/api/v1/generate-synthetic-data/apply",
        data=json.dumps({
            "generatedId": str(dataset.id),
            "fileId": str(uploaded_file.id),
            "rowsPerTable": rows,
        }),
        content_type="application/json",
    )


def test_apply_returns_200(client, mock_gemini, done_dataset, uploaded_file):
    response = _apply(client, done_dataset, uploaded_file)
    assert response.status_code == 200
    assert response.json() == {"status": "applied"}


def test_apply_creates_approved_data(client, mock_gemini, done_dataset, uploaded_file):
    _apply(client, done_dataset, uploaded_file)
    assert ApprovedData.objects.filter(dataset=done_dataset).count() > 0


def test_apply_clears_preview_data(client, mock_gemini, done_dataset, uploaded_file):
    mixer.blend(PreviewData, dataset=done_dataset, table_name="authors", row_data=SAMPLE_AUTHORS[0])
    _apply(client, done_dataset, uploaded_file)
    assert PreviewData.objects.filter(dataset=done_dataset).count() == 0


def test_apply_rejects_rows_over_1000(client, done_dataset, uploaded_file):
    response = _apply(client, done_dataset, uploaded_file, rows=1001)
    assert response.status_code == 400
    assert "1000" in response.json().get("rowsPerTable", [""])[0]


def test_apply_returns_400_for_rows_below_1(client, done_dataset, uploaded_file):
    response = _apply(client, done_dataset, uploaded_file, rows=0)
    assert response.status_code == 400


def test_apply_returns_404_for_unknown_dataset(client, uploaded_file):
    import uuid
    response = client.post(
        "/api/v1/generate-synthetic-data/apply",
        data=json.dumps({
            "generatedId": str(uuid.uuid4()),
            "fileId": str(uploaded_file.id),
            "rowsPerTable": 3,
        }),
        content_type="application/json",
    )
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/api/test_apply.py -v
```

Expected: 6 tests PASS.

- [ ] **Step 3: Commit**

```bash
git add src/apps/data_generation/tests/api/test_apply.py
git commit -m "test: Apply API tests including 1000-row limit validation"
```

---

### Task 15: Modify API

**Files:**
- Create: `src/apps/data_generation/tests/api/test_modify.py`

- [ ] **Step 1: Write the failing test**

`src/apps/data_generation/tests/api/test_modify.py`:
```python
import json

import pytest
from django.test import Client
from mixer.backend.django import mixer

from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def done_dataset(uploaded_file):
    ds = mixer.blend(GeneratedDataSet, file=uploaded_file, status=GeneratedDataSet.Status.DONE)
    for row in SAMPLE_AUTHORS:
        mixer.blend(PreviewData, dataset=ds, table_name="authors", row_data=row)
    for row in SAMPLE_BOOKS:
        mixer.blend(PreviewData, dataset=ds, table_name="books", row_data=row)
    return ds


@pytest.fixture
def mock_gemini_modify(mocker):
    mock_client = mocker.MagicMock()
    modified = {"authors": SAMPLE_AUTHORS, "books": SAMPLE_BOOKS}
    chunk = mocker.MagicMock()
    chunk.text = json.dumps(modified)
    mock_client.models.generate_content_stream.return_value = iter([chunk])
    mocker.patch("apps.data_generation.services.data_modifier.get_client", return_value=mock_client)
    return mock_client


def _consume_sse(response) -> list[dict]:
    events = []
    for line in response.streaming_content:
        line = line.decode() if isinstance(line, bytes) else line
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_modify_returns_event_stream(client, mock_gemini_modify, done_dataset):
    response = client.post(
        "/api/v1/generate-synthetic-data/modify",
        data=json.dumps({"generatedId": str(done_dataset.id), "prompt": "Capitalize all names"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert "text/event-stream" in response["Content-Type"]


def test_modify_yields_row_and_done_events(client, mock_gemini_modify, done_dataset):
    response = client.post(
        "/api/v1/generate-synthetic-data/modify",
        data=json.dumps({"generatedId": str(done_dataset.id), "prompt": "Capitalize all names"}),
        content_type="application/json",
    )
    events = _consume_sse(response)
    assert any(e["event"] == "row" for e in events)
    assert events[-1]["event"] == "done"


def test_modify_requires_prompt(client, done_dataset):
    response = client.post(
        "/api/v1/generate-synthetic-data/modify",
        data=json.dumps({"generatedId": str(done_dataset.id), "prompt": ""}),
        content_type="application/json",
    )
    assert response.status_code == 400


def test_modify_returns_404_for_unknown_dataset(client, mock_gemini_modify):
    import uuid
    response = client.post(
        "/api/v1/generate-synthetic-data/modify",
        data=json.dumps({"generatedId": str(uuid.uuid4()), "prompt": "Change something"}),
        content_type="application/json",
    )
    assert response.status_code == 404
```

- [ ] **Step 2: Run tests to verify they pass**

```bash
uv run pytest src/apps/data_generation/tests/api/test_modify.py -v
```

Expected: 4 tests PASS.

- [ ] **Step 3: Commit**

```bash
git add src/apps/data_generation/tests/api/test_modify.py
git commit -m "test: Modify API SSE endpoint tests"
```

---

### Task 16: Full test suite and smoke test

- [ ] **Step 1: Run the complete test suite**

```bash
uv run pytest src/ -v --tb=short
```

Expected: All tests PASS. Note total count (should be 35+).

- [ ] **Step 2: Run with coverage**

```bash
uv run pytest src/ --cov=apps --cov-report=term-missing
```

Expected: Coverage report shows `apps/data_generation/` with meaningful coverage.

- [ ] **Step 3: Run ruff**

```bash
uv run ruff check src/
```

Fix any errors. Expected: No errors.

- [ ] **Step 4: Run mypy**

```bash
uv run mypy src/
```

Expected: No type errors (or only known third-party stubs issues).

- [ ] **Step 5: Smoke test with Docker Compose**

```bash
docker compose up -d
docker compose exec app python manage.py migrate
docker compose exec app python manage.py check
```

Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 6: Test upload endpoint manually**

Save a file `test.sql`:
```sql
CREATE TABLE customers (id SERIAL PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE);
```

Then:
```bash
curl -X POST http://localhost:8000/api/v1/generate-synthetic-data/upload \
  -F "file=@test.sql"
```

Expected: `{"id": "<some-uuid>"}` with HTTP 201.

- [ ] **Step 7: Final commit**

```bash
git add .
git commit -m "chore: full test suite passes, smoke test verified"
```

---

## Self-Review Checklist

Verified against `docs/specs/phase1-data-generation-design.md`:

| Spec requirement | Task |
|---|---|
| POST /upload — file upload, UUID response, 201 | Task 12 |
| Accepted extensions .sql .txt .ddl | Task 12 |
| GET /generate — SSE streaming, 3 rows/table | Tasks 8, 13 |
| temperature 0–100, default 70 | Tasks 8, 13 |
| maxTokens optional, default null | Tasks 8, 13 |
| generatedId in SSE start event | Task 8 |
| POST /apply — rows 1–1000, 400 if >1000 | Tasks 10, 14 |
| POST /apply — executes DDL, inserts to DB, clears preview | Task 10 |
| POST /modify — streaming, replaces preview data | Tasks 11, 15 |
| UploadedFile, GeneratedDataSet, PreviewData, ApprovedData models | Task 4 |
| GeneratedDataSet.status transitions | Task 8 |
| Gemini structured output for schema extraction | Task 7 |
| Gemini streaming for generate and modify | Tasks 8, 11 |
| Langfuse tracing on all Gemini calls | Tasks 7, 8, 10, 11 |
| Docker Compose: app, postgres, langfuse, langfuse-db | Task 3 |
| Multi-stage Dockerfile | Task 3 |
| Vertex AI auth via ADC locally | Task 3, 6 |
| BaseService pattern | Task 2 |
| ruff + mypy + pytest-django | Tasks 1, 16 |
| uv for deps | Task 1 |
| split-settings | Task 2 |
