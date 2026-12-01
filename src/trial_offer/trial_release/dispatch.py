from .contracts import TrialRelease


def handoff(request: TrialRelease, outcome: dict) -> dict:
    """将每次展示的经济阈值转换为投放复核待办，避免把未知转化或低增益作为追加预算。"""
    prior_actions = {
        "WAIT_FOR_ORDERS": "补齐首单结算后重测",
        "RETAIN_CURRENT_BUDGET": "沿用现有试用预算",
        "RELEASE_TRIAL_SPEND": "允许追加试用展示",
    }
    next_action = prior_actions[outcome["decision"]]
    evidence = outcome["evidence"]
    conversion_per_thousand = round(1000 * evidence["ctr"] * evidence["cvr"], 3)
    return {
        "campaign_action": next_action,
        "net_for_thousand_impressions": round(1000 * outcome["expected_gain"], 2),
        "estimated_paid_orders_per_thousand": conversion_per_thousand,
        "clicked_and_settled": evidence["mature"],
        "pending_exposure_ids": evidence["awaiting"],
        "credited_order_ids": evidence["order_ids"],
    }
