from .contracts import FirstOrderWindow
from collections import defaultdict


def calculate(request: FirstOrderWindow) -> dict:
    observed_views = request.observed_views
    orders = request.orders
    as_of = request.as_of
    horizon = request.horizon
    if horizon < 1:
        raise ValueError("attribution horizon")
    clicked = defaultdict(list)
    waiting = []
    for view in observed_views:
        if not view["clicked"]:
            continue
        if view["at"] + horizon > as_of:
            waiting.append(view["id"])
        clicked[view["account"]].append(view)
    credit = {}
    used = set()
    for order in sorted(orders, key=lambda row: (row["at"], row["id"])):
        if order["id"] in used or order["at"] > as_of:
            continue
        used.add(order["id"])
        possibilities = [
            view
            for view in clicked[order["account"]]
            if view["at"] <= order["at"] < view["at"] + horizon
        ]
        if possibilities:
            closest = max(possibilities, key=lambda row: (row["at"], row["id"]))
            credit.setdefault(closest["id"], order["id"])
    truth = {
        view["id"]: int(view["id"] in credit)
        for series in clicked.values()
        for view in series
        if view["id"] not in waiting
    }
    return {
        "mature_orders": truth,
        "order_attribution": {key: credit[key] for key in truth if key in credit},
        "censored_clicks": sorted(waiting),
    }


def review(request: FirstOrderWindow, output: dict) -> dict:
    if not (set(output["mature_orders"]).isdisjoint(output["censored_clicks"])):
        raise ValueError("first_order_window" + " 结果无法与业务输入对账")
    result = {
        "settled_trial_clicks": len(output["mature_orders"]),
        "paid_attributions": len(output["order_attribution"]),
        "immature_clicks": len(output["censored_clicks"]),
    }
    return result
