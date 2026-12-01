from types import MappingProxyType

from .placement_ledger import service as placement_ledger
from .first_order_window import service as first_order_window
from .account_likelihood import service as account_likelihood
from .margin_screen import service as margin_screen
from .trial_release import service as trial_release
from .stock_reservation import service as stock_reservation
from .documents import read_scenario
from .receipt import seal


STAGES = MappingProxyType(
    {
        "placement_ledger": placement_ledger,
        "first_order_window": first_order_window,
        "account_likelihood": account_likelihood,
        "margin_screen": margin_screen,
        "trial_release": trial_release,
        "stock_reservation": stock_reservation,
    }
)
CASE_FIELDS = frozenset(
    [
        "as_of",
        "cost",
        "existing_locks",
        "horizon",
        "margin",
        "min_gain",
        "minimum_support",
        "on_hand",
        "orders",
        "overstock_loss",
        "slot_propensity",
        "tier_policy",
        "views",
    ]
)


class WorkflowError(ValueError):
    def __init__(self, code: str, stage: str | None = None, fields: list | None = None):
        self.code = code
        self.stage = stage
        self.fields = fields or []
        super().__init__(code)

    def as_dict(self) -> dict:
        return {"code": self.code, "stage": self.stage, "fields": self.fields}


def known_fields() -> list[str]:
    return sorted(CASE_FIELDS)


def check_envelope(values: dict) -> None:
    issues = [
        {"field": field, "kind": "missing" if field in CASE_FIELDS else "unexpected"}
        for field in sorted(CASE_FIELDS ^ values.keys())
    ]
    if issues:
        raise WorkflowError("INVALID_DOCUMENT", fields=issues)


def run(values: dict, *, stop_at: str | None = None) -> dict:
    check_envelope(values)
    if stop_at is not None and stop_at not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", stop_at)
    current, trail = dict(values), []
    for stage in STAGES:
        step = probe(stage, current)
        trail.append(step)
        current.update(step["data"])
        if stage == stop_at:
            break
    return seal(values, trail, trail[-1]["data"], completed=stage == "stock_reservation")


def probe(name: str, values: dict | None) -> dict:
    module = STAGES.get(name)
    if module is None:
        raise WorkflowError("UNKNOWN_STAGE", name)
    if values is None:
        base = read_scenario("regular")
        for upstream in tuple(STAGES)[: tuple(STAGES).index(name)]:
            base.update(STAGES[upstream].execute(base))
        values = base
    try:
        return module.inspect(values)
    except ValueError as error:
        raise WorkflowError("STAGE_INPUT_REJECTED", name, getattr(error, "fields", [])) from error
