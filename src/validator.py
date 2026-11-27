"""服务端提交校验器（S3-SOP-010）。

对一份步骤输出表单的提交值逐字段校验，返回字段级错误列表，
每条错误固定为 {field, code, message} 三个字段。

错误码：
- SOP_FORM_REQUIRED：必填字段缺失
- SOP_FORM_TYPE：值类型不符（number 非数字、boolean 非布尔、日期格式错误等）
- SOP_FORM_MIN / SOP_FORM_MAX：number 超出 min / max
- SOP_FORM_MAX_LENGTH：text / textarea 超出 maxLength
- SOP_FORM_DICT_UNKNOWN：字典型取值不在字典内
- SOP_FORM_DICT_DISABLED：字典型取值为已停用条目
- SOP_FORM_ATTACHMENT_MISSING：附件文件不存在
- SOP_FORM_ATTACHMENT_NOT_OWNED：附件不属于本实例
- SOP_FORM_REF_NOT_FOUND：object_ref 指向的对象不存在
- SOP_FORM_REF_NOT_VISIBLE：object_ref 指向的对象执行人不可见
- SOP_FORM_UNKNOWN_FIELD：提交了定义之外的字段
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .form_schema import FieldType, FormDefinition
from .stubs import DictionaryClient, ObjectRegistry, ObjectStore

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?$")


@dataclass
class ValidationContext:
    """校验上下文：实例归属与执行人。"""

    instance_id: str = "inst-demo-001"
    executor_id: str = "exec-demo-001"
    dictionary: DictionaryClient | None = None
    object_store: ObjectStore | None = None
    object_registry: ObjectRegistry | None = None

    def __post_init__(self) -> None:
        self.dictionary = self.dictionary or DictionaryClient()
        self.object_store = self.object_store or ObjectStore()
        self.object_registry = self.object_registry or ObjectRegistry()


def _err(field: str, code: str, message: str) -> dict:
    return {"field": field, "code": code, "message": message}


def _is_missing(value) -> bool:
    return value is None or (isinstance(value, str) and value.strip() == "")


def _valid_date(value: str) -> bool:
    if not _DATE_RE.match(value):
        return False
    y, m, d = (int(p) for p in value.split("-"))
    return 1 <= m <= 12 and 1 <= d <= 31


def _valid_datetime(value: str) -> bool:
    if not _DATETIME_RE.match(value):
        return False
    date_part, time_part = re.split(r"[T ]", value, maxsplit=1)
    if not _valid_date(date_part):
        return False
    parts = time_part.split(":")
    hh, mm = int(parts[0]), int(parts[1])
    ss = int(parts[2]) if len(parts) > 2 else 0
    return 0 <= hh <= 23 and 0 <= mm <= 59 and 0 <= ss <= 59


def _check_dict_value(field_name: str, value: str, dict_code: str,
                      ctx: ValidationContext, errors: list[dict]) -> None:
    entry = ctx.dictionary.lookup(dict_code, value)
    if entry is None:
        errors.append(_err(field_name, "SOP_FORM_DICT_UNKNOWN",
                           f"取值 {value!r} 不在字典 {dict_code} 内"))
    elif entry.disabled:
        errors.append(_err(field_name, "SOP_FORM_DICT_DISABLED",
                           f"取值 {value!r} 在字典 {dict_code} 内已停用"))


def validate(definition: FormDefinition, values: dict,
             ctx: ValidationContext | None = None) -> list[dict]:
    """校验提交值，返回字段级错误列表（空列表表示全部通过）。"""
    ctx = ctx or ValidationContext()
    errors: list[dict] = []
    known = {f.name for f in definition.fields}

    for name in values:
        if name not in known:
            errors.append(_err(name, "SOP_FORM_UNKNOWN_FIELD",
                               f"字段 {name!r} 不在表单定义内"))

    for f in definition.fields:
        value = values.get(f.name)
        if _is_missing(value):
            if f.required:
                errors.append(_err(f.name, "SOP_FORM_REQUIRED",
                                   f"字段 {f.name!r} 为必填"))
            continue

        t = f.type
        if t in (FieldType.TEXT, FieldType.TEXTAREA):
            if not isinstance(value, str):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为文本"))
            elif f.max_length is not None and len(value) > f.max_length:
                errors.append(_err(f.name, "SOP_FORM_MAX_LENGTH",
                                   f"字段 {f.name!r} 超出最大长度 {f.max_length}"))
        elif t == FieldType.NUMBER:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为数字"))
            else:
                if f.min is not None and value < f.min:
                    errors.append(_err(f.name, "SOP_FORM_MIN",
                                       f"字段 {f.name!r} 小于最小值 {f.min}"))
                if f.max is not None and value > f.max:
                    errors.append(_err(f.name, "SOP_FORM_MAX",
                                       f"字段 {f.name!r} 大于最大值 {f.max}"))
        elif t == FieldType.DATE:
            if not isinstance(value, str) or not _valid_date(value):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为 YYYY-MM-DD 日期"))
        elif t == FieldType.DATETIME:
            if not isinstance(value, str) or not _valid_datetime(value):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为 YYYY-MM-DDTHH:MM 日期时间"))
        elif t == FieldType.SELECT:
            if not isinstance(value, str):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为单选字符串"))
            elif f.options_source:
                _check_dict_value(f.name, value, f.options_source, ctx, errors)
            elif f.options is not None and value not in f.options:
                errors.append(_err(f.name, "SOP_FORM_DICT_UNKNOWN",
                                   f"取值 {value!r} 不在可选值内"))
        elif t == FieldType.MULTISELECT:
            if not isinstance(value, list) or any(
                    not isinstance(v, str) for v in value):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为字符串数组"))
            elif f.options_source:
                for v in value:
                    _check_dict_value(f.name, v, f.options_source, ctx, errors)
            elif f.options is not None:
                for v in value:
                    if v not in f.options:
                        errors.append(_err(f.name, "SOP_FORM_DICT_UNKNOWN",
                                           f"取值 {v!r} 不在可选值内"))
        elif t == FieldType.ATTACHMENT:
            if not isinstance(value, str):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为对象存储文件键"))
            elif not ctx.object_store.exists(value):
                errors.append(_err(f.name, "SOP_FORM_ATTACHMENT_MISSING",
                                   f"附件 {value!r} 不存在"))
            elif not ctx.object_store.belongs_to_instance(value, ctx.instance_id):
                errors.append(_err(f.name, "SOP_FORM_ATTACHMENT_NOT_OWNED",
                                   f"附件 {value!r} 不属于本实例"))
        elif t == FieldType.OBJECT_REF:
            if not isinstance(value, dict) or "id" not in value:
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为 {{kind, id}} 对象引用"))
            else:
                obj = ctx.object_registry.find(value["id"])
                if obj is None:
                    errors.append(_err(f.name, "SOP_FORM_REF_NOT_FOUND",
                                       f"引用对象 {value['id']!r} 不存在"))
                elif f.ref_kind is not None and obj.kind != f.ref_kind:
                    errors.append(_err(f.name, "SOP_FORM_REF_NOT_FOUND",
                                       f"引用对象 {value['id']!r} 不是 {f.ref_kind}"))
                elif not ctx.object_registry.visible_to(value["id"],
                                                        ctx.executor_id):
                    errors.append(_err(f.name, "SOP_FORM_REF_NOT_VISIBLE",
                                       f"引用对象 {value['id']!r} 执行人不可见"))
        elif t == FieldType.BOOLEAN:
            if not isinstance(value, bool):
                errors.append(_err(f.name, "SOP_FORM_TYPE",
                                   f"字段 {f.name!r} 应为布尔值"))
    return errors
