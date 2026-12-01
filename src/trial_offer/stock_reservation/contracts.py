from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)

from typing_extensions import NotRequired, TypedDict


POLICY = "同一企业两档都点击只锁一份；按缺货损失让档，总锁库不超现货，重跑保留已锁去向。"
STAGE = "stock_reservation"


class ObservedViewsRow(TypedDict):
    account: StrictStr
    at: StrictInt
    clicked: StrictBool
    id: StrictStr
    slot: StrictInt


class TierPolicyRow(TypedDict):
    shortage_loss: float


class LockRow(TypedDict):
    account: StrictStr
    slot: StrictInt
    locked_at: NotRequired[StrictInt]


class StockReservation(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    observed_views: list[ObservedViewsRow]
    on_hand: StrictInt
    tier_policy: dict[StrictStr, TierPolicyRow]
    overstock_loss: float
    existing_locks: list[LockRow] = []
    as_of: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.on_hand < 0:
            raise ValueError("现货数量不能为负")
        if self.overstock_loss < 0:
            raise ValueError("单位积压损失不能为负")
        if self.as_of < 0:
            raise ValueError("备货核对日不能为负")
        if not self.tier_policy:
            raise ValueError("至少配置一档备货策略")
        losses = [row["shortage_loss"] for row in self.tier_policy.values()]
        if any(loss < 0 for loss in losses):
            raise ValueError("缺货损失不能为负")
        if self.overstock_loss > min(losses):
            raise ValueError("积压损失高于各档缺货损失时不应再锁库")
        if any(not row["account"].strip() for row in self.existing_locks):
            raise ValueError("锁库企业不能为空")
        accounts = [row["account"] for row in self.existing_locks]
        if len(accounts) != len(set(accounts)):
            raise ValueError("同一企业的已锁库记录重复")
        if len(self.existing_locks) > self.on_hand:
            raise ValueError("已锁库数量超过现货")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> StockReservation:
    try:
        return StockReservation.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = StockReservation.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
