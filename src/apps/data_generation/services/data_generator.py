from __future__ import annotations

import json
from collections.abc import Generator
from typing import Any

from django.conf import settings
from google.genai import types

from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import build_generation_prompt
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.schema_extractor import SchemaExtractor, Table
from core.services import BaseService

PREVIEW_ROWS_COUNT = 3


def _sse(data: dict) -> str:
    return f"data: {json.dumps(data)}\n\n"


class DataGenerator(BaseService):
    def __init__(self, dataset: GeneratedDataSet, ddl: str) -> None:
        self.dataset = dataset
        self.ddl = ddl

    def act(self) -> Generator[str]:
        dataset = self.dataset
        dataset.status = GeneratedDataSet.Status.GENERATING
        dataset.save(update_fields=["status"])

        yield _sse({"event": "start", "generatedId": str(dataset.id)})

        try:
            schema = SchemaExtractor(self.ddl)()
            all_rows: dict[str, list[dict[str, Any]]] = {}

            for table in schema.tables:
                parent_rows = {dep: all_rows[dep] for dep in table.depends_on if dep in all_rows}
                rows = self._stream_table_rows(table, parent_rows)
                all_rows[table.name] = rows
                for row in rows:
                    yield _sse({"event": "row", "table": table.name, "row": row})

            dataset.status = GeneratedDataSet.Status.DONE
            dataset.save(update_fields=["status"])
            yield _sse({"event": "done"})

        except Exception as exc:  # noqa: BLE001
            dataset.status = GeneratedDataSet.Status.FAILED
            dataset.save(update_fields=["status"])
            yield _sse({"event": "error", "message": str(exc)})

    def _stream_table_rows(
        self,
        table: Table,
        parent_rows: dict[str, list[dict[str, Any]]],
    ) -> list[dict[str, Any]]:
        lf = get_langfuse()
        prompt = build_generation_prompt(
            table_schema_json=table.model_dump_json(indent=2),
            parent_rows=parent_rows,
            count=PREVIEW_ROWS_COUNT,
            user_prompt=self.dataset.last_modify_prompt,
        )
        generation = lf.start_observation(
            name=f"generate-{table.name}",
            as_type="generation",
            model=settings.GEMINI_MODEL,
            input=prompt,
        )
        client = get_client()
        full_text = ""
        for chunk in client.models.generate_content_stream(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=self.dataset.temperature / 100,
                max_output_tokens=self.dataset.max_tokens,
            ),
        ):
            if chunk.text:
                full_text += chunk.text

        rows: list[dict[str, Any]] = json.loads(full_text)
        generation.update(output=json.dumps({"rows_count": len(rows)})).end()

        PreviewData.objects.bulk_create(
            [
                PreviewData(dataset=self.dataset, table_name=table.name, row_data=row)
                for row in rows
            ]
        )
        return rows
