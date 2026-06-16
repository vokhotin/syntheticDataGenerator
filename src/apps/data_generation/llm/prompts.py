from __future__ import annotations

import json

SCHEMA_EXTRACTION_PROMPT = """\
You are a SQL schema analyst. Given the DDL statements below, extract the complete schema structure.

DDL:
{ddl}

Return a JSON object matching the required schema. The tables list MUST be ordered so that tables
with no foreign key dependencies appear first, followed by tables that reference them.

For each column, set foreign_key to "referenced_table.referenced_column" if it is a FK, else null.
For each table, depends_on lists every table name that this table has a FK pointing to.
"""

DATA_GENERATION_PROMPT = """\
You are a synthetic data generator. Generate exactly {count} realistic rows for this table.

Table schema (JSON):
{table_schema}

{parent_context}
Requirements:
- Generate exactly {count} rows as a JSON array of objects
- Data must be realistic and internally consistent
- For FK columns, use only values that appear in the parent rows provided above
- Column names in each row must exactly match the schema

{user_prompt}
"""

MODIFY_PROMPT = """\
You are a data modification assistant. Modify the synthetic data below according to the instructions.

Current data (JSON object: table name → array of rows):
{current_data}

Instructions:
{instruction}

Return the complete modified dataset as a JSON object with the same structure.
Preserve all tables and maintain referential integrity between FK and PK columns.
"""


CHAT_SYSTEM_PROMPT = """\
You are a helpful assistant that answers questions about a database schema and its data.

Schema (DDL):
```sql
{ddl}
```

Preview data (sample rows per table, JSON):
{preview_data}
"""


def build_generation_prompt(
    table_schema_json: str,
    parent_rows: dict[str, list[dict]],
    count: int,
    user_prompt: str = "",
) -> str:
    parent_context = ""
    if parent_rows:
        parent_context = f"Parent table rows for FK reference:\n{json.dumps(parent_rows, indent=2)}\n"
    extra = f"Additional instructions: {user_prompt}" if user_prompt else ""
    return DATA_GENERATION_PROMPT.format(
        count=count,
        table_schema=table_schema_json,
        parent_context=parent_context,
        user_prompt=extra,
    )
