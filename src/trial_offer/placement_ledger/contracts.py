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


POLICY = "按唯一曝光去重并截断未来记录，同 ID 矛盾时明确拒绝这批输入。"
STAGE = "placement_ledger"


class ViewsRow(TypedDict):
    account: StrictStr
    at: StrictInt
    clicked: StrictBool
    id: StrictStr
    slot: StrictInt


class PlacementLedger(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    views: list[ViewsRow]
    as_of: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if self.as_of < 0:
            raise ValueError("投放核对日不能为负")
        if len(self.views) > 100_000:
            raise ValueError("单份版位日志仅支持一批投放")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> PlacementLedger:
    try:
        return PlacementLedger.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = PlacementLedger.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
