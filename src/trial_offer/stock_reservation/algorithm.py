from decimal import Decimal, ROUND_HALF_UP

from .contracts import StockReservation


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def calculate(request: StockReservation) -> dict:
    on_hand = request.on_hand
    overstock_loss = Decimal(str(request.overstock_loss))
    policy = {int(slot): Decimal(str(row["shortage_loss"])) for slot, row in request.tier_policy.items()}

    # 同一批曝光：企业 -> 它点过的档（去重）。
    clicked: dict[str, set[int]] = {}
    for view in request.observed_views:
        if view["clicked"]:
            clicked.setdefault(view["account"], set()).add(view["slot"])
    for account, slots in clicked.items():
        missing = sorted(str(slot) for slot in slots if slot not in policy)
        if missing:
            raise ValueError(f"备货策略缺少档位 {','.join(missing)}")

    # 让档优先级：缺货损失高者先得，损失相同按档位序号稳定决胜。
    ranking = sorted(policy, key=lambda slot: (-policy[slot], slot))

    # 已锁库逐条核对去向，重跑不覆盖数量与去向。
    locked_slot: dict[str, int] = {}
    ledger: list[dict] = []
    for row in request.existing_locks:
        account, slot = row["account"], row["slot"]
        if account not in clicked:
            raise ValueError("已锁库企业没有当批点击证据")
        if slot not in clicked[account]:
            raise ValueError("已锁库去向与当批曝光档位不符")
        locked_slot[account] = slot
        entry = {"account": account, "slot": slot, "origin": "existing"}
        if "locked_at" in row:
            entry["locked_at"] = row["locked_at"]
        ledger.append(entry)

    free = on_hand - len(locked_slot)
    if free < 0:
        raise ValueError("已锁库数量超过现货")

    # 库存紧时按缺货损失让档；同一企业两档都点过，最多锁一份。
    for slot in ranking:
        candidates = sorted(account for account, slots in clicked.items() if slot in slots)
        for account in candidates:
            if account in locked_slot or free == 0:
                continue
            locked_slot[account] = slot
            ledger.append({"account": account, "slot": slot, "origin": "new"})
            free -= 1

    ledger.sort(key=lambda row: (row["slot"], row["account"]))
    predicted_accounts = len(clicked)
    locked_total = len(locked_slot)
    shortage_units = predicted_accounts - locked_total
    existing_kept = sum(1 for row in ledger if row["origin"] == "existing")

    # 未满足企业归到它点过的最高优先档，核算各档丢单。
    unmet_home = {slot: [] for slot in ranking}
    for account in sorted(clicked):
        if account not in locked_slot:
            home = next(slot for slot in ranking if slot in clicked[account])
            unmet_home[home].append(account)

    tier_allocation = []
    expected_shortage = Decimal(0)
    for slot in ranking:
        predicted = sum(1 for slots in clicked.values() if slot in slots)
        allocated = sum(1 for held in locked_slot.values() if held == slot)
        unmet = len(unmet_home[slot])
        expected_shortage += policy[slot] * unmet
        tier_allocation.append(
            {
                "slot": slot,
                "shortage_loss": _money(policy[slot]),
                "predicted": predicted,
                "allocated": allocated,
                "unmet": unmet,
            }
        )

    # 备多了的积压损失只可能来自现货未被首单预测占用的余量。
    expected_overstock = overstock_loss * max(0, on_hand - predicted_accounts)
    expected_total = expected_shortage + expected_overstock

    commitment = {
        "on_hand": on_hand,
        "predicted_accounts": predicted_accounts,
        "locked_total": locked_total,
        "stock_remaining": on_hand - locked_total,
        "existing_locks_kept": existing_kept,
        "new_locks": locked_total - existing_kept,
        "shortage_units": shortage_units,
    }
    loss_review = {
        "overstock_loss": _money(overstock_loss),
        "expected_shortage_loss": _money(expected_shortage),
        "expected_overstock_loss": _money(expected_overstock),
        "expected_total_loss": _money(expected_total),
    }
    reconciliation = {
        "locks_within_on_hand": locked_total <= on_hand,
        "locks_trace_to_exposures": all(
            row["slot"] in clicked.get(row["account"], ()) for row in ledger
        ),
        "one_lock_per_account": len({row["account"] for row in ledger}) == locked_total,
        "allocation_matches_ledger": sum(row["allocated"] for row in tier_allocation)
        == locked_total,
        "demand_matches_exposures": sum(row["predicted"] for row in tier_allocation)
        == sum(len(slots) for slots in clicked.values()),
    }
    return {
        "stock_commitment": commitment,
        "lock_ledger": ledger,
        "tier_allocation": tier_allocation,
        "loss_review": loss_review,
        "reconciliation": reconciliation,
    }


def review(request: StockReservation, output: dict) -> dict:
    checks = output["reconciliation"]
    if not all(checks.values()):
        raise ValueError("stock_reservation" + " 结果无法与业务输入对账")
    commitment = output["stock_commitment"]
    if commitment["locked_total"] != commitment["existing_locks_kept"] + commitment["new_locks"]:
        raise ValueError("stock_reservation" + " 锁库来源数量不平")
    if commitment["existing_locks_kept"] != len(request.existing_locks):
        raise ValueError("stock_reservation" + " 重跑覆盖了已锁库记录")
    return {
        "predicted_accounts": commitment["predicted_accounts"],
        "locked_total": commitment["locked_total"],
        "existing_locks_kept": commitment["existing_locks_kept"],
        "stock_remaining": commitment["stock_remaining"],
        "shortage_units": commitment["shortage_units"],
        "expected_total_loss": output["loss_review"]["expected_total_loss"],
    }
