import json

import pytest

from apps.data_generation.models import GeneratedDataSet, PreviewData
from apps.data_generation.services.data_generator import DataGenerator

pytestmark = pytest.mark.django_db


def _consume(generator) -> list[dict]:
    return [json.loads(sse_line[6:]) for sse_line in generator if sse_line.startswith("data: ")]


def test_data_generator_yields_start_event(mock_gemini, dataset, sample_ddl):  # noqa: ARG001
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    assert events[0]["event"] == "start"
    assert events[0]["generatedId"] == str(dataset.id)


def test_data_generator_yields_row_events(mock_gemini, dataset, sample_ddl):  # noqa: ARG001
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    row_events = [e for e in events if e["event"] == "row"]
    assert len(row_events) == 6  # 3 authors + 3 books


def test_data_generator_yields_done_event(mock_gemini, dataset, sample_ddl):  # noqa: ARG001
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    assert events[-1]["event"] == "done"


def test_data_generator_creates_preview_data_rows(mock_gemini, dataset, sample_ddl):  # noqa: ARG001
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    list(gen)  # consume fully
    assert PreviewData.objects.filter(dataset=dataset, table_name="authors").count() == 3
    assert PreviewData.objects.filter(dataset=dataset, table_name="books").count() == 3


def test_data_generator_sets_status_done(mock_gemini, dataset, sample_ddl):  # noqa: ARG001
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    list(gen)
    dataset.refresh_from_db()
    assert dataset.status == GeneratedDataSet.Status.DONE


def test_data_generator_yields_error_event_on_failure(mocker, dataset, sample_ddl):
    mocker.patch(
        "apps.data_generation.services.schema_extractor.get_client",
        side_effect=RuntimeError("boom"),
    )
    gen = DataGenerator(dataset=dataset, ddl=sample_ddl)()
    events = _consume(gen)
    assert any(e["event"] == "error" for e in events)
    dataset.refresh_from_db()
    assert dataset.status == GeneratedDataSet.Status.FAILED
