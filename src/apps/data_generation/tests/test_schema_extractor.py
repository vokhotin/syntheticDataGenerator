import pytest

from apps.data_generation.exceptions import DDLParseError
from apps.data_generation.services.schema_extractor import SchemaExtractor
from apps.data_generation.tests.conftest import SAMPLE_SCHEMA

pytestmark = pytest.mark.django_db


def test_schema_extractor_returns_parsed_schema(mock_gemini, sample_ddl):  # noqa: ARG001
    result = SchemaExtractor(sample_ddl)()
    assert result == SAMPLE_SCHEMA


def test_schema_extractor_orders_tables_by_dependency(mock_gemini, sample_ddl):  # noqa: ARG001
    result = SchemaExtractor(sample_ddl)()
    table_names = [t.name for t in result.tables]
    assert table_names.index("authors") < table_names.index("books")


def test_schema_extractor_raises_on_gemini_error(mocker, sample_ddl):
    mock_client = mocker.patch(
        "apps.data_generation.services.schema_extractor.get_client"
    )
    mock_client.return_value.models.generate_content.side_effect = RuntimeError("API error")

    with pytest.raises(DDLParseError, match="Failed to parse DDL schema"):
        SchemaExtractor(sample_ddl)()
