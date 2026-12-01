from .contracts import TrialRelease

from .dispatch import handoff


def calculate(request: TrialRelease) -> dict:
    gain_review = request.gain_review
    likelihood = request.likelihood
    censored_clicks = request.censored_clicks
    order_attribution = request.order_attribution
    reasons = sorted(set(gain_review["shortfalls"]))
    if "INSUFFICIENT_SETTLED_CLICKS" in reasons:
        action = "WAIT_FOR_ORDERS"
    elif reasons:
        action = "RETAIN_CURRENT_BUDGET"
    else:
        action = "RELEASE_TRIAL_SPEND"
    if set(censored_clicks) & order_attribution.keys():
        raise ValueError("unsettled exposure cannot carry final attribution")
    if len(set(order_attribution.values())) != len(order_attribution):
        raise ValueError("one paid order cannot settle multiple exposure rows")
    outcome = {
        "decision": action,
        "expected_gain": gain_review["expected_gain"],
        "evidence": {
            "ctr": likelihood["ctr"],
            "cvr": likelihood["cvr"],
            "mature": likelihood["mature"],
            "awaiting": sorted(set(censored_clicks)),
            "order_ids": sorted(order_attribution.values()),
        },
        "reasons": reasons,
    }
    outcome["handoff"] = handoff(request, outcome)
    return outcome


def review(request: TrialRelease, output: dict) -> dict:
    if not (output["decision"] != "RELEASE_TRIAL_SPEND" or not output["reasons"]):
        raise ValueError("trial_release" + " 结果无法与业务输入对账")
    result = {
        "verified_order_ids": len(output["evidence"]["order_ids"]),
        "waiting_for_label": len(output["evidence"]["awaiting"]),
        "release_block_count": len(output["reasons"]),
    }
    return result
