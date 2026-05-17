import json

import pytest
from mixer.backend.django import mixer

from apps.data_generation.exceptions import GenerationLimitError
from apps.data_generation.models import ApprovedData, PreviewData
from apps.data_generation.services.data_applier import MAX_ROWS_PER_TABLE, DataApplier
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS, SAMPLE_SCHEMA

pytestmark = pytest.mark.django_db


@pytest.fixture
def mock_gemini_apply(mocker):
    """Mock for DataApplier: first generate_content call returns schema, subsequent return row data."""
    mock_client = mocker.MagicMock()

    schema_response = mocker.MagicMock()
    schema_response.parsed = SAMPLE_SCHEMA

    authors_response = mocker.MagicMock()
    authors_response.text = json.dumps(SAMPLE_AUTHORS)

    books_response = mocker.MagicMock()
    books_response.text = json.dumps(SAMPLE_BOOKS)

    mock_client.models.generate_content.side_effect = [
        schema_response,   # SchemaExtractor call
        authors_response,  # _generate_rows for authors
        books_response,    # _generate_rows for books
    ]

    mocker.patch("apps.data_generation.services.schema_extractor.get_client", return_value=mock_client)
    mocker.patch("apps.data_generation.services.data_applier.get_client", return_value=mock_client)
    return mock_client


def test_data_applier_raises_when_rows_exceed_limit(dataset, sample_ddl):
    with pytest.raises(GenerationLimitError):
        DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=MAX_ROWS_PER_TABLE + 1)()


def test_data_applier_accepts_max_rows(mock_gemini_apply, dataset, sample_ddl):  # noqa: ARG001
    DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=MAX_ROWS_PER_TABLE)()
    assert ApprovedData.objects.filter(dataset=dataset).count() > 0


def test_data_applier_creates_approved_data(mock_gemini_apply, dataset, sample_ddl):  # noqa: ARG001
    DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=3)()
    assert ApprovedData.objects.filter(dataset=dataset, table_name="authors").count() == 3
    assert ApprovedData.objects.filter(dataset=dataset, table_name="books").count() == 3


def test_data_applier_clears_preview_data(mock_gemini_apply, dataset, sample_ddl):  # noqa: ARG001
    mixer.blend(PreviewData, dataset=dataset, table_name="authors", row_data=SAMPLE_AUTHORS[0])
    DataApplier(dataset=dataset, ddl=sample_ddl, rows_per_table=3)()
    assert PreviewData.objects.filter(dataset=dataset).count() == 0
