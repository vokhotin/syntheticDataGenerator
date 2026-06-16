import re

from django.db import connection

from apps.data_generation.exceptions import SchemaApplyError
from core.services import BaseService


def _mysql_to_postgres(ddl: str) -> str:
    ddl = re.sub(r"\bBIGINT\s+PRIMARY\s+KEY\s+AUTO_INCREMENT\b", "BIGSERIAL PRIMARY KEY", ddl, flags=re.IGNORECASE)
    ddl = re.sub(r"\bINT\s+PRIMARY\s+KEY\s+AUTO_INCREMENT\b", "SERIAL PRIMARY KEY", ddl, flags=re.IGNORECASE)
    ddl = re.sub(r"\bAUTO_INCREMENT\b", "", ddl, flags=re.IGNORECASE)
    ddl = re.sub(r"\bENUM\s*\([^)]*\)", "VARCHAR(100)", ddl, flags=re.IGNORECASE)
    ddl = re.sub(r"\bDATETIME\b", "TIMESTAMP", ddl, flags=re.IGNORECASE)
    return ddl


def _extract_inline_fks(table_name: str, statement: str) -> list[str]:
    fks = re.findall(
        r"FOREIGN\s+KEY\s*\(\s*([^)]+?)\s*\)\s*REFERENCES\s+[`\"]?(\w+)[`\"]?\s*\(\s*([^)]+?)\s*\)",
        statement,
        re.IGNORECASE,
    )
    return [
        f"ALTER TABLE {table_name} ADD FOREIGN KEY ({col}) REFERENCES {ref_table} ({ref_col}) DEFERRABLE INITIALLY DEFERRED"
        for col, ref_table, ref_col in fks
    ]


def _strip_inline_fks(statement: str) -> str:
    # Remove line comments so they don't sit between a comma and a FOREIGN KEY clause
    statement = re.sub(r"--[^\n]*", "", statement)
    # Strip named: CONSTRAINT fk_name FOREIGN KEY (...) REFERENCES ...
    statement = re.sub(
        r",\s*CONSTRAINT\s+[`\"]?\w+[`\"]?\s+FOREIGN\s+KEY\s*\([^)]+\)\s*REFERENCES\s+[`\"]?\w+[`\"]?\s*\([^)]+\)(?:\s+ON\s+\w+\s+\w+)*",
        "",
        statement,
        flags=re.IGNORECASE,
    )
    # Strip bare: FOREIGN KEY (...) REFERENCES ...
    statement = re.sub(
        r",\s*FOREIGN\s+KEY\s*\([^)]+\)\s*REFERENCES\s+[`\"]?\w+[`\"]?\s*\([^)]+\)(?:\s+ON\s+\w+\s+\w+)*",
        "",
        statement,
        flags=re.IGNORECASE,
    )
    return statement


class SchemaApplier(BaseService):
    def __init__(self, ddl: str) -> None:
        self.ddl = ddl

    def act(self) -> None:
        ddl = _mysql_to_postgres(self.ddl)
        raw_statements = [s.strip() for s in ddl.split(";") if s.strip()]

        table_names: list[str] = []
        create_statements: list[str] = []

        for stmt in raw_statements:
            create_match = re.search(
                r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"]?(\w+)[`\"]?",
                stmt,
                re.IGNORECASE,
            )
            if create_match:
                name = create_match.group(1)
                table_names.append(name)
                # Strip inline FK constraints — AI-generated data won't have matching IDs
                # across circular FK dependencies, so we create tables without FK enforcement
                create_statements.append(_strip_inline_fks(stmt))

        try:
            with connection.cursor() as cursor:
                for name in table_names:
                    cursor.execute(f"DROP TABLE IF EXISTS {name} CASCADE")
                for stmt in create_statements:
                    cursor.execute(stmt)
        except Exception as exc:
            raise SchemaApplyError(f"Failed to apply schema: {exc}") from exc
