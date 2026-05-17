import json
import uuid

import pytest
from django.test import Client

from apps.data_generation.models import GeneratedDataSet, PreviewData

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


def _consume_sse(response) -> list[dict]:
    events = []
    for raw in response.streaming_content:
        line = raw.decode() if isinstance(raw, bytes) else raw
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_generate_returns_event_stream(client, mock_gemini, uploaded_file):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    assert response.status_code == 200
    assert "text/event-stream" in response["Content-Type"]


def test_generate_yields_start_event(client, mock_gemini, uploaded_file):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    events = _consume_sse(response)
    assert events[0]["event"] == "start"
    assert "generatedId" in events[0]


def test_generate_yields_row_events(client, mock_gemini, uploaded_file):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    events = _consume_sse(response)
    row_events = [e for e in events if e["event"] == "row"]
    assert len(row_events) == 6  # 3 authors + 3 books


def test_generate_yields_done_event(client, mock_gemini, uploaded_file):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    events = _consume_sse(response)
    assert events[-1]["event"] == "done"


def test_generate_creates_dataset_record(client, mock_gemini, uploaded_file):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    _consume_sse(response)
    assert GeneratedDataSet.objects.filter(file=uploaded_file).count() == 1


def test_generate_stores_preview_rows(client, mock_gemini, uploaded_file):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}")
    _consume_sse(response)
    assert PreviewData.objects.count() == 6


def test_generate_uses_temperature_param(client, mock_gemini, uploaded_file):  # noqa: ARG001
    client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uploaded_file.id}&temperature=80")
    dataset = GeneratedDataSet.objects.first()
    assert dataset.temperature == 80


def test_generate_returns_404_for_unknown_file(client, mock_gemini):  # noqa: ARG001
    response = client.get(f"/api/v1/generate-synthetic-data/generate?fileId={uuid.uuid4()}")
    assert response.status_code == 404
