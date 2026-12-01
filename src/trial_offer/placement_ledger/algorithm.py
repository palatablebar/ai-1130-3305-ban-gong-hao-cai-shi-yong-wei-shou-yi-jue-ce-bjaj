from .contracts import PlacementLedger


def calculate(request: PlacementLedger) -> dict:
    views = request.views
    as_of = request.as_of
    book = {}
    future = []
    for event in views:
        key = event["id"]
        if not key or type(event["clicked"]) is not bool or type(event["slot"]) is not int:
            raise ValueError("invalid view")
        if type(event["at"]) is not int or min(event["slot"], event["at"] + 1) < 1:
            raise ValueError("invalid placement")
        if event["at"] > as_of:
            future.append(key)
            continue
        previous = book.setdefault(key, event)
        if previous != event:
            raise ValueError("conflicting view id")
    observed = sorted(book.values(), key=lambda row: (row["at"], row["id"]))
    return {
        "observed_views": observed,
        "future_views": sorted(set(future)),
        "duplicates": sum(row["at"] <= as_of for row in views) - len(observed),
    }


def review(request: PlacementLedger, output: dict) -> dict:
    if not (
        len(request.views)
        == len(output["observed_views"])
        + output["duplicates"]
        + sum(row["at"] > request.as_of for row in request.views)
    ):
        raise ValueError("placement_ledger" + " 结果无法与业务输入对账")
    result = {
        "raw_trial_views": len(request.views),
        "timestamp_exclusions": sum(event["at"] > request.as_of for event in request.views),
        "replayed_view_ids": output["duplicates"],
    }
    platform = {}
    for seen in output["observed_views"]:
        placement = str(seen["slot"])
        counters = platform.setdefault(placement, {"views": 0, "clicks": 0})
        counters["views"] += 1
        counters["clicks"] += seen["clicked"]
    result["observed_by_placement"] = platform
    return result
