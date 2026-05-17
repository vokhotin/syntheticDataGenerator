import json
import uuid

import pytest
from django.test import Client
from mixer.backend.django import mixer

from apps.data_generation.models import ApprovedData, GeneratedDataSet, PreviewData
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS, SAMPLE_SCHEMA

pytestmark = pytest.mark.django_db


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def done_dataset(uploaded_file):
    return mixer.blend(GeneratedDataSet, file=uploaded_file, status=GeneratedDataSet.Status.DONE)


@pytest.fixture
def mock_gemini_apply(mocker):
    mock_client = mocker.MagicMock()
    schema_response = mocker.MagicMock()
    schema_response.parsed = SAMPLE_SCHEMA
    authors_response = mocker.MagicMock()
    authors_response.text = json.dumps(SAMPLE_AUTHORS)
    books_response = mocker.MagicMock()
    books_response.text = json.dumps(SAMPLE_BOOKS)
    mock_client.models.generate_content.side_effect = [
        schema_response,
        authors_response,
        books_response,
    ]
    mocker.patch("apps.data_generation.services.schema_extractor.get_client", return_value=mock_client)
    mocker.patch("apps.data_generation.services.data_applier.get_client", return_value=mock_client)
    return mock_client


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


def test_apply_returns_200(client, mock_gemini_apply, done_dataset, uploaded_file):  # noqa: ARG001
    response = _apply(client, done_dataset, uploaded_file)
    assert response.status_code == 200
    assert response.json() == {"status": "applied"}


def test_apply_creates_approved_data(client, mock_gemini_apply, done_dataset, uploaded_file):  # noqa: ARG001
    _apply(client, done_dataset, uploaded_file)
    assert ApprovedData.objects.filter(dataset=done_dataset).count() > 0


def test_apply_clears_preview_data(client, mock_gemini_apply, done_dataset, uploaded_file):  # noqa: ARG001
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
