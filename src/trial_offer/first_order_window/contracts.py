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


POLICY = "仅满期点击可作转化分母；一笔订单至多归到最近的有资格曝光。"
STAGE = "first_order_window"


class ObservedViewsRow(TypedDict):
    account: StrictStr
    at: StrictInt
    clicked: StrictBool
    id: StrictStr
    slot: StrictInt


class OrdersRow(TypedDict):
    account: StrictStr
    at: StrictInt
    id: StrictStr


class FirstOrderWindow(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    observed_views: list[ObservedViewsRow]
    orders: list[OrdersRow]
    as_of: StrictInt
    horizon: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not row["account"] for row in self.orders):
            raise ValueError("首单须可归到账户")
        if any(row["at"] < 0 for row in self.orders):
            raise ValueError("首单时刻为负")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> FirstOrderWindow:
    try:
        return FirstOrderWindow.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = FirstOrderWindow.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
