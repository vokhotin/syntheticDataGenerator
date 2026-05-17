import environ

env = environ.Env()

GCP_PROJECT: str = env("GCP_PROJECT", default="")
GCP_LOCATION: str = env("GCP_LOCATION", default="us-central1")
GEMINI_MODEL: str = env("GEMINI_MODEL", default="gemini-2.0-flash-001")
