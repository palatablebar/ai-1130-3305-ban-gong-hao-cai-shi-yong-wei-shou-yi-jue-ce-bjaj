from copy import deepcopy

import pytest
from trial_offer.account_likelihood.service import execute, inspect, schema
from trial_offer.account_likelihood.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "observed_views": [
        {"account": "install-a", "at": 10, "clicked": True, "id": "E1", "slot": 1},
        {"account": "install-b", "at": 12, "clicked": False, "id": "E2", "slot": 1},
        {"account": "install-c", "at": 20, "clicked": True, "id": "E3", "slot": 2},
        {"account": "install-d", "at": 98, "clicked": True, "id": "E4", "slot": 2},
    ],
    "mature_orders": {"E1": 1, "E3": 0},
    "slot_propensity": {"1": 0.8, "2": 0.4},
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_account_likelihood_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "likelihood.ctr") == 0.630435
    assert value_at(payload, "likelihood.cvr") == 0.257143
    assert value_at(payload, "likelihood.mature") == 2


def test_empty_conversions_return_prior_with_zero_support(inputs):
    amendment = {"observed_views": [], "mature_orders": {}}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "likelihood.ctr") == 0.25
    assert value_at(payload, "likelihood.cvr") == 0.2
    assert value_at(payload, "likelihood.mature") == 0


def test_inverse_propensity_clips_single_low_slot(inputs):
    amendment = {"slot_propensity": {"1": 0.8, "2": 0.01}}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "likelihood.exposure_weight") == 22.5


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "account_likelihood"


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
