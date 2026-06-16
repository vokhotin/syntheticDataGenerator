from __future__ import annotations

import json
from collections.abc import Generator

from django.conf import settings
from google.genai import types

from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import CHAT_SYSTEM_PROMPT
from apps.data_generation.llm.tracer import get_langfuse
from apps.data_generation.models import ApprovedData, GeneratedDataSet, PreviewData
from apps.data_generation.services.data_generator import _sse
from core.services import BaseService


class DataChat(BaseService):
    def __init__(self, dataset: GeneratedDataSet, message: str, history: list[dict]) -> None:
        self.dataset = dataset
        self.message = message
        self.history = history

    def act(self) -> Generator[str]:
        uploaded_file = self.dataset.file
        preview_qs = PreviewData.objects.filter(dataset=self.dataset).values("table_name", "row_data")
        preview_by_table: dict[str, list] = {}
        for record in preview_qs:
            preview_by_table.setdefault(record["table_name"], []).append(record["row_data"])

        if not preview_by_table:
            # After Apply, PreviewData is deleted — sample up to 5 rows per table from ApprovedData
            for record in ApprovedData.objects.filter(dataset=self.dataset).values("table_name", "row_data"):
                rows = preview_by_table.setdefault(record["table_name"], [])
                if len(rows) < 5:
                    rows.append(record["row_data"])

        system_prompt = CHAT_SYSTEM_PROMPT.format(
            ddl=uploaded_file.content,
            preview_data=json.dumps(preview_by_table, indent=2),
        )

        # Gemini uses "model" for the AI role; history uses "assistant"
        contents = []
        for msg in self.history:
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
        contents.append({"role": "user", "parts": [{"text": self.message}]})

        lf = get_langfuse()
        generation = lf.start_observation(
            name="chat",
            as_type="generation",
            model=settings.GEMINI_MODEL,
            input=self.message,
        )
        client = get_client()
        full_text = ""
        try:
            for chunk in client.models.generate_content_stream(
                model=settings.GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=self.dataset.temperature / 100,
                    max_output_tokens=self.dataset.max_tokens,
                ),
            ):
                if chunk.text:
                    full_text += chunk.text
                    yield _sse({"event": "chunk", "text": chunk.text})

            generation.update(output=full_text).end()
            yield _sse({"event": "done"})
        except Exception as exc:  # noqa: BLE001
            generation.end()
            yield _sse({"event": "error", "message": str(exc)})
