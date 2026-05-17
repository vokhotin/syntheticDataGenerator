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
    """Patch get_client in every service module.

    - generate_content returns ParsedSchema for schema extraction calls.
    - generate_content_stream returns JSON rows for generation calls.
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
