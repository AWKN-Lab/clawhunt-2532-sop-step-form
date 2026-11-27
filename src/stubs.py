"""S2-TAX 字典中心、对象存储、对象可见性的接口桩（S3-SOP-010）。

生产接线：
- 字典：S2-TAX（字典与标签中心）接口，`DictionaryClient.lookup(code)`
  换成真实 S2-TAX 查询；本样品用内存字典代替，对接点见 `lookup` 注释。
- 附件：对象存储 `ObjectStore.exists(file_key)` 换成真实对象存储
  HEAD/GET 校验，并比对 `instance_id` 归属。
- object_ref：对象存在性与执行人可见性走 S2-IAM / 业务库查询。
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class DictionaryEntry:
    code: str
    label: str
    disabled: bool = False


class DictionaryClient:
    """S2-TAX 字典桩：编码 -> 条目。生产时替换为真实 S2-TAX 调用。"""

    def __init__(self, entries: dict[str, list[DictionaryEntry]] | None = None):
        self._entries: dict[str, list[DictionaryEntry]] = entries or {
            "SOP_CHANNEL": [
                DictionaryEntry("onsite", "现场拜访"),
                DictionaryEntry("phone", "电话沟通"),
                DictionaryEntry("online", "线上会议"),
                DictionaryEntry("wechat", "微信沟通", disabled=True),  # 已停用
            ],
            "SOP_TAG": [
                DictionaryEntry("follow_up", "待跟进"),
                DictionaryEntry("key_account", "重点客户"),
                DictionaryEntry("archived", "已归档", disabled=True),  # 已停用
            ],
        }

    def lookup(self, dict_code: str, value: str) -> DictionaryEntry | None:
        """返回字典条目；取值不在字典内返回 None。"""
        for entry in self._entries.get(dict_code, []):
            if entry.code == value:
                return entry
        return None


@dataclass
class StoredFile:
    file_key: str
    instance_id: str


class ObjectStore:
    """对象存储桩：文件键 -> 所属实例。生产时替换为真实对象存储校验。"""

    def __init__(self, files: list[StoredFile] | None = None):
        self._files = {f.file_key: f for f in (files or [
            StoredFile("sop/demo/report-001.pdf", "inst-demo-001"),
            StoredFile("sop/demo/photo-001.jpg", "inst-demo-001"),
        ])}

    def exists(self, file_key: str) -> bool:
        return file_key in self._files

    def belongs_to_instance(self, file_key: str, instance_id: str) -> bool:
        f = self._files.get(file_key)
        return f is not None and f.instance_id == instance_id


@dataclass
class BusinessObject:
    object_id: str
    kind: str  # company / contact / event / opportunity
    visible_to: set[str] = field(default_factory=set)


class ObjectRegistry:
    """业务对象桩：对象存在性 + 执行人可见性。生产时替换为业务库查询。"""

    def __init__(self, objects: list[BusinessObject] | None = None):
        self._objects = {o.object_id: o for o in (objects or [
            BusinessObject("co-demo-001", "company", {"exec-demo-001"}),
            BusinessObject("ct-demo-001", "contact", {"exec-demo-001"}),
            BusinessObject("ev-demo-001", "event", {"exec-demo-001"}),
            BusinessObject("op-demo-001", "opportunity", {"exec-demo-001"}),
            BusinessObject("co-hidden-001", "company", {"exec-other-999"}),
        ])}

    def find(self, object_id: str) -> BusinessObject | None:
        return self._objects.get(object_id)

    def visible_to(self, object_id: str, executor_id: str) -> bool:
        obj = self._objects.get(object_id)
        return obj is not None and executor_id in obj.visible_to
