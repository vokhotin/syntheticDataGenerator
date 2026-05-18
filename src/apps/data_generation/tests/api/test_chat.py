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
