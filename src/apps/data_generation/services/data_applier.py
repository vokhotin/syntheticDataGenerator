from __future__ import annotations

import json
from typing import Any

from django.conf import settings
from django.db import connection, transaction
from google.genai import types

from apps.data_generation.exceptions import GenerationLimitError
from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import build_generation_prompt
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import ApprovedData, GeneratedDataSet, PreviewData
from apps.data_generation.services.schema_applier import SchemaApplier
from apps.data_generation.services.schema_extractor import SchemaExtractor, Table
from core.services import BaseService

MAX_ROWS_PER_TABLE = 1000


class DataApplier(BaseService):
    def __init__(self, dataset: GeneratedDataSet, ddl: str, rows_per_table: int) -> None:
        self.dataset = dataset
        self.ddl = ddl
        self.rows_per_table = rows_per_table

    def get_validators(self):
        return [self._validate_rows_limit]

    def _validate_rows_limit(self) -> None:
        if self.rows_per_table > MAX_ROWS_PER_TABLE:
            raise GenerationLimitError(
                f"Row limit exceeded. Maximum allowed is {MAX_ROWS_PER_TABLE} rows per table."
            )

    def act(self) -> None:
        schema = SchemaExtractor(self.ddl)()
        all_rows: dict[str, list[dict[str, Any]]] = {}

        for table in schema.tables:
            parent_rows = {dep: all_rows[dep] for dep in table.depends_on if dep in all_rows}
            rows = self._generate_rows(table, parent_rows)
            all_rows[table.name] = rows

        SchemaApplier(self.ddl)()

        approved = [
            ApprovedData(dataset=self.dataset, table_name=table_name, row_data=row)
            for table_name, rows in all_rows.items()
            for row in rows
        ]
        ApprovedData.objects.bulk_create(approved)

        self._insert_rows_to_tables(all_rows)
        PreviewData.objects.filter(dataset=self.dataset).delete()

    def _generate_rows(
        self,
        table: Table,
        parent_rows: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        lf = get_langfuse()
        prompt = build_generation_prompt(
            table_schema_json=table.model_dump_json(indent=2),
            parent_rows=parent_rows,
            count=self.rows_per_table,
        )
        generation = lf.start_observation(
            name=f"apply-generate-{table.name}",
            as_type="generation",
            model=settings.GEMINI_MODEL,
            input=prompt,
        )
        client = get_client()
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=self.dataset.temperature / 100,
                max_output_tokens=self.dataset.max_tokens,
            ),
        )
        rows: list[dict[str, Any]] = json.loads(response.text)
        generation.update(output=json.dumps({"rows_count": len(rows)})).end()
        return rows

    def _insert_rows_to_tables(self, all_rows: dict[str, list[dict[str, Any]]]) -> None:
        with transaction.atomic(), connection.cursor() as cursor:
            for table_name, rows in all_rows.items():
                for row in rows:
                    columns = list(row.keys())
                    col_names = ", ".join(f'"{c}"' for c in columns)
                    placeholders = ", ".join(["%s"] * len(columns))
                    values = [row[c] for c in columns]
                    cursor.execute(
                        f"INSERT INTO {table_name.lower()} ({col_names}) VALUES ({placeholders})",  # noqa: S608
                        values,
                    )
