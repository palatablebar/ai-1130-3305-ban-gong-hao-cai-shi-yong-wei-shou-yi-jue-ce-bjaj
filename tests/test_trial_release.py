from copy import deepcopy

import pytest
from trial_offer.trial_release.service import execute, inspect, schema
from trial_offer.trial_release.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "gain_review": {
        "expected_gain": 3.86,
        "shortfalls": ["LOW_NET_GAIN"],
        "break_even_margin": 6.17,
        "margin_needed_to_expand": 30.84,
        "maximum_trial_cost_per_view": 0.86,
    },
    "likelihood": {"ctr": 0.630435, "cvr": 0.257143, "mature": 2, "exposure_weight": 7.5},
    "censored_clicks": ["E4"],
    "order_attribution": {"E1": "O1"},
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_trial_release_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "decision") == "RETAIN_CURRENT_BUDGET"
    assert value_at(payload, "expected_gain") == 3.86
    assert value_at(payload, "evidence.mature") == 2


def test_settlement_delay_has_priority_over_economic_hold(inputs):
    amendment = {
        "gain_review": {
            "expected_gain": 0.1,
            "shortfalls": ["LOW_NET_GAIN", "INSUFFICIENT_SETTLED_CLICKS"],
        }
    }
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "WAIT_FOR_ORDERS"


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "trial_release"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["gain_review"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "gain_review"
    assert "gain_review" in schema()["required"]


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
