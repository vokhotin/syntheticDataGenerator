import io
import uuid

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
    response = _upload(client)
    uuid.UUID(response.json()["id"])  # raises if not valid UUID


def test_upload_rejects_invalid_extension(client):
    response = _upload(client, filename="schema.csv")
    assert response.status_code == 400


def test_upload_rejects_empty_file(client):
    response = _upload(client, content="")
    assert response.status_code == 400
