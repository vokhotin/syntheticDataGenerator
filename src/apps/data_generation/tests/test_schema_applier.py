import pytest
from django.db import connection

from apps.data_generation.exceptions import SchemaApplyError
from apps.data_generation.services.schema_applier import SchemaApplier

pytestmark = pytest.mark.django_db(transaction=True)

SIMPLE_DDL = "CREATE TABLE IF NOT EXISTS test_schema_apply (id INTEGER PRIMARY KEY, name TEXT NOT NULL);"


def test_schema_applier_creates_table():
    SchemaApplier(SIMPLE_DDL)()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='test_schema_apply'"
        )
        result = cursor.fetchone()
    assert result is not None


def test_schema_applier_raises_on_invalid_ddl():
    with pytest.raises(SchemaApplyError):
        SchemaApplier("NOT VALID SQL !!!;")()
