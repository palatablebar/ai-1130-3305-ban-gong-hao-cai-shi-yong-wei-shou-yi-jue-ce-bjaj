from .contracts import MarginScreen
from decimal import Decimal, ROUND_HALF_UP


def calculate(request: MarginScreen) -> dict:
    likelihood = request.likelihood
    cost = request.cost
    margin = request.margin
    min_gain = request.min_gain
    minimum_support = request.minimum_support
    if min(cost, margin, min_gain) < 0 or minimum_support < 1:
        raise ValueError("negative trial policy")
    ctr = Decimal(str(likelihood["ctr"]))
    cvr = Decimal(str(likelihood["cvr"]))
    if not 0 <= ctr <= 1 or not 0 <= cvr <= 1:
        raise ValueError("joint probability domain")
    value = ctr * cvr * Decimal(str(margin)) - Decimal(str(cost))
    value = value.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
    flags = []
    if likelihood["mature"] < minimum_support:
        flags.append("INSUFFICIENT_SETTLED_CLICKS")
    if value < Decimal(str(min_gain)):
        flags.append("LOW_NET_GAIN")
    joint = ctr * cvr
    floor = Decimal(str(min_gain))
    required_margin = (Decimal(str(cost)) + floor) / joint if joint else None
    maximum_cost = max(Decimal(0), joint * Decimal(str(margin)) - floor)
    return {
        "gain_review": {
            "expected_gain": float(value),
            "shortfalls": flags,
            "break_even_margin": round(cost / float(joint), 2) if joint else None,
            "margin_needed_to_expand": float(
                required_margin.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            )
            if required_margin is not None
            else None,
            "maximum_trial_cost_per_view": float(
                maximum_cost.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)
            ),
        }
    }


def review(request: MarginScreen, output: dict) -> dict:
    if not (
        bool("INSUFFICIENT_SETTLED_CLICKS" in output["gain_review"]["shortfalls"])
        == (request.likelihood["mature"] < request.minimum_support)
    ):
        raise ValueError("margin_screen" + " 结果无法与业务输入对账")
    result = {
        "required_margin": output["gain_review"]["break_even_margin"],
        "net_gain_per_exposure": output["gain_review"]["expected_gain"],
        "support_gap": max(0, request.minimum_support - request.likelihood["mature"]),
    }
    return result
