from copy import deepcopy

import pytest
from trial_offer.margin_screen.service import execute, inspect, schema
from trial_offer.margin_screen.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "likelihood": {"ctr": 0.630435, "cvr": 0.257143, "mature": 2, "exposure_weight": 7.5},
    "cost": 1,
    "margin": 30,
    "min_gain": 4,
    "minimum_support": 2,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_margin_screen_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "gain_review.expected_gain") == 3.86
    assert value_at(payload, "gain_review.shortfalls") == ["LOW_NET_GAIN"]


def test_large_probability_does_not_override_support_floor(inputs):
    amendment = {"minimum_support": 8, "min_gain": 0}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "gain_review.shortfalls") == ["INSUFFICIENT_SETTLED_CLICKS"]


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "margin_screen"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["likelihood"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "likelihood"
    assert "likelihood" in schema()["required"]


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
