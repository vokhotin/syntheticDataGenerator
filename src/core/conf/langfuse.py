import environ

env = environ.Env()

LANGFUSE_PUBLIC_KEY: str = env("LANGFUSE_PUBLIC_KEY", default="")
LANGFUSE_SECRET_KEY: str = env("LANGFUSE_SECRET_KEY", default="")
LANGFUSE_HOST: str = env("LANGFUSE_HOST", default="http://localhost:3000")
