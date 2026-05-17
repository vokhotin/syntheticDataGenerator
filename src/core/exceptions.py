from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


class BaseDataGenerationError(Exception):
    pass


class BaseGenerationLimitError(BaseDataGenerationError):
    pass


def custom_exception_handler(exc: Exception, context: dict) -> Response | None:
    if isinstance(exc, BaseGenerationLimitError):
        return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

    if isinstance(exc, BaseDataGenerationError):
        return Response({"error": str(exc)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return exception_handler(exc, context)
