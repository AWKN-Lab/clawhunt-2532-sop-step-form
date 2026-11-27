"""SOP 步骤输出表单定义（S3-SOP-010）。

字段类型（10 种）：text、textarea、number、date、datetime、select、
multiselect（选项可来自 S2-TAX 字典编码）、attachment（对象存储文件键）、
object_ref（企业 / 联系人 / 活动 / 商机）、boolean。

约束：required、min、max、maxLength、options_source。
只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class FieldType(str, Enum):
    TEXT = "text"
    TEXTAREA = "textarea"
    NUMBER = "number"
    DATE = "date"
    DATETIME = "datetime"
    SELECT = "select"
    MULTISELECT = "multiselect"
    ATTACHMENT = "attachment"
    OBJECT_REF = "object_ref"
    BOOLEAN = "boolean"


ALL_FIELD_TYPES = [t.value for t in FieldType]

# object_ref 允许指向的四类对象（任务原文）。
OBJECT_REF_KINDS = ("company", "contact", "event", "opportunity")


@dataclass
class FormField:
    """一个输出表单字段的格式定义。"""

    name: str
    type: FieldType
    required: bool = False
    min: float | None = None          # number：最小值
    max: float | None = None          # number：最大值
    max_length: int | None = None     # text / textarea：最大字符数
    options_source: str | None = None  # select / multiselect：S2-TAX 字典编码
    options: list[str] | None = None  # 内联选项（无字典时用）
    ref_kind: str | None = None       # object_ref：company/contact/event/opportunity


@dataclass
class FormDefinition:
    """一份步骤输出表单的格式定义。"""

    step_code: str
    fields: list[FormField] = field(default_factory=list)

    def field(self, name: str) -> FormField | None:
        for f in self.fields:
            if f.name == name:
                return f
        return None

    def to_dict(self) -> dict:
        """供前端渲染器（S3-SOP-022）与表单设计器（S3-SOP-025）共用的定义。"""
        out = {"step_code": self.step_code, "fields": []}
        for f in self.fields:
            item: dict = {"name": f.name, "type": f.type.value,
                          "required": f.required}
            if f.min is not None:
                item["min"] = f.min
            if f.max is not None:
                item["max"] = f.max
            if f.max_length is not None:
                item["maxLength"] = f.max_length
            if f.options_source is not None:
                item["options_source"] = f.options_source
            if f.options is not None:
                item["options"] = f.options
            if f.ref_kind is not None:
                item["ref_kind"] = f.ref_kind
            out["fields"].append(item)
        return out


def demo_definition() -> FormDefinition:
    """演示表单：10 种字段类型各一个，全部用虚构测试数据。"""
    return FormDefinition(
        step_code="SOP-STEP-DEMO-001",
        fields=[
            FormField("summary", FieldType.TEXT, required=True, max_length=100),
            FormField("notes", FieldType.TEXTAREA, required=False, max_length=500),
            FormField("score", FieldType.NUMBER, required=True, min=0, max=100),
            FormField("visit_date", FieldType.DATE, required=True),
            FormField("start_at", FieldType.DATETIME, required=True),
            FormField("channel", FieldType.SELECT, required=True,
                      options_source="SOP_CHANNEL"),
            FormField("tags", FieldType.MULTISELECT, required=False,
                      options_source="SOP_TAG"),
            FormField("report_file", FieldType.ATTACHMENT, required=True),
            FormField("related_company", FieldType.OBJECT_REF, required=True,
                      ref_kind="company"),
            FormField("confirmed", FieldType.BOOLEAN, required=True),
        ],
    )
