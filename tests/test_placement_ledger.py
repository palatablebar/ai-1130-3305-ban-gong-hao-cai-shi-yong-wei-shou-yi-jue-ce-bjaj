from copy import deepcopy

import pytest
from trial_offer.placement_ledger.service import execute, inspect, schema
from trial_offer.placement_ledger.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "views": [
        {"id": "E1", "account": "install-a", "slot": 1, "at": 10, "clicked": True},
        {"id": "E2", "account": "install-b", "slot": 1, "at": 12, "clicked": False},
        {"id": "E3", "account": "install-c", "slot": 2, "at": 20, "clicked": True},
        {"id": "E4", "account": "install-d", "slot": 2, "at": 98, "clicked": True},
        {"id": "E1", "account": "install-a", "slot": 1, "at": 10, "clicked": True},
    ],
    "as_of": 100,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_placement_ledger_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "duplicates") == 1
    assert value_at(payload, "observed_views.0.id") == "E1"


def test_future_view_does_not_enter_placement_populations(inputs):
    amendment = {"as_of": 18}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "future_views") == ["E3", "E4"]
    assert value_at(payload, "duplicates") == 1


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "placement_ledger"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["views"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "views"
    assert "views" in schema()["required"]


def test_stage_observations_are_present_and_stable(inputs):
    stage_record = inspect(inputs)
    assert stage_record["observations"]
    assert stage_record["observations"] == inspect(inputs)["observations"]


def test_stage_never_mutates_the_request(inputs):
    pristine = deepcopy(inputs)
    first = execute(inputs)
    second = execute(inputs)
    assert inputs == pristine
    assert first == second
    assert first is not second
