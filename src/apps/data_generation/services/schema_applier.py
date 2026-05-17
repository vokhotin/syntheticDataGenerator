from django.db import connection

from apps.data_generation.exceptions import SchemaApplyError
from core.services import BaseService


class SchemaApplier(BaseService):
    def __init__(self, ddl: str) -> None:
        self.ddl = ddl

    def act(self) -> None:
        statements = [s.strip() for s in self.ddl.split(";") if s.strip()]
        try:
            with connection.cursor() as cursor:
                for statement in statements:
                    cursor.execute(statement)
        except Exception as exc:
            raise SchemaApplyError(f"Failed to apply schema: {exc}") from exc
