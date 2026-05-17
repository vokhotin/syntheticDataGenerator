from __future__ import annotations

import json
from collections.abc import Generator
from typing import Any

from django.conf import settings
from google.genai import types

from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import MODIFY_PROMPT
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.data_generator import _sse
from core.services import BaseService


class DataModifier(BaseService):
    def __init__(self, dataset: GeneratedDataSet, prompt: str) -> None:
        self.dataset = dataset
        self.prompt = prompt

    def act(self) -> Generator[str]:
        preview_qs = PreviewData.objects.filter(dataset=self.dataset).values("table_name", "row_data")
        current_data: dict[str, list[dict[str, Any]]] = {}
        for record in preview_qs:
            current_data.setdefault(record["table_name"], []).append(record["row_data"])

        lf = get_langfuse()
        contents = MODIFY_PROMPT.format(
            current_data=json.dumps(current_data, indent=2),
            instruction=self.prompt,
        )
        generation = lf.start_observation(
            name="modify-data",
            as_type="generation",
            model=settings.GEMINI_MODEL,
            input=contents,
        )

        client = get_client()
        full_text = ""
        for chunk in client.models.generate_content_stream(
            model=settings.GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=self.dataset.temperature / 100,
            ),
        ):
            if chunk.text:
                full_text += chunk.text

        modified: dict[str, list[dict[str, Any]]] = json.loads(full_text)
        generation.update(output=json.dumps({"tables": list(modified.keys())})).end()

        PreviewData.objects.filter(dataset=self.dataset).delete()
        for table_name, rows in modified.items():
            for row in rows:
                PreviewData.objects.create(dataset=self.dataset, table_name=table_name, row_data=row)
                yield _sse({"event": "row", "table": table_name, "row": row})

        self.dataset.last_modify_prompt = self.prompt
        self.dataset.save(update_fields=["last_modify_prompt"])
        yield _sse({"event": "done"})
