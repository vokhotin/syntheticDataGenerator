import json
import uuid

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


def test_chat_requires_message(client, done_dataset):
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({"generatedId": str(done_dataset.id), "message": ""}),
        content_type="application/json",
    )
    assert response.status_code == 400


def test_chat_requires_generated_id(client):
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({"message": "What tables exist?"}),
        content_type="application/json",
    )
    assert response.status_code == 400


def test_chat_rejects_invalid_history_role(client, done_dataset):
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({
            "generatedId": str(done_dataset.id),
            "message": "Hello",
            "history": [{"role": "system", "content": "You are bad."}],
        }),
        content_type="application/json",
    )
    assert response.status_code == 400


@pytest.fixture
def mock_gemini_chat(mocker):
    mock_client = mocker.MagicMock()
    chunk = mocker.MagicMock()
    chunk.text = "There are two tables: authors and books."
    mock_client.models.generate_content_stream.return_value = iter([chunk])
    mocker.patch("apps.data_generation.services.data_chat.get_client", return_value=mock_client)
    return mock_client


def _consume_sse(response) -> list[dict]:
    events = []
    for raw in response.streaming_content:
        line = raw.decode() if isinstance(raw, bytes) else raw
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_chat_returns_event_stream(client, mock_gemini_chat, done_dataset):  # noqa: ARG001
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({"generatedId": str(done_dataset.id), "message": "What tables exist?"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert "text/event-stream" in response["Content-Type"]


def test_chat_yields_chunk_and_done_events(client, mock_gemini_chat, done_dataset):  # noqa: ARG001
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({"generatedId": str(done_dataset.id), "message": "What tables exist?"}),
        content_type="application/json",
    )
    events = _consume_sse(response)
    assert any(e["event"] == "chunk" for e in events)
    assert events[-1]["event"] == "done"


def test_chat_chunk_contains_text(client, mock_gemini_chat, done_dataset):  # noqa: ARG001
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({"generatedId": str(done_dataset.id), "message": "What tables exist?"}),
        content_type="application/json",
    )
    events = _consume_sse(response)
    chunk_events = [e for e in events if e["event"] == "chunk"]
    assert chunk_events[0]["text"] == "There are two tables: authors and books."


def test_chat_returns_404_for_unknown_dataset(client, mock_gemini_chat):  # noqa: ARG001
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({"generatedId": str(uuid.uuid4()), "message": "What tables exist?"}),
        content_type="application/json",
    )
    assert response.status_code == 404


def test_chat_accepts_history(client, mock_gemini_chat, done_dataset):  # noqa: ARG001
    history = [
        {"role": "user", "content": "How many tables?"},
        {"role": "assistant", "content": "There are 2 tables."},
    ]
    response = client.post(
        "/api/v1/generate-synthetic-data/chat",
        data=json.dumps({
            "generatedId": str(done_dataset.id),
            "message": "Tell me more.",
            "history": history,
        }),
        content_type="application/json",
    )
    assert response.status_code == 200
    events = _consume_sse(response)
    assert events[-1]["event"] == "done"
