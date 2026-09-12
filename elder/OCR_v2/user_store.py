# -*- coding: utf-8 -*-
"""老人端/家人端 用户/绑定/历史/通知 内存 + JSON 持久化存储。

设计原则:
- 单进程简单实现(无外部 DB),重启后状态保留(JSON 落盘)
- 密码不存明文,使用 SHA-256 + 盐
- token 简单 base64(user_id + ts),不另起 JWT 库
- 账号种类(kind): "elder" | "family",全局唯一 user_id(同 ID 不能跨种类注册)
- 绑定仅 elder <-> family;单向申请 + 对方确认机制
- 通知队列:绑定申请/确认/解绑 都入对应用户的消息队列
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


DATA_FILE = os.getenv(
    "USER_DATA_FILE",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), ".user_data.json"),
)
_LOCK = threading.RLock()


def _hash_pwd(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(8)
    h = hashlib.sha256((salt + password).encode("utf-8")).hexdigest()
    return f"{salt}${h}"


def _verify_pwd(password: str, stored: str) -> bool:
    try:
        salt, _ = stored.split("$", 1)
    except ValueError:
        return False
    return _hash_pwd(password, salt) == stored


def _new_token(user_id: str) -> str:
    raw = f"{user_id}:{int(time.time())}:{secrets.token_hex(4)}"
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii")


def _decode_token(token: str) -> Optional[str]:
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii")).decode("utf-8")
        return raw.split(":", 1)[0]
    except Exception:
        return None


# 账号种类常量
KIND_ELDER = "elder"
KIND_FAMILY = "family"
VALID_KINDS = {KIND_ELDER, KIND_FAMILY}


@dataclass
class FamilyBinding:
    """一条家人/老人绑定关系。

    owner_user_id: 发起绑定的一方(注册时所属)
    counterpart_user_id: 对方
    owner_kind: 发起方种类(elder/family)
    counterpart_kind: 对方种类
    nickname: 发起方给对方的备注
    note: 发起方附加的申请说明(可选)
    status: pending / accepted / rejected / cancelled
    created_at: 发起时间
    resolved_at: 处理时间(accepted/rejected/cancelled 时填)
    """
    binding_id: str
    owner_user_id: str
    owner_kind: str
    counterpart_user_id: str
    counterpart_kind: str
    nickname: str = ""
    note: str = ""
    status: str = "pending"
    created_at: float = field(default_factory=time.time)
    resolved_at: Optional[float] = None

    @property
    def elder_user_id(self) -> str:
        return self.owner_user_id if self.owner_kind == KIND_ELDER else self.counterpart_user_id

    @property
    def family_user_id(self) -> str:
        return self.owner_user_id if self.owner_kind == KIND_FAMILY else self.counterpart_user_id

    @property
    def nickname_for_elder(self) -> str:
        return self.nickname if self.owner_kind == KIND_FAMILY else ""

    @property
    def nickname_for_family(self) -> str:
        return self.nickname if self.owner_kind == KIND_ELDER else ""


@dataclass
class Notification:
    """通知队列项。

    用于绑定申请/反馈/解绑等系统事件推送,首页和列表页共用。
    recipient_user_id: 谁应该看到这条消息
    kind: "bind_request" | "bind_accepted" | "bind_rejected" | "bind_cancelled"
         | "elder_uploaded" | "family_feedback"
    payload: 业务数据(dict,前端按 kind 解释)
    created_at: 推送时间
    read: 是否已被读取(列表页有"消息图标",点击进入详情后置 read=True)
    """
    notification_id: str
    recipient_user_id: str
    kind: str
    payload: Dict = field(default_factory=dict)
    created_at: float = field(default_factory=time.time)
    read: bool = False


@dataclass
class PasswordResetRequest:
    """A verified forgot-password request handled by the server admin."""
    request_id: str
    user_id: str
    submitted_nickname: str
    status: str = "pending"       # pending / completed / rejected
    verified: bool = False
    created_at: float = field(default_factory=time.time)
    resolved_at: Optional[float] = None


@dataclass
class DetectionRecord:
    """一条广告识别记录。"""
    record_id: str
    user_id: str
    media_kind: str               # image / audio / video / text
    media_name: str
    text: str                     # 识别出的全文
    is_ad: Optional[int]          # 0/1/null
    risk_level: Optional[int]     # 0/1/2/null
    risk_tags: List[str] = field(default_factory=list)
    evidence_spans: List[Dict] = field(default_factory=list)
    # 每个家人单独反馈:{family_user_id: {decision, comment, by, at}}
    family_feedbacks: Dict[str, Dict] = field(default_factory=dict)
    family_feedback: Optional[str] = None
    family_comment: Optional[str] = None
    family_feedback_by: Optional[str] = None
    family_feedback_at: Optional[float] = None
    notified: bool = False
    created_at: float = field(default_factory=time.time)
    # 原始媒体与视频封面由服务端保存并通过 HTTP 提供，家人端只拿到 URL。
    media_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    media_mime: Optional[str] = None
    source_media_name: Optional[str] = None


def _summarize_title(text: str, max_len: int = 14) -> str:
    """从识别文本生成面向用户的凝练标题。"""
    if not text:
        return "(空文本)"
    t = text.strip().replace("\n", " ").replace("\r", " ")
    category_rules = (
        (("保健品", "保健", "降压", "降糖", "治疗", "神药", "药效"), "推销保健品"),
        (("投资", "理财", "收益", "返利", "股票", "基金", "稳赚"), "推销投资理财"),
        (("中奖", "抽奖", "红包", "免费领", "赠品", "扫码领"), "诱导领取赠品"),
        (("贷款", "借款", "低息", "额度", "征信"), "推销贷款"),
        (("旅游", "旅行", "康养", "旅居"), "推销旅游服务"),
        (("课程", "培训", "学习班", "网课"), "推销培训课程"),
        (("手机", "家电", "优惠", "促销", "限时抢购"), "商品促销广告"),
    )
    for keywords, title in category_rules:
        if any(keyword in t for keyword in keywords):
            return title
    # 找第一个句末标点
    m = re.search(r"[。！？!?]", t)
    if m and m.start() < max_len:
        return t[: m.start() + 1].strip()
    if len(t) <= max_len:
        return t
    return t[:max_len].rstrip() + "…"


@dataclass
class User:
    user_id: str
    password_hash: str
    kind: str = KIND_ELDER            # elder / family
    nickname: str = "用户"
    avatar_url: Optional[str] = None
    created_at: float = field(default_factory=time.time)
    token: Optional[str] = None


class UserStore:
    """线程安全的内存 + JSON 落盘存储。"""

    def __init__(self, data_file: str = DATA_FILE) -> None:
        self.data_file = data_file
        self.users: Dict[str, User] = {}            # user_id -> User(kind 区分)
        self.bindings: Dict[str, List[FamilyBinding]] = {}   # owner_user_id -> bindings
        self.bindings_by_id: Dict[str, FamilyBinding] = {}   # binding_id -> binding
        self.records: Dict[str, DetectionRecord] = {}
        self._user_records: Dict[str, List[str]] = {}
        self._pending_messages: Dict[str, List[str]] = {}
        self.notifications: Dict[str, List[str]] = {}      # recipient_user_id -> [notification_id]
        self._notifications: Dict[str, Notification] = {}   # notification_id -> Notification
        self._password_resets: Dict[str, PasswordResetRequest] = {}
        self._password_resets_by_user: Dict[str, str] = {}
        self._load()

    # ---------------- 持久化 ----------------
    def _load(self) -> None:
        if not os.path.exists(self.data_file):
            return
        try:
            with open(self.data_file, "r", encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            return
        # 兼容旧数据:kind 字段缺失默认 elder
        for u in d.get("users", []):
            if "kind" not in u:
                u["kind"] = KIND_ELDER
            self.users[u["user_id"]] = User(**u)
        for bid, b in d.get("bindings_by_id", {}).items():
            # 兼容旧字段
            if "owner_kind" not in b:
                # 推断:旧数据 family_user_id 总是非空
                b["owner_kind"] = KIND_FAMILY if b.get("family_user_id") else KIND_ELDER
                b["counterpart_kind"] = KIND_ELDER if b["owner_kind"] == KIND_FAMILY else KIND_FAMILY
            if "note" not in b:
                b["note"] = ""
            if "resolved_at" not in b:
                b["resolved_at"] = None
            self.bindings_by_id[bid] = FamilyBinding(**b)
            owner = b["owner_user_id"]
            self.bindings.setdefault(owner, []).append(self.bindings_by_id[bid])
        self.records = {r["record_id"]: DetectionRecord(**r) for r in d.get("records", [])}
        self._user_records = d.get("user_records", {})
        self._pending_messages = d.get("pending_messages", {})
        for nid, n in d.get("_notifications", {}).items():
            self._notifications[nid] = Notification(**n)
        for uid, nids in d.get("notifications", {}).items():
            self.notifications[uid] = nids
        for rid, request in d.get("_password_resets", {}).items():
            self._password_resets[rid] = PasswordResetRequest(**request)
        self._password_resets_by_user = d.get("password_resets_by_user", {})

    def _save(self) -> None:
        d = {
            "users": [asdict(u) for u in self.users.values()],
            "bindings_by_id": {bid: asdict(b) for bid, b in self.bindings_by_id.items()},
            "records": [asdict(r) for r in self.records.values()],
            "user_records": self._user_records,
            "pending_messages": self._pending_messages,
            "_notifications": {nid: asdict(n) for nid, n in self._notifications.items()},
            "notifications": self.notifications,
            "_password_resets": {rid: asdict(request) for rid, request in self._password_resets.items()},
            "password_resets_by_user": self._password_resets_by_user,
        }
        try:
            with open(self.data_file, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    # ---------------- 用户 ----------------
    def register(self, user_id: str, password: str, kind: str = KIND_ELDER, nickname: str = "") -> Dict:
        if kind not in VALID_KINDS:
            return {"ok": False, "error": f"kind 必须是 {VALID_KINDS} 之一"}
        with _LOCK:
            if user_id in self.users:
                return {"ok": False, "error": "该用户ID已被占用,请换一个"}
            self.users[user_id] = User(
                user_id=user_id,
                password_hash=_hash_pwd(password),
                kind=kind,
                nickname=nickname or ("老人用户" if kind == KIND_ELDER else "家人用户"),
            )
            self.bindings.setdefault(user_id, [])
            self._user_records.setdefault(user_id, [])
            self._pending_messages.setdefault(user_id, [])
            self.notifications.setdefault(user_id, [])
            self._save()
            return {"ok": True, "user_id": user_id, "kind": kind}

    def login(self, user_id: str, password: str, expected_kind: Optional[str] = None) -> Dict:
        with _LOCK:
            u = self.users.get(user_id)
            if not u or not _verify_pwd(password, u.password_hash):
                return {"ok": False, "error": "用户ID或密码错误"}
            if expected_kind and u.kind != expected_kind:
                label = "老人端" if u.kind == KIND_ELDER else "家人端"
                return {"ok": False, "error": f"这是{label}账号，请到对应入口登录"}
            u.token = _new_token(user_id)
            self._save()
            return {"ok": True, "token": u.token, "user": asdict(u), "_internal_pwd": u.password_hash}

    def auth(self, token: str) -> Optional[User]:
        uid = _decode_token(token)
        if not uid:
            return None
        return self.users.get(uid)

    def update_user(self, user_id: str, **fields) -> Optional[User]:
        with _LOCK:
            u = self.users.get(user_id)
            if not u:
                return None
            for k, v in fields.items():
                if k in ("user_id", "password_hash"):
                    continue
                if hasattr(u, k):
                    setattr(u, k, v)
            self._save()
            return u

    def change_password(self, user_id: str, old_pwd: str, new_pwd: str) -> Dict:
        with _LOCK:
            u = self.users.get(user_id)
            if not u:
                return {"ok": False, "error": "用户不存在"}
            if not _verify_pwd(old_pwd, u.password_hash):
                return {"ok": False, "error": "旧密码错误"}
            if old_pwd == new_pwd:
                return {"ok": False, "error": "新密码不能与旧密码相同"}
            if len(new_pwd) < 4:
                return {"ok": False, "error": "新密码太短,至少 4 位"}
            u.password_hash = _hash_pwd(new_pwd)
            self._save()
            return {"ok": True}

    def request_password_reset(
        self,
        user_id: str,
        nickname: str,
        expected_kind: Optional[str] = None,
    ) -> Dict:
        with _LOCK:
            user = self.users.get(user_id)
            if not user:
                return {"ok": False, "error": "用户ID或用户名不匹配"}
            if expected_kind and user.kind != expected_kind:
                label = "老人端" if user.kind == KIND_ELDER else "家人端"
                return {"ok": False, "error": f"该账户只能在{label}申请密码重置"}
            if user.nickname.strip() != nickname.strip():
                return {"ok": False, "error": "用户ID或用户名不匹配"}
            existing_id = self._password_resets_by_user.get(user_id)
            existing = self._password_resets.get(existing_id) if existing_id else None
            if existing and existing.status == "pending":
                return {"ok": True, "request": asdict(existing), "reused": True}
            request = PasswordResetRequest(
                request_id=secrets.token_hex(8),
                user_id=user_id,
                submitted_nickname=nickname.strip(),
                verified=True,
            )
            self._password_resets[request.request_id] = request
            self._password_resets_by_user[user_id] = request.request_id
            self._save()
            return {"ok": True, "request": asdict(request), "reused": False}

    def get_password_reset(self, request_id: str) -> Optional[PasswordResetRequest]:
        return self._password_resets.get(request_id)

    def list_password_resets(self) -> List[PasswordResetRequest]:
        with _LOCK:
            requests = list(self._password_resets.values())
            requests.sort(key=lambda item: item.created_at, reverse=True)
            return requests

    def reset_password_from_request(self, request_id: str) -> Dict:
        with _LOCK:
            request = self._password_resets.get(request_id)
            if not request:
                return {"ok": False, "error": "密码重置申请不存在"}
            if request.status != "pending" or not request.verified:
                return {"ok": False, "error": "该申请已处理或身份验证未通过"}
            user = self.users.get(request.user_id)
            if not user:
                return {"ok": False, "error": "用户不存在"}
            user.password_hash = _hash_pwd("0000")
            request.status = "completed"
            request.resolved_at = time.time()
            self._push_notification(
                recipient_user_id=user.user_id,
                kind="password_reset",
                payload={
                    "user_id": user.user_id,
                    "initial_password": "0000",
                    "message": "密码已重置为0000",
                },
            )
            self._save()
            return {
                "ok": True,
                "user_id": user.user_id,
                "initial_password": "0000",
            }

    def change_user_kind(self, user_id: str, new_kind: str) -> Dict:
        """Admin repair action. Existing active bindings are cancelled safely."""
        if new_kind not in VALID_KINDS:
            return {"ok": False, "error": f"kind 必须是 {VALID_KINDS} 之一"}
        with _LOCK:
            user = self.users.get(user_id)
            if not user:
                return {"ok": False, "error": "用户不存在"}
            old_kind = user.kind
            cancelled = []
            for binding in self.bindings_by_id.values():
                if binding.status not in ("pending", "accepted"):
                    continue
                if user_id not in (binding.owner_user_id, binding.counterpart_user_id):
                    continue
                binding.status = "cancelled"
                binding.resolved_at = time.time()
                cancelled.append(binding.binding_id)
                other_user_id = (
                    binding.counterpart_user_id
                    if user_id == binding.owner_user_id
                    else binding.owner_user_id
                )
                self._push_notification(
                    recipient_user_id=other_user_id,
                    kind="bind_cancelled",
                    payload={
                        "binding_id": binding.binding_id,
                        "by_user_id": "server_admin",
                        "by_nickname": "服务器管理台",
                        "reason": "对方账户类型已由服务器管理员调整",
                    },
                )
            user.kind = new_kind
            self._save()
            return {
                "ok": True,
                "user_id": user_id,
                "kind": new_kind,
                "old_kind": old_kind,
                "cancelled_bindings": cancelled,
            }

    # ---------------- 家人绑定(双向申请机制) ----------------
    def _add_binding_obj(self, binding: FamilyBinding) -> None:
        with _LOCK:
            self.bindings_by_id[binding.binding_id] = binding
            self.bindings.setdefault(binding.owner_user_id, []).append(binding)
            self._save()

    def add_binding_request(self, owner_user_id: str, counterpart_user_id: str, nickname: str, note: str) -> Dict:
        """发起绑定申请。owner 是发起方,counterpart 是接收方。

        校验:
        - 双方都存在
        - 双方 kind 不同(老人↔家人)
        - 不是自己
        - 没有已存在(active)的绑定
        """
        with _LOCK:
            owner = self.users.get(owner_user_id)
            counterpart = self.users.get(counterpart_user_id)
            if not owner:
                return {"ok": False, "error": "当前用户不存在"}
            if not counterpart:
                return {"ok": False, "error": f"对方账户 {counterpart_user_id} 不存在"}
            if owner.kind == counterpart.kind:
                return {"ok": False, "error": f"只能老人和家人之间绑定({owner.kind} ↔ {counterpart.kind})"}
            if owner_user_id == counterpart_user_id:
                return {"ok": False, "error": "不能绑定自己"}
            # 检查是否已有 active 绑定
            for b in self.bindings_by_id.values():
                if b.status == "accepted":
                    pair = {b.owner_user_id, b.counterpart_user_id}
                    if owner_user_id in pair and counterpart_user_id in pair:
                        return {"ok": False, "error": "已经存在绑定关系"}
                if b.status == "pending":
                    pair = {b.owner_user_id, b.counterpart_user_id}
                    if owner_user_id in pair and counterpart_user_id in pair:
                        return {"ok": False, "error": "双方之间已存在待处理的绑定申请"}

            binding = FamilyBinding(
                binding_id=secrets.token_hex(6),
                owner_user_id=owner_user_id,
                owner_kind=owner.kind,
                counterpart_user_id=counterpart_user_id,
                counterpart_kind=counterpart.kind,
                nickname=nickname or counterpart_user_id,
                note=note or "",
                status="pending",
            )
            self.bindings_by_id[binding.binding_id] = binding
            self.bindings.setdefault(owner_user_id, []).append(binding)
            # 给对方发通知
            self._push_notification(
                recipient_user_id=counterpart_user_id,
                kind="bind_request",
                payload={
                    "binding_id": binding.binding_id,
                    "from_user_id": owner_user_id,
                    "from_kind": owner.kind,
                    "from_nickname": owner.nickname,
                    "note": note or "",
                },
            )
            self._save()
            return {"ok": True, "binding": asdict(binding)}

    def list_bindings(self, user_id: str) -> List[FamilyBinding]:
        """列出用户参与的所有 binding(无论是 owner 还是 counterpart)。"""
        with _LOCK:
            result = []
            for b in self.bindings_by_id.values():
                if b.owner_user_id == user_id or b.counterpart_user_id == user_id:
                    result.append(b)
            return result

    def get_binding(self, binding_id: str) -> Optional[FamilyBinding]:
        return self.bindings_by_id.get(binding_id)

    def resolve_binding(
        self,
        binding_id: str,
        accepted: bool,
        by_user_id: str,
        notification_id: Optional[str] = None,
    ) -> Dict:
        """接收方处理绑定申请:接受或拒绝。"""
        with _LOCK:
            b = self.bindings_by_id.get(binding_id)
            if not b:
                return {"ok": False, "error": "绑定不存在"}
            if by_user_id != b.counterpart_user_id:
                return {"ok": False, "error": "只有申请接收方可以处理此绑定"}
            if b.status != "pending":
                return {"ok": False, "error": f"绑定状态已是 {b.status},不能再次处理"}
            b.status = "accepted" if accepted else "rejected"
            b.resolved_at = time.time()
            # 给发起方发通知
            self._push_notification(
                recipient_user_id=b.owner_user_id,
                kind="bind_accepted" if accepted else "bind_rejected",
                payload={
                    "binding_id": b.binding_id,
                    "counterpart_user_id": b.counterpart_user_id,
                    "counterpart_nickname": self.users.get(b.counterpart_user_id).nickname if self.users.get(b.counterpart_user_id) else b.counterpart_user_id,
                    "accepted": accepted,
                },
            )
            if notification_id and notification_id in self._notifications:
                n = self._notifications[notification_id]
                if n.recipient_user_id == by_user_id:
                    n.read = True
            self._save()
            return {"ok": True, "status": b.status, "binding": asdict(b)}

    def cancel_binding(self, binding_id: str, by_user_id: str) -> Dict:
        """任何一方都可以解除绑定(只要是绑定的当事人)。"""
        with _LOCK:
            b = self.bindings_by_id.get(binding_id)
            if not b:
                return {"ok": False, "error": "绑定不存在"}
            if by_user_id not in (b.owner_user_id, b.counterpart_user_id):
                return {"ok": False, "error": "无权解除此绑定"}
            if b.status != "accepted":
                return {"ok": False, "error": f"当前状态 {b.status},不能解除"}
            # 软删除:标记为 cancelled,通知另一方
            b.status = "cancelled"
            b.resolved_at = time.time()
            other_user_id = b.counterpart_user_id if by_user_id == b.owner_user_id else b.owner_user_id
            self._push_notification(
                recipient_user_id=other_user_id,
                kind="bind_cancelled",
                payload={
                    "binding_id": b.binding_id,
                    "by_user_id": by_user_id,
                    "by_kind": self.users.get(by_user_id).kind if self.users.get(by_user_id) else "",
                },
            )
            self._save()
            return {"ok": True, "status": b.status}

    # ---------------- 检测记录 ----------------
    def add_record(self, rec: DetectionRecord) -> None:
        with _LOCK:
            self.records[rec.record_id] = rec
            self._user_records.setdefault(rec.user_id, []).append(rec.record_id)
            self._pending_messages.setdefault(rec.user_id, [])
            # 给所有 accepted 绑定的家人推 elder_uploaded 通知
            for b in self.list_bindings(rec.user_id):
                if b.status != "accepted":
                    continue
                family_uid = b.family_user_id
                self._push_notification(
                    recipient_user_id=family_uid,
                    kind="elder_uploaded",
                    payload={
                        "record_id": rec.record_id,
                        "elder_user_id": rec.user_id,
                        "elder_nickname": self.users.get(rec.user_id).nickname if self.users.get(rec.user_id) else rec.user_id,
                        "summary": _summarize_title(rec.text),
                        "media_kind": rec.media_kind,
                        "media_url": rec.media_url,
                        "thumbnail_url": rec.thumbnail_url,
                        "risk_level": rec.risk_level,
                    },
                )
            self._save()

    def list_records(self, user_id: str, query: str = "") -> List[DetectionRecord]:
        with _LOCK:
            ids = self._user_records.get(user_id, [])
            recs = [self.records[i] for i in ids if i in self.records]
            recs.sort(key=lambda r: r.created_at, reverse=True)
            if query:
                q = query.lower()
                recs = [r for r in recs if q in (r.text or "").lower() or q in (r.media_name or "").lower()]
            return recs

    def get_record(self, record_id: str) -> Optional[DetectionRecord]:
        return self.records.get(record_id)

    # 只列出与当前家人有 accepted 绑定的老人的记录(数据隔离)
    def pending_for_family(self, family_user_id: str) -> List[Dict]:
        with _LOCK:
            accepted_b = [b for b in self.list_bindings(family_user_id)
                          if b.status == "accepted"]
            if not accepted_b:
                return []
            accepted_elders = {b.elder_user_id for b in accepted_b}
            result = []
            for rec in self.records.values():
                if rec.user_id not in accepted_elders:
                    continue
                fb = rec.family_feedbacks.get(family_user_id)
                if fb:
                    continue  # 已经反馈过
                elder_u = self.users.get(rec.user_id)
                result.append({
                    "record_id": rec.record_id,
                    "media_kind": rec.media_kind,
                    "media_name": rec.media_name,
                    "media_url": rec.media_url,
                    "thumbnail_url": rec.thumbnail_url,
                    "elder_user_id": rec.user_id,
                    "elder_nickname": elder_u.nickname if elder_u else rec.user_id,
                    "text": rec.text,
                    "summary": _summarize_title(rec.text),
                    "is_ad": rec.is_ad,
                    "risk_level": rec.risk_level,
                    "risk_tags": rec.risk_tags,
                    "evidence_spans": rec.evidence_spans,
                    "created_at": rec.created_at,
                })
            result.sort(key=lambda r: r["created_at"], reverse=True)
            return result

    def history_for_family(self, family_user_id: str) -> List[Dict]:
        with _LOCK:
            accepted_b = [b for b in self.list_bindings(family_user_id)
                          if b.status == "accepted"]
            accepted_elders = {b.elder_user_id for b in accepted_b}
            out = []
            for rec in self.records.values():
                if rec.user_id not in accepted_elders:
                    continue
                fb = rec.family_feedbacks.get(family_user_id)
                if not fb:
                    continue
                elder_u = self.users.get(rec.user_id)
                out.append({
                    "record_id": rec.record_id,
                    "media_kind": rec.media_kind,
                    "media_name": rec.media_name,
                    "media_url": rec.media_url,
                    "thumbnail_url": rec.thumbnail_url,
                    "summary": _summarize_title(rec.text),
                    "elder_user_id": rec.user_id,
                    "elder_nickname": elder_u.nickname if elder_u else rec.user_id,
                    "text": rec.text,
                    "is_ad": rec.is_ad,
                    "risk_level": rec.risk_level,
                    "risk_tags": rec.risk_tags,
                    "family_feedback": fb.get("decision"),
                    "family_comment": fb.get("comment"),
                    "family_feedback_at": fb.get("at"),
                    "created_at": rec.created_at,
                })
            out.sort(key=lambda r: r.get("family_feedback_at") or 0, reverse=True)
            return out

    def set_feedback(self, record_id: str, decision: str, comment: str, family_user_id: str) -> Dict:
        with _LOCK:
            r = self.records.get(record_id)
            if not r:
                return {"ok": False, "error": "记录不存在"}
            # 校验:family_user_id 必须和 record 的 elder 有 accepted 绑定
            accepted_b = [b for b in self.list_bindings(family_user_id)
                          if b.status == "accepted"]
            if not any(b.elder_user_id == r.user_id for b in accepted_b):
                return {"ok": False, "error": "你没有权限给这条记录反馈(未与老人建立绑定)"}
            r.family_feedbacks[family_user_id] = {
                "decision": decision,
                "comment": comment,
                "by": family_user_id,
                "at": time.time(),
            }
            r.family_feedback = decision
            r.family_comment = comment
            r.family_feedback_by = family_user_id
            r.family_feedback_at = time.time()
            payload = {
                "record_id": record_id,
                "family_user_id": family_user_id,
                "family_nickname": self.users.get(family_user_id).nickname if self.users.get(family_user_id) else family_user_id,
                "decision": decision,
                "comment": comment,
            }
            existing_notification = None
            for nid in self.notifications.get(r.user_id, []):
                notification = self._notifications.get(nid)
                if (
                    notification
                    and notification.kind == "family_feedback"
                    and notification.payload.get("record_id") == record_id
                    and notification.payload.get("family_user_id") == family_user_id
                ):
                    existing_notification = notification
                    break
            if existing_notification:
                existing_notification.payload = payload
                existing_notification.created_at = time.time()
                existing_notification.read = False
            else:
                self._push_notification(
                    recipient_user_id=r.user_id,
                    kind="family_feedback",
                    payload=payload,
                )
            pending = self._pending_messages.setdefault(r.user_id, [])
            if record_id not in pending:
                pending.append(record_id)
            self._save()
            return {"ok": True, "updated": existing_notification is not None}

    def pop_pending_messages(self, user_id: str) -> List[DetectionRecord]:
        with _LOCK:
            ids = self._pending_messages.get(user_id, [])
            recs = [self.records[i] for i in ids if i in self.records]
            self._pending_messages[user_id] = []
            self._save()
            return recs

    def peek_pending_messages(self, user_id: str) -> List[DetectionRecord]:
        with _LOCK:
            ids = self._pending_messages.get(user_id, [])
            return [self.records[i] for i in ids if i in self.records]

    # ---------------- 通知队列 ----------------
    def _push_notification(self, recipient_user_id: str, kind: str, payload: Dict) -> None:
        nid = secrets.token_hex(8)
        n = Notification(
            notification_id=nid,
            recipient_user_id=recipient_user_id,
            kind=kind,
            payload=payload,
            created_at=time.time(),
            read=False,
        )
        self._notifications[nid] = n
        self.notifications.setdefault(recipient_user_id, []).append(nid)

    def list_notifications(self, user_id: str, unread_only: bool = False) -> List[Notification]:
        with _LOCK:
            ids = self.notifications.get(user_id, [])
            result = [self._notifications[i] for i in ids if i in self._notifications]
            if unread_only:
                result = [n for n in result if not n.read]
            result.sort(key=lambda n: n.created_at, reverse=True)
            return result

    def mark_notification_read(self, user_id: str, notification_id: str) -> bool:
        with _LOCK:
            n = self._notifications.get(notification_id)
            if not n or n.recipient_user_id != user_id:
                return False
            n.read = True
            self._save()
            return True

    def mark_all_notifications_read(self, user_id: str) -> int:
        with _LOCK:
            count = 0
            for nid in self.notifications.get(user_id, []):
                n = self._notifications.get(nid)
                if n and not n.read:
                    n.read = True
                    count += 1
            self._save()
            return count

    def unread_count(self, user_id: str) -> int:
        with _LOCK:
            return sum(1 for nid in self.notifications.get(user_id, [])
                       if nid in self._notifications and not self._notifications[nid].read)

    # ---------------- 管理员视图 ----------------
    def admin_stats(self) -> Dict:
        with _LOCK:
            elder_count = sum(1 for u in self.users.values() if u.kind == KIND_ELDER)
            family_count = sum(1 for u in self.users.values() if u.kind == KIND_FAMILY)
            accepted_bindings = sum(1 for b in self.bindings_by_id.values() if b.status == "accepted")
            pending_bindings = sum(1 for b in self.bindings_by_id.values() if b.status == "pending")
            risk_high = sum(1 for r in self.records.values() if r.risk_level == 2)
            risk_med = sum(1 for r in self.records.values() if r.risk_level == 1)
            risk_low = sum(1 for r in self.records.values() if r.risk_level == 0)
            return {
                "users": {"elder": elder_count, "family": family_count, "total": len(self.users)},
                "bindings": {"accepted": accepted_bindings, "pending": pending_bindings,
                             "cancelled": sum(1 for b in self.bindings_by_id.values() if b.status == "cancelled"),
                             "rejected": sum(1 for b in self.bindings_by_id.values() if b.status == "rejected")},
                "records": {"total": len(self.records), "high_risk": risk_high,
                            "medium_risk": risk_med, "low_risk": risk_low,
                            "no_risk": len(self.records) - risk_high - risk_med - risk_low},
                "notifications_unread": sum(self.unread_count(u) for u in self.users),
                "password_resets": {
                    "pending": sum(1 for request in self._password_resets.values() if request.status == "pending"),
                    "completed": sum(1 for request in self._password_resets.values() if request.status == "completed"),
                },
            }


# 单例
STORE = UserStore()
