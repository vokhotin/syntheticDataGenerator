from __future__ import annotations

from django.conf import settings
from google.genai import types
from pydantic import BaseModel

from apps.data_generation.exceptions import DDLParseError
from apps.data_generation.llm.client import get_client
from apps.data_generation.llm.prompts import SCHEMA_EXTRACTION_PROMPT
from apps.data_generation.llm.tracer import get_langfuse
from core.services import BaseService


class Column(BaseModel):
    name: str
    type: str
    nullable: bool
    unique: bool
    foreign_key: str | None = None


class Table(BaseModel):
    name: str
    columns: list[Column]
    depends_on: list[str] = []


class ParsedSchema(BaseModel):
    tables: list[Table]


class SchemaExtractor(BaseService):
    def __init__(self, ddl: str) -> None:
        self.ddl = ddl

    def act(self) -> ParsedSchema:
        lf = get_langfuse()
        generation = lf.start_observation(
            name="extract-schema",
            as_type="generation",
            model=settings.GEMINI_MODEL,
            input=self.ddl,
        )
        client = get_client()
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=SCHEMA_EXTRACTION_PROMPT.format(ddl=self.ddl),
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=ParsedSchema,
                ),
            )
            result: ParsedSchema = response.parsed
            generation.update(output=result.model_dump_json()).end()
        except DDLParseError:
            raise
        except Exception as exc:
            generation.update(level="ERROR", status_message=str(exc)).end()
            raise DDLParseError(f"Failed to parse DDL schema: {exc}") from exc
        else:
            return result
