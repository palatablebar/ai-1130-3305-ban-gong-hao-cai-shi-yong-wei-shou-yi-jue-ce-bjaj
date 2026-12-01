from copy import deepcopy

import pytest
from trial_offer.stock_reservation.service import execute, inspect, schema
from trial_offer.stock_reservation.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "observed_views": [
        {"id": "E1", "account": "install-a", "slot": 1, "at": 10, "clicked": True},
        {"id": "E2", "account": "install-b", "slot": 1, "at": 12, "clicked": False},
        {"id": "E3", "account": "install-c", "slot": 2, "at": 20, "clicked": True},
        {"id": "E4", "account": "install-d", "slot": 2, "at": 30, "clicked": True},
        {"id": "E5", "account": "install-a", "slot": 2, "at": 31, "clicked": True},
    ],
    "as_of": 100,
    "on_hand": 2,
    "tier_policy": {"1": {"shortage_loss": 25}, "2": {"shortage_loss": 40}},
    "overstock_loss": 8,
    "existing_locks": [],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_enterprise_clicking_both_tiers_is_locked_at_most_once(inputs):
    payload = execute(inputs)
    locked_accounts = [row["account"] for row in payload["lock_ledger"]]
    assert locked_accounts.count("install-a") <= 1
    # install-a 两档都点过，但现货紧时让给缺货损失更高的 2 档。
    a_lock = next(row for row in payload["lock_ledger"] if row["account"] == "install-a")
    assert a_lock["slot"] == 2
    assert value_at(payload, "stock_commitment.locked_total") == 2
    assert value_at(payload, "stock_commitment.stock_remaining") == 0


def test_higher_shortage_loss_tier_wins_scarce_stock(inputs):
    inputs["on_hand"] = 1
    payload = execute(inputs)
    assert len(payload["lock_ledger"]) == 1
    assert payload["lock_ledger"][0]["slot"] == 2
    allocation = {row["slot"]: row for row in payload["tier_allocation"]}
    assert allocation[2]["allocated"] == 1
    # 未满足企业归到它点过的最高优先档：install-a/c/d 的最高优先档都是 2 档。
    assert allocation[2]["unmet"] == 2
    assert allocation[1]["unmet"] == 0
    assert value_at(payload, "stock_commitment.shortage_units") == 2


def test_equal_shortage_loss_breaks_ties_by_slot_number(inputs):
    inputs["on_hand"] = 1
    inputs["tier_policy"] = {"1": {"shortage_loss": 30}, "2": {"shortage_loss": 30}}
    payload = execute(inputs)
    assert payload["lock_ledger"][0]["slot"] == 1


def test_total_locks_never_exceed_on_hand(inputs):
    inputs["on_hand"] = 10
    payload = execute(inputs)
    assert value_at(payload, "stock_commitment.locked_total") <= inputs["on_hand"]
    assert value_at(payload, "stock_commitment.shortage_units") == 0
    # 备多了的现货按单位积压损失计入积压成本。
    assert value_at(payload, "loss_review.expected_overstock_loss") == 56.0
    assert payload["reconciliation"]["locks_within_on_hand"] is True


def test_rerun_keeps_existing_lock_quantity_and_destination(inputs):
    inputs["existing_locks"] = [
        {"account": "install-c", "slot": 2, "locked_at": 50},
    ]
    inputs["on_hand"] = 3
    payload = execute(inputs)
    kept = [row for row in payload["lock_ledger"] if row["origin"] == "existing"]
    assert kept == [
        {"account": "install-c", "slot": 2, "origin": "existing", "locked_at": 50}
    ]
    assert value_at(payload, "stock_commitment.existing_locks_kept") == 1
    assert value_at(payload, "stock_commitment.new_locks") == 2
    # 同一输入再跑一遍，锁库结果与指纹不变。
    again = execute(deepcopy(inputs))
    assert again == payload


def test_rerun_without_free_stock_adds_nothing(inputs):
    inputs["existing_locks"] = [{"account": "install-a", "slot": 1}]
    inputs["on_hand"] = 1
    payload = execute(inputs)
    assert value_at(payload, "stock_commitment.locked_total") == 1
    assert value_at(payload, "stock_commitment.new_locks") == 0
    assert payload["lock_ledger"][0] == {
        "account": "install-a",
        "slot": 1,
        "origin": "existing",
    }


def test_locks_are_reconciled_against_the_same_exposure_batch(inputs):
    # 已锁企业在当批曝光中没有点击证据，必须拒绝。
    inputs["existing_locks"] = [{"account": "ghost-account", "slot": 1}]
    with pytest.raises(StageInputError) as problem:
        execute(inputs)
    assert problem.value.fields[0]["field"] == "business_data"

    # 锁库去向与企业实际点击档位不符，同样拒绝。
    inputs["existing_locks"] = [{"account": "install-d", "slot": 1}]
    with pytest.raises(StageInputError):
        execute(inputs)


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "stock_reservation"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["on_hand"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "on_hand"
    assert "on_hand" in schema()["required"]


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


def test_duplicate_existing_lock_for_one_enterprise_is_rejected(inputs):
    inputs["existing_locks"] = [
        {"account": "install-a", "slot": 1},
        {"account": "install-a", "slot": 2},
    ]
    with pytest.raises(StageInputError):
        inspect(inputs)


def test_overstock_loss_above_every_shortage_loss_is_rejected(inputs):
    inputs["overstock_loss"] = 99
    with pytest.raises(StageInputError):
        inspect(inputs)
