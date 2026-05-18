ARG PYTHON_VERSION=3.13

FROM ghcr.io/astral-sh/uv:python3.13-alpine AS deps-compile
WORKDIR /
COPY uv.lock pyproject.toml /
RUN uv export --no-dev -o /requirements.txt

FROM python:${PYTHON_VERSION}-slim-bookworm AS base
ENV PYTHONUTF8=1
ENV PYTHONUNBUFFERED=1

RUN pip install --no-cache-dir --upgrade pip
COPY --from=deps-compile /requirements.txt /
RUN pip install --no-cache-dir -r /requirements.txt

WORKDIR /src
COPY src /src

ARG RELEASE=unset
ENV RELEASE=$RELEASE

FROM base AS web
HEALTHCHECK CMD python manage.py check || exit 1
CMD ["gunicorn", "core.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2", "--threads", "4", "--timeout", "120"]
