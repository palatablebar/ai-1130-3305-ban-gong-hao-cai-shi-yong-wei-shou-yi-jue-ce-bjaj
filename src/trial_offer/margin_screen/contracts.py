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


POLICY = "按可归因的点击并转化概率计算每次曝光期望净毛利，以最低满期支持度保护放量。"
STAGE = "margin_screen"


class MarginScreen(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    likelihood: dict[str, JsonValue]
    cost: float
    margin: float
    min_gain: float
    minimum_support: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.margin < self.cost and self.min_gain > self.margin:
            raise ValueError("最低增益超过可开票毛利")
        if self.likelihood["mature"] < 0:
            raise ValueError("满期点击数不能为负")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> MarginScreen:
    try:
        return MarginScreen.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = MarginScreen.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
