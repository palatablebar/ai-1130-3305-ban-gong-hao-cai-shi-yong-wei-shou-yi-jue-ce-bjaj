from copy import deepcopy

import pytest
from trial_offer.first_order_window.service import execute, inspect, schema
from trial_offer.first_order_window.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "observed_views": [
        {"account": "install-a", "at": 10, "clicked": True, "id": "E1", "slot": 1},
        {"account": "install-b", "at": 12, "clicked": False, "id": "E2", "slot": 1},
        {"account": "install-c", "at": 20, "clicked": True, "id": "E3", "slot": 2},
        {"account": "install-d", "at": 98, "clicked": True, "id": "E4", "slot": 2},
    ],
    "orders": [
        {"id": "O1", "account": "install-a", "at": 15},
        {"id": "O2", "account": "install-c", "at": 30},
        {"id": "O3", "account": "install-a", "at": 1},
    ],
    "as_of": 100,
    "horizon": 10,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_first_order_window_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "mature_orders") == {"E1": 1, "E3": 0}
    assert value_at(payload, "censored_clicks") == ["E4"]


def test_right_edge_order_is_excluded(inputs):
    amendment = {"orders": [{"id": "O2", "account": "install-c", "at": 30}]}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "mature_orders") == {"E1": 0, "E3": 0}
    assert value_at(payload, "order_attribution") == {}


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "first_order_window"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["observed_views"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "observed_views"
    assert "observed_views" in schema()["required"]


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
