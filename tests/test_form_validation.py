# -*- coding: utf-8 -*-
"""S3-SOP-010 表单定义与提交校验测试。

验收标准对照：
AC1 10 种字段类型各有合法与非法输入测试——每种类型至少 1 个合法 + 1 个非法。
AC2 字典外取值与已停用取值都返回字段级错误——test_dict_* 四个测试。
AC3 错误响应格式为 field、code、message 三个字段——test_error_format_* 与
    全套测试的 _assert_error_shape 断言。
全部用虚构测试数据。
"""

from __future__ import annotations

import copy

import pytest

from src.api import demo_valid_values, handle_submit
from src.form_schema import demo_definition
from src.validator import ValidationContext, validate


@pytest.fixture()
def definition():
    return demo_definition()


@pytest.fixture()
def valid():
    return demo_valid_values()


@pytest.fixture()
def ctx():
    return ValidationContext()


def errors_for(definition, values, ctx):
    return validate(definition, values, ctx)


def _assert_error_shape(errors):
    assert errors, "expected at least one error"
    for e in errors:
        assert set(e.keys()) == {"field", "code", "message"}, e
        assert isinstance(e["field"], str) and e["field"]
        assert isinstance(e["code"], str) and e["code"].startswith("SOP_FORM_")
        assert isinstance(e["message"], str) and e["message"]


def _field_errors(errors, field):
    return [e for e in errors if e["field"] == field]


# ---- AC1：10 种字段类型，合法输入 ----

def test_valid_submission_passes(definition, valid, ctx):
    assert validate(definition, valid, ctx) == []
    status, body = handle_submit(definition, valid, ctx)
    assert status == 200 and body == {"ok": True}


def test_text_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "summary": "简短小结"}, ctx) == []


def test_textarea_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "notes": "多行\n备注内容"}, ctx) == []


def test_number_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "score": 0}, ctx) == []
    assert validate(definition, {**valid, "score": 100}, ctx) == []


def test_date_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "visit_date": "2026-01-01"}, ctx) == []


def test_datetime_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "start_at": "2026-11-27 10:30:00"}, ctx) == []


def test_select_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "channel": "phone"}, ctx) == []


def test_multiselect_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "tags": []}, ctx) == []
    assert validate(definition, {**valid, "tags": ["follow_up"]}, ctx) == []


def test_attachment_valid(definition, valid, ctx):
    assert validate(definition,
                    {**valid, "report_file": "sop/demo/photo-001.jpg"}, ctx) == []


def test_object_ref_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "related_company": {
        "kind": "company", "id": "co-demo-001"}}, ctx) == []


def test_boolean_valid(definition, valid, ctx):
    assert validate(definition, {**valid, "confirmed": False}, ctx) == []


# ---- AC1：10 种字段类型，非法输入 ----

def test_text_too_long(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "summary": "x" * 101}, ctx)
    assert _field_errors(errs, "summary")[0]["code"] == "SOP_FORM_MAX_LENGTH"


def test_textarea_too_long(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "notes": "x" * 501}, ctx)
    assert _field_errors(errs, "notes")[0]["code"] == "SOP_FORM_MAX_LENGTH"


def test_text_wrong_type(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "summary": 123}, ctx)
    assert _field_errors(errs, "summary")[0]["code"] == "SOP_FORM_TYPE"


def test_number_wrong_type(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "score": "85"}, ctx)
    assert _field_errors(errs, "score")[0]["code"] == "SOP_FORM_TYPE"


def test_number_below_min(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "score": -1}, ctx)
    assert _field_errors(errs, "score")[0]["code"] == "SOP_FORM_MIN"


def test_number_above_max(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "score": 101}, ctx)
    assert _field_errors(errs, "score")[0]["code"] == "SOP_FORM_MAX"


def test_date_bad_format(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "visit_date": "27/11/2026"}, ctx)
    assert _field_errors(errs, "visit_date")[0]["code"] == "SOP_FORM_TYPE"


def test_datetime_bad_format(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "start_at": "2026-11-27"}, ctx)
    assert _field_errors(errs, "start_at")[0]["code"] == "SOP_FORM_TYPE"


def test_select_dict_unknown(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "channel": "pigeon"}, ctx)
    assert _field_errors(errs, "channel")[0]["code"] == "SOP_FORM_DICT_UNKNOWN"


def test_multiselect_dict_unknown(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "tags": ["follow_up", "nope"]}, ctx)
    assert _field_errors(errs, "tags")[0]["code"] == "SOP_FORM_DICT_UNKNOWN"


def test_attachment_missing_file(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "report_file": "sop/demo/gone.pdf"}, ctx)
    assert _field_errors(errs, "report_file")[0]["code"] == "SOP_FORM_ATTACHMENT_MISSING"


def test_object_ref_not_found(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "related_company": {
        "kind": "company", "id": "co-no-such"}}, ctx)
    assert _field_errors(errs, "related_company")[0]["code"] == "SOP_FORM_REF_NOT_FOUND"


def test_boolean_wrong_type(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "confirmed": "yes"}, ctx)
    assert _field_errors(errs, "confirmed")[0]["code"] == "SOP_FORM_TYPE"


# ---- AC2：字典外取值与已停用取值 ----

def test_dict_unknown_returns_field_error(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "channel": "smoke-signal"}, ctx)
    _assert_error_shape(errs)
    assert _field_errors(errs, "channel")[0]["code"] == "SOP_FORM_DICT_UNKNOWN"


def test_dict_disabled_returns_field_error(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "channel": "wechat"}, ctx)
    _assert_error_shape(errs)
    assert _field_errors(errs, "channel")[0]["code"] == "SOP_FORM_DICT_DISABLED"


def test_multiselect_disabled_returns_field_error(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "tags": ["archived"]}, ctx)
    _assert_error_shape(errs)
    assert _field_errors(errs, "tags")[0]["code"] == "SOP_FORM_DICT_DISABLED"


def test_dict_unknown_and_disabled_both_reported(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "channel": "wechat",
                                   "tags": ["zzz"]}, ctx)
    codes = {(e["field"], e["code"]) for e in errs}
    assert ("channel", "SOP_FORM_DICT_DISABLED") in codes
    assert ("tags", "SOP_FORM_DICT_UNKNOWN") in codes


# ---- AC3：错误响应格式为 field、code、message 三个字段 ----

def test_error_format_three_fields(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "summary": "", "score": 999}, ctx)
    _assert_error_shape(errs)
    assert len(_field_errors(errs, "summary")) == 1
    assert _field_errors(errs, "summary")[0]["code"] == "SOP_FORM_REQUIRED"


def test_api_error_body_shape(definition, valid, ctx):
    status, body = handle_submit(definition, {**valid, "score": "high"}, ctx)
    assert status == 422
    assert set(body.keys()) == {"errors"}
    _assert_error_shape(body["errors"])


# ---- 其余校验规则 ----

def test_required_missing(definition, valid, ctx):
    values = copy.deepcopy(valid)
    del values["summary"]
    errs = errors_for(definition, values, ctx)
    assert _field_errors(errs, "summary")[0]["code"] == "SOP_FORM_REQUIRED"


def test_optional_missing_ok(definition, valid, ctx):
    values = copy.deepcopy(valid)
    del values["notes"]
    del values["tags"]
    assert validate(definition, values, ctx) == []


def test_attachment_not_owned_by_instance(definition, valid, ctx):
    other_ctx = ValidationContext(instance_id="inst-other-999")
    errs = errors_for(definition, valid, other_ctx)
    assert _field_errors(errs, "report_file")[0]["code"] == "SOP_FORM_ATTACHMENT_NOT_OWNED"


def test_object_ref_not_visible_to_executor(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "related_company": {
        "kind": "company", "id": "co-hidden-001"}}, ctx)
    assert _field_errors(errs, "related_company")[0]["code"] == "SOP_FORM_REF_NOT_VISIBLE"


def test_object_ref_wrong_kind(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "related_company": {
        "kind": "company", "id": "ct-demo-001"}}, ctx)
    assert _field_errors(errs, "related_company")[0]["code"] == "SOP_FORM_REF_NOT_FOUND"


def test_unknown_field_reported(definition, valid, ctx):
    errs = errors_for(definition, {**valid, "surprise": 1}, ctx)
    assert _field_errors(errs, "surprise")[0]["code"] == "SOP_FORM_UNKNOWN_FIELD"


def test_multiple_errors_all_reported(definition, valid, ctx):
    values = {**valid, "summary": "x" * 101, "score": 200, "channel": "wechat"}
    errs = errors_for(definition, values, ctx)
    assert len(_field_errors(errs, "summary")) == 1
    assert len(_field_errors(errs, "score")) == 1
    assert len(_field_errors(errs, "channel")) == 1


def test_definition_dict_shared_with_renderers(definition):
    d = definition.to_dict()
    assert d["step_code"] == "SOP-STEP-DEMO-001"
    assert len(d["fields"]) == 10
    assert [f["type"] for f in d["fields"]] == [
        "text", "textarea", "number", "date", "datetime", "select",
        "multiselect", "attachment", "object_ref", "boolean"]
    channel = next(f for f in d["fields"] if f["name"] == "channel")
    assert channel["options_source"] == "SOP_CHANNEL"
    assert channel["required"] is True
