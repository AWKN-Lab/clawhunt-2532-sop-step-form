"""提交接口适配层（S3-SOP-010）。

`handle_submit()` 是约定提交接口的纯函数等价实现：
校验通过返回 (200, {"ok": True})；校验失败返回
(422, {"errors": [{field, code, message}, ...]})。
生产时挂到 FastAPI 路由即可（见 README）。
"""

from __future__ import annotations

from .form_schema import FormDefinition, demo_definition
from .validator import ValidationContext, validate


def handle_submit(definition: FormDefinition, values: dict,
                  ctx: ValidationContext | None = None) -> tuple[int, dict]:
    errors = validate(definition, values, ctx)
    if errors:
        return 422, {"errors": errors}
    return 200, {"ok": True}


def demo_valid_values() -> dict:
    """演示表单的一组全部合法的提交值（虚构测试数据）。"""
    return {
        "summary": "现场拜访小结",
        "notes": "客户希望下周再约一次，带产品手册。",
        "score": 85,
        "visit_date": "2026-11-27",
        "start_at": "2026-11-27T10:30",
        "channel": "onsite",
        "tags": ["follow_up", "key_account"],
        "report_file": "sop/demo/report-001.pdf",
        "related_company": {"kind": "company", "id": "co-demo-001"},
        "confirmed": True,
    }
