from django.conf import settings
from google import genai

_client: genai.Client | None = None


def get_client() -> genai.Client:
    global _client  # noqa: PLW0603
    if _client is None:
        _client = genai.Client(
            vertexai=True,
            project=settings.GCP_PROJECT,
            location=settings.GCP_LOCATION,
        )
    return _client
