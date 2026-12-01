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


POLICY = "CTR 使用位置逆倾向和 Beta 先验；CVR 只在已结算点击上平滑。"
STAGE = "account_likelihood"


class ObservedViewsRow(TypedDict):
    account: StrictStr
    at: StrictInt
    clicked: StrictBool
    id: StrictStr
    slot: StrictInt


class AccountLikelihood(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    observed_views: list[ObservedViewsRow]
    mature_orders: dict[str, JsonValue]
    slot_propensity: dict[str, JsonValue]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.mature_orders.keys() - {row["id"] for row in self.observed_views}:
            raise ValueError("已满期标签引用未记录曝光")
        if len(self.slot_propensity) > 100:
            raise ValueError("位置参数超出投放页面版位数")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> AccountLikelihood:
    try:
        return AccountLikelihood.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = AccountLikelihood.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
