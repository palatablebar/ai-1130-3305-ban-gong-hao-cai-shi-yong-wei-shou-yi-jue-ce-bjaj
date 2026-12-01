from .contracts import AccountLikelihood
from math import fsum


def calculate(request: AccountLikelihood) -> dict:
    observed_views = request.observed_views
    mature_orders = request.mature_orders
    slot_propensity = request.slot_propensity
    weights = []
    clicks = []
    orders = []
    qualified = []
    for view in observed_views:
        position = str(view["slot"])
        propensity = slot_propensity[position]
        if type(propensity) not in (int, float) or not 0 < propensity <= 1:
            raise ValueError("invalid position propensity")
        weight = 1 / max(0.1, propensity)
        weights.append(weight)
        if view["clicked"]:
            clicks.append(weight)
        label = mature_orders.get(view["id"])
        if label is not None:
            if not view["clicked"] or type(label) is not int or label not in (0, 1):
                raise ValueError("invalid conversion label")
            qualified.append(weight)
            orders.append(label * weight)
    return {
        "likelihood": {
            "ctr": round((1 + fsum(clicks)) / (4 + fsum(weights)), 6),
            "cvr": round((1 + fsum(orders)) / (5 + fsum(qualified)), 6),
            "mature": len(qualified),
            "exposure_weight": fsum(weights),
        }
    }


def review(request: AccountLikelihood, output: dict) -> dict:
    if not (all(0 <= output["likelihood"][name] <= 1 for name in ("ctr", "cvr"))):
        raise ValueError("account_likelihood" + " 结果无法与业务输入对账")
    result = {
        "weighted_exposure": output["likelihood"]["exposure_weight"],
        "slot_support": len({row["slot"] for row in request.observed_views}),
        "eligible_conversion_rows": output["likelihood"]["mature"],
    }
    return result
