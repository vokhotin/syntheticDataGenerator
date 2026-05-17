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
    for raw in response.streaming_content:
        line = raw.decode() if isinstance(raw, bytes) else raw
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_modify_returns_event_stream(client, mock_gemini_modify, done_dataset):  # noqa: ARG001
    response = client.post(
        "/api/v1/generate-synthetic-data/modify",
        data=json.dumps({"generatedId": str(done_dataset.id), "prompt": "Capitalize all names"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert "text/event-stream" in response["Content-Type"]


def test_modify_yields_row_and_done_events(client, mock_gemini_modify, done_dataset):  # noqa: ARG001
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


def test_modify_returns_404_for_unknown_dataset(client, mock_gemini_modify):  # noqa: ARG001
    response = client.post(
        "/api/v1/generate-synthetic-data/modify",
        data=json.dumps({"generatedId": str(uuid.uuid4()), "prompt": "Change something"}),
        content_type="application/json",
    )
    assert response.status_code == 404
