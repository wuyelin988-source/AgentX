"""
Agent X - Lingxi-style local memory files.

Keeps a human-editable memory directory with USER.md plus per-conversation
memory notes, while mirroring entries into the existing lightweight RAG index.
"""
from __future__ import annotations

from logger import logger

import hashlib, time
from pathlib import Path
from typing import Any

import config
from services.knowledge_base import get_knowledge_base

import re

# 敏感信息检测模式（禁止存储到记忆）
_SENSITIVE_PATTERNS = [
    # 身份证号 (18位)
    (r'\b\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[0-9Xx]\b', '身份证号'),
    # 银行卡号 (16-19位)
    (r'\b\d{16,19}\b', '银行卡号'),
    # 护照号 (E/G开头+8位数字)
    (r'\b[EG]\d{8}\b', '护照号'),
    # API Key / Secret / Token / Password
    (r'(?:api[_-]?key|apikey|secret[_-]?key|access[_-]?token|refresh[_-]?token|password|passwd|bearer)\s*[:=]\s*\S+', '密钥/密码'),
    # RSA/EC 私钥
    (r'-----BEGIN\s+(?:RSA|EC|DSA|OPENSSH)\s+PRIVATE\s+KEY-----', '私钥'),
    # OpenAI API Key
    (r'sk-[A-Za-z0-9_-]{10,}', 'API Key (sk-开头)'),
    # 手机号 (11位)
    (r'(?<!\d)1[3-9]\d{9}(?!\d)', '手机号'),
    # 邮箱地址
    (r'\b[\w.-]+@[\w.-]+\.\w{2,}\b', '邮箱'),
    # SSH 私钥指纹
    (r'ssh-(?:rsa|ed25519|ecdsa)[\s-]+[A-Za-z0-9+/=]{15,}', 'SSH Key'),
    # OAuth Token (Bearer token)
    (r'Bearer\s+[A-Za-z0-9._-]{20,}', 'Bearer Token'),
    # AWS 凭证
    (r'AKIA[A-Z0-9]{16}', 'AWS Access Key'),
    # 数据库连接串中的密码
    (r'(?:mysql|postgres|mongodb|redis)://[^:]+:[^@]+@', '数据库连接密码'),
]


def _contains_sensitive(text: str) -> list[str]:
    """检测文本是否包含敏感信息，返回命中的类型列表"""
    hits = []
    for pattern, label in _SENSITIVE_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            hits.append(label)
    return hits


DEFAULT_USER_PROFILE = """# 用户画像 - 帮助 Agent X 更懂你

> 编辑此文件，Agent X 会在每次对话中自动读取。填写越详细，回答越贴合。

```yaml
# 基本信息
称呼: ''
部门: ''
职位: ''
公司: ''

# 工作偏好
常用文档类型: []       # 如 docx / xlsx / pptx / pdf
常见任务: []           # 如 写报告 / 数据分析 / 翻译 / 写代码
格式偏好: []           # 如 简洁 / 详细 / 表格化 / 带图表
语言偏好: ''           # zh-CN / en / 混合

# 其他
备注: ''               # 任何希望 Agent X 了解的背景信息
```"""


class MemoryService:
    def __init__(self) -> None:
        self.memory_dir = config.MEMORY_DIR
        self.user_file = self.memory_dir / "USER.md"
        self.ensure()

    def ensure(self) -> None:
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        if not self.user_file.exists():
            self.user_file.write_text(DEFAULT_USER_PROFILE, encoding="utf-8")

    def get_user_profile(self) -> str:
        self.ensure()
        return self.user_file.read_text(encoding="utf-8")

    def is_profile_configured(self) -> bool:
        """检查用户是否已填写画像（非默认空模板）"""
        profile = self.get_user_profile()
        # 检查是否只有空占位符
        filled_fields = [line for line in profile.split("\n")
                         if ":" in line and line.split(":")[1].strip().strip("'").strip('"')]
        return len(filled_fields) >= 2

    def extract_profile_keywords(self, text: str) -> dict:
        """从对话文本中提取可能的用户画像关键词（职位、部门、偏好等）"""
        import re
        keywords = {}

        # 职位模式
        job_patterns = [
            r"我是\s*([^\s,，。]+?(?:工程师|经理|主管|总监|主任|设计师|分析师|开发|运营|编辑|实习生))",
            r"我的职位是\s*([^\s,，。]+)",
            r"(?:职位|岗位|Title)[：:]\s*([^\s,，。]+)",
        ]
        for pat in job_patterns:
            m = re.search(pat, text)
            if m:
                keywords.setdefault("职位", []).append(m.group(1).strip())

        # 部门模式
        dept_patterns = [
            r"我在\s*(?:公司|单位)?的?\s*([^\s,，。]+?(?:部|处|室|中心|组|团队))",
            r"我的部门是\s*([^\s,，。]+)",
        ]
        for pat in dept_patterns:
            m = re.search(pat, text)
            if m:
                keywords.setdefault("部门", []).append(m.group(1).strip())

        # 技术偏好
        tech_patterns = [
            r"(?:常用|喜欢|偏好|习惯)\s*(?:用|使用|开发)?\s*([^\s,，。]+?(?:Python|JavaScript|TypeScript|Java|Go|Rust|React|Vue|Angular))",
        ]
        for pat in tech_patterns:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                keywords.setdefault("技术偏好", []).append(m.group(1).strip())

        return keywords

    def save_user_profile(self, keywords: dict) -> bool:
        """增量更新用户画像（仅更新非空的新字段）"""
        if not keywords:
            return False
        current = self.get_user_profile()
        updated = current
        changed = False
        for key, values in keywords.items():
            if not values:
                continue
            value = values[0] if isinstance(values, list) else str(values)
            # 查找 yaml 中是否已有该字段
            import re
            pattern = r"(" + re.escape(key) + r")[\uFF1A:]\s*[\'\"]?[^\'\"\n]*[\'\"]?"
            m = re.search(pattern, updated)
            if m:
                old_line = m.group(0)
                if old_line.split("：")[1].strip().strip("'"").strip(""") in ["", "'\'\'"]:
                    new_line = f"{key}: {value}"
                    updated = updated.replace(old_line, new_line)
                    changed = True
            else:
                # 追加到备注
                updated = updated.replace("备注: ''", f"备注: '{value}'")
                changed = True
        if changed:
            self.update_user_profile(updated)
        return changed

    def update_user_profile(self, content: str) -> str:
        hits = _contains_sensitive(content)
        if hits:
            logger.warning(f"[Memory] 拒绝更新 USER.md：检测到敏感信息 {hits}")
            return str(self.user_file)
        self.ensure()
        self.user_file.write_text(content.rstrip() + "\n", encoding="utf-8")
        kb = get_knowledge_base(str(config.AGENT_DIR))
        kb.add_document("memory/USER.md", content, {"kind": "user_profile"})
        return str(self.user_file)

    def save_conversation_memory(self, conv_id: str, user_input: str, assistant_reply: str) -> str:
        # 安全过滤：检测敏感信息
        combined = user_input + " " + assistant_reply
        hits = _contains_sensitive(combined)
        if hits:
            logger.warning(f"[Memory] 拒绝存储：检测到敏感信息 {hits}")
            return ""
        self.ensure()
        safe_conv = conv_id or "default"
        key = hashlib.md5((safe_conv + user_input + str(time.time())).encode("utf-8")).hexdigest()[:12]
        rel_path = Path("conversations") / safe_conv / f"{key}.md"
        file_path = self.memory_dir / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        content = (
            "# 对话记忆\n\n"
            f"## 用户\n{user_input[:1000].strip()}\n\n"
            f"## 助手\n{assistant_reply[:1000].strip()}\n"
        )
        file_path.write_text(content, encoding="utf-8")
        kb = get_knowledge_base(str(config.AGENT_DIR))
        kb.add_document(f"memory/{rel_path.as_posix()}", content, {"kind": "conversation", "conversation_id": safe_conv})
        return str(file_path)

    def list_memory_files(self) -> list[dict[str, Any]]:
        self.ensure()
        files: list[dict[str, Any]] = []
        for path in sorted(self.memory_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(self.memory_dir).as_posix()
            files.append({
                "path": rel,
                "size": path.stat().st_size,
                "mtime": path.stat().st_mtime,
                "is_user_profile": rel == "USER.md",
            })
        return files

    def read_memory_file(self, rel_path: str) -> dict[str, Any]:
        self.ensure()
        path = (self.memory_dir / rel_path).resolve()
        root = self.memory_dir.resolve()
        if path == root or not str(path).startswith(str(root)):
            raise ValueError("记忆文件路径非法")
        if not path.is_file():
            raise FileNotFoundError("记忆文件不存在")
        return {
            "path": path.relative_to(root).as_posix(),
            "content": path.read_text(encoding="utf-8"),
            "size": path.stat().st_size,
            "mtime": path.stat().st_mtime,
        }

    def delete_memory_file(self, rel_path: str) -> bool:
        self.ensure()
        path = (self.memory_dir / rel_path).resolve()
        root = self.memory_dir.resolve()
        if path == root or not str(path).startswith(str(root)):
            raise ValueError("记忆文件路径非法")
        if path.name == "USER.md":
            raise ValueError("USER.md 不能删除，只能编辑")
        if not path.is_file():
            return False
        rel = path.relative_to(root).as_posix()
        path.unlink()
        kb = get_knowledge_base(str(config.AGENT_DIR))
        kb.remove_document(f"memory/{rel}")
        for parent in path.parents:
            if parent == root:
                break
            try:
                parent.rmdir()
            except OSError:
                break
        return True

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        kb = get_knowledge_base(str(config.AGENT_DIR))
        return kb.search(query, top_k=top_k)

    def build_context(self, query: str, top_k: int = 5) -> str:
        profile = self.get_user_profile().strip()
        results = self.search(query, top_k=top_k)
        parts = []
        if profile:
            parts.append("【用户画像 USER.md】\n" + profile[:1200])
        if results:
            lines = []
            for result in results:
                source = result.get("file", "memory")
                chunk = result.get("chunk", "")
                lines.append(f"- 来源: {source}\n{chunk[:500]}")
            parts.append("【相关记忆召回】\n" + "\n\n".join(lines))
        return "\n\n".join(parts)

    def remove_conversation(self, conv_id: str) -> int:
        safe_conv = conv_id or "default"
        removed = 0
        conv_dir = self.memory_dir / "conversations" / safe_conv
        if conv_dir.exists():
            for path in conv_dir.rglob("*"):
                if path.is_file():
                    path.unlink()
                    removed += 1
            try:
                conv_dir.rmdir()
            except OSError:
                pass
        kb = get_knowledge_base(str(config.AGENT_DIR))
        removed += kb.remove_by_conversation(safe_conv)
        return removed


    def save_skill_memory(self, skill_name: str, content: str) -> str:
        """保存技能级别的记忆（技能间知识共享）"""
        hits = _contains_sensitive(content)
        if hits:
            logger.warning(f"[Memory] 拒绝保存技能记忆：检测到敏感信息 {hits}")
            return ""
        self.ensure()
        safe_name = skill_name.replace("/", "_").replace("\\", "_")
        rel_path = Path("skills") / f"{safe_name}.md"
        file_path = self.memory_dir / rel_path
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content.rstrip() + "\n", encoding="utf-8")
        kb = get_knowledge_base(str(config.AGENT_DIR))
        kb.add_document(f"memory/{rel_path.as_posix()}", content, {"kind": "skill", "skill_name": safe_name})
        return str(file_path)

    def get_skill_memory(self, skill_name: str) -> str:
        """读取技能记忆"""
        self.ensure()
        safe_name = skill_name.replace("/", "_").replace("\\", "_")
        rel_path = Path("skills") / f"{safe_name}.md"
        file_path = self.memory_dir / rel_path
        if file_path.exists():
            return file_path.read_text(encoding="utf-8")
        return ""

    def list_skill_memories(self) -> list[dict[str, Any]]:
        """列出所有技能记忆"""
        self.ensure()
        skills_dir = self.memory_dir / "skills"
        result = []
        if skills_dir.exists():
            for path in sorted(skills_dir.glob("*.md")):
                result.append({
                    "name": path.stem,
                    "path": path.relative_to(self.memory_dir).as_posix(),
                    "size": path.stat().st_size,
                    "mtime": path.stat().st_mtime,
                })
        return result

    def delete_skill_memory(self, skill_name: str) -> bool:
        """删除技能记忆"""
        self.ensure()
        safe_name = skill_name.replace("/", "_").replace("\\", "_")
        rel_path = Path("skills") / f"{safe_name}.md"
        file_path = self.memory_dir / rel_path
        if not file_path.exists():
            return False
        file_path.unlink()
        kb = get_knowledge_base(str(config.AGENT_DIR))
        kb.remove_document(f"memory/{rel_path.as_posix()}")
        return True


_memory_service: MemoryService | None = None


def get_memory_service() -> MemoryService:
    global _memory_service
    if _memory_service is None:
        _memory_service = MemoryService()
    return _memory_service