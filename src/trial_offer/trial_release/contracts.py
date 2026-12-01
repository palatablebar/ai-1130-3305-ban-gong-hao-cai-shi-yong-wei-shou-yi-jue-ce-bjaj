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


POLICY = "先处理成熟度拦截再判断利润，把仍待结算的曝光和订单证据一并归档。"
STAGE = "trial_release"


class TrialRelease(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    gain_review: dict[str, JsonValue]
    likelihood: dict[str, JsonValue]
    censored_clicks: list[StrictStr]
    order_attribution: dict[str, JsonValue]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not order.strip() for order in self.order_attribution.values()):
            raise ValueError("已归因首单号为空")
        if set(self.gain_review["shortfalls"]) - {"LOW_NET_GAIN", "INSUFFICIENT_SETTLED_CLICKS"}:
            raise ValueError("试用审核原因未知")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> TrialRelease:
    try:
        return TrialRelease.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = TrialRelease.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
