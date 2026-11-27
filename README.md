# clawhunt-2532-sop-step-form

ClawHunt #2532 样品仓（任务编码 S3-SOP-010）：会员空间平台 · SOP 步骤输出表单定义与提交校验。

定义步骤输出表单格式（JSON Schema 子集加界面提示），实现服务端校验，返回字段级错误 `{field, code, message}`。只用虚构测试数据，不含任何真实个人信息、企业信息与客户名称。

## 字段类型（10 种）

| 类型 | 约束 | 校验 |
|---|---|---|
| text | required、maxLength | 非文本报 SOP_FORM_TYPE；超长报 SOP_FORM_MAX_LENGTH |
| textarea | required、maxLength | 同上 |
| number | required、min、max | 非数字报 SOP_FORM_TYPE；小于 min 报 SOP_FORM_MIN；大于 max 报 SOP_FORM_MAX |
| date | required | 非 YYYY-MM-DD 报 SOP_FORM_TYPE |
| datetime | required | 非 YYYY-MM-DDTHH:MM 报 SOP_FORM_TYPE |
| select | required、options_source（S2-TAX 字典编码） | 字典外取值报 SOP_FORM_DICT_UNKNOWN；已停用取值报 SOP_FORM_DICT_DISABLED |
| multiselect | required、options_source | 同上，逐项校验 |
| attachment | required | 文件不存在报 SOP_FORM_ATTACHMENT_MISSING；不属于本实例报 SOP_FORM_ATTACHMENT_NOT_OWNED |
| object_ref | required、ref_kind（company / contact / event / opportunity） | 对象不存在报 SOP_FORM_REF_NOT_FOUND；执行人不可见报 SOP_FORM_REF_NOT_VISIBLE |
| boolean | required | 非布尔值报 SOP_FORM_TYPE |

必填字段缺失报 `SOP_FORM_REQUIRED`；提交了定义之外的字段报 `SOP_FORM_UNKNOWN_FIELD`。校验通过返回 `(200, {"ok": True})`，失败返回 `(422, {"errors": [...]})`，每条错误固定为 `field`、`code`、`message` 三个字段。

格式定义由 `FormDefinition.to_dict()` 输出，前端渲染器（S3-SOP-022）与表单设计器（S3-SOP-025）共用这份定义。

## 运行与测试

```bash
bash setup.sh
```

一键自测分三步：1/3 pytest；2/3 变异自证；3/3 MANIFEST 核验。全部通过打印 `SELFTEST: PASS`。首次运行会自动建仓内 `.venv` 并安装 pytest。

也可直接跑：

```bash
python3 -m pytest -q tests/                 # 38 个测试
python3 scripts/mutation_check.py           # 变异自证（3 个变异均须被测试抓住）
```

## 验收结果（本机实测，见 evidence/ 原始日志）

- pytest：38 passed（见 `evidence/pytest-20261127.log`）。
- 变异自证：MUTATION CHECK: PASS，3/3 变异均被对应测试抓住（见 `evidence/mutation-check-20261127.log`）。
- 一键复跑：SELFTEST: PASS（见 `evidence/selftest-setup-sh-20261127.log`）。

验收标准对照：

1. 10 种字段类型各有合法与非法输入测试——每种类型至少 1 个合法测试与 1 个非法测试，共 21 个类型测试，全部通过；另有必填、未知字段、多错误并报等测试。
2. 字典外取值与已停用取值都返回字段级错误（测试）——`test_dict_unknown_returns_field_error`、`test_dict_disabled_returns_field_error`、`test_multiselect_disabled_returns_field_error`、`test_dict_unknown_and_disabled_both_reported` 全部通过，每条错误均为 `{field, code, message}`。
3. 错误响应格式为 field、code、message 三个字段（测试）——`test_error_format_three_fields` 与 `test_api_error_body_shape` 断言每条错误恰好含这三个字段，`_assert_error_shape` 在全部字典类测试中复用。

## 文件说明

- `src/form_schema.py`：表单格式定义（10 种字段类型、约束、共用定义输出）。
- `src/validator.py`：服务端校验器本体（字段级错误 `{field, code, message}`）。
- `src/api.py`：提交接口适配层，`handle_submit()` 返回 `(http_status, body)`。
- `src/stubs.py`：S2-TAX 字典、对象存储、业务对象注册表的内存桩与真实对接点说明。
- `tests/test_form_validation.py`：38 个 pytest 测试。
- `scripts/mutation_check.py`：变异自证脚本。
- `MANIFEST`：交付文件 SHA256 清单（不含 MANIFEST 自身与自测输出日志 `evidence/selftest-setup-sh-20261127.log`——后者是自测的输出文件，写入即改变自身哈希，无法列入清单自证）。

## 生产接线（FastAPI）

`handle_submit()` 是约定提交接口的纯函数等价实现，生产时挂到 FastAPI 路由即可：

```python
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from src.api import handle_submit
from src.form_schema import FormDefinition

router = APIRouter()

@router.post("/api/sop/steps/{step_id}/outputs")
def submit_step_output(step_id: str, body: dict, ctx=Depends(get_validation_context)):
    status, payload = handle_submit(load_definition(step_id), body, ctx)
    return JSONResponse(status_code=status, content=payload)
```

其中 `load_definition(step_id)` 从 SOP 步骤定义读表单格式，`get_validation_context` 注入当前实例 id、执行人与真实的 S2-TAX 字典客户端、对象存储、对象注册表；业务表统一含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at（软删除），金额以「分」存整数，配置与密钥只从环境变量读取。

## 未做项（诚实记录）

- 未接真实 FastAPI / PostgreSQL / Redis：样品用内存模型与纯函数接口层，状态码与错误码映射与约定一致，生产接线见上节。
- 未接真实 S2-TAX：用内存字典桩代替，对接点见 `src/stubs.py`；字典值变更（新增 / 停用）以 S2-TAX 为准，校验时实时查字典，不缓存快照。
- 未做前端渲染器（S3-SOP-022）与表单设计器（S3-SOP-025）：本单范围是格式定义与服务端校验，两者共用 `to_dict()` 输出的同一份定义。
