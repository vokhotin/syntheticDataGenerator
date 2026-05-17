import json

import pytest
from mixer.backend.django import mixer

from apps.data_generation.models import PreviewData
from apps.data_generation.services.data_modifier import DataModifier
from apps.data_generation.tests.conftest import SAMPLE_AUTHORS, SAMPLE_BOOKS

pytestmark = pytest.mark.django_db


def _consume(generator) -> list[dict]:
    return [json.loads(line[6:]) for line in generator if line.startswith("data: ")]


def _seed_preview(dataset, authors=SAMPLE_AUTHORS, books=SAMPLE_BOOKS):
    for row in authors:
        mixer.blend(PreviewData, dataset=dataset, table_name="authors", row_data=row)
    for row in books:
        mixer.blend(PreviewData, dataset=dataset, table_name="books", row_data=row)


@pytest.fixture
def mock_gemini_modify(mocker):
    mock_client = mocker.MagicMock()
    modified = {"authors": SAMPLE_AUTHORS, "books": SAMPLE_BOOKS}
    chunk = mocker.MagicMock()
    chunk.text = json.dumps(modified)
    mock_client.models.generate_content_stream.return_value = iter([chunk])
    mocker.patch("apps.data_generation.services.data_modifier.get_client", return_value=mock_client)
    return mock_client


def test_modifier_yields_row_events(mock_gemini_modify, dataset):  # noqa: ARG001
    _seed_preview(dataset)
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    events = _consume(gen)
    row_events = [e for e in events if e["event"] == "row"]
    assert len(row_events) == 6  # 3 authors + 3 books


def test_modifier_yields_done_event(mock_gemini_modify, dataset):  # noqa: ARG001
    _seed_preview(dataset)
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    events = _consume(gen)
    assert events[-1]["event"] == "done"


def test_modifier_replaces_preview_data(mock_gemini_modify, dataset):  # noqa: ARG001
    _seed_preview(dataset)
    old_ids = set(PreviewData.objects.filter(dataset=dataset).values_list("id", flat=True))
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    list(gen)
    new_ids = set(PreviewData.objects.filter(dataset=dataset).values_list("id", flat=True))
    assert old_ids.isdisjoint(new_ids)


def test_modifier_saves_prompt_to_dataset(mock_gemini_modify, dataset):  # noqa: ARG001
    _seed_preview(dataset)
    gen = DataModifier(dataset=dataset, prompt="Make names uppercase")()
    list(gen)
    dataset.refresh_from_db()
    assert dataset.last_modify_prompt == "Make names uppercase"
