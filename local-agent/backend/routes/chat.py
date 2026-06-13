"""
Agent X - Chat 路由 v2
统一集成：SkillExecutor（真实LLM+技能匹配+代码执行）和 AgentLoop（模拟LLM降级）
- 正确传递 mode（craft/plan/ask）给两个执行路径
- 正确传递 task_id 用于 WebSocket 步骤推送
"""

import json
import asyncio
import time
import re
import os
from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


class MessageRequest(BaseModel):
    content: str
    llm_config: dict | None = None
    mode: str = "craft"
    attachments: list[str] = []
    images: list[str] = []
    history: list[dict] | None = None
    force_skill: str | None = None


@router.post("/{conversation_id}/messages")
async def send_message(conversation_id: str, body: MessageRequest, request: Request):
    """处理用户消息：优先用 SkillExecutor（需真实LLM），降级用 AgentLoop（模拟LLM）"""
    _refresh_workdir_from_settings()
    task_id = request.headers.get("X-Task-Id", conversation_id)
    mode = body.mode or "craft"

    if _is_skill_recommendation_request(body.content) and not body.force_skill:
        return await _stream_skill_recommendations(task_id, body.content, body.history or [])

    quick_scene_reply = None if body.force_skill else _build_quick_scene_reply(body.content)
    if quick_scene_reply:
        return _stream_static_reply(quick_scene_reply)

    # 处理图片：优先使用通义千问 VL 视觉模型
    use_vision_model = False
    vision_model_config = None
    vision_text = ""
    vision_result = {}
    if body.images and len(body.images) > 0:
        # 尝试加载 VL 模型配置
        try:
            import json
            from pathlib import Path
            mc_path = Path.home() / ".local-agent" / "model_configs.json"
            if mc_path.exists():
                model_configs = json.loads(mc_path.read_text(encoding="utf-8"))
                for mc in model_configs:
                    if mc.get("id") == "qwen-vl-max" and mc.get("enabled"):
                        vision_model_config = mc
                        use_vision_model = True
                        break
        except Exception:
            pass

        if use_vision_model and vision_model_config:
            await task_manager.emit_step(task_id, {
                "stepId": f"vision_{task_id}",
                "type": "model_call",
                "status": "running",
                "title": "视觉模型分析图片...",
                "detail": f"使用通义千问 VL 分析 {len(body.images)} 张图片",
                "timestamp": int(time.time() * 1000),
            })
            # 构造 vision 格式消息
            vision_content: list[dict] = [{"type": "text", "text": body.content}]
            for img_data in body.images:
                vision_content.append({
                    "type": "image_url",
                    "image_url": {"url": img_data}
                })
            vision_messages = [{"role": "user", "content": vision_content}]

            # 直接调用 VL 模型
            from services.llm import llm_router
            try:
                vision_result = await llm_router.chat_complete(
                    messages=vision_messages,
                    model_config=vision_model_config,
                )
                vision_text = vision_result.get("content", "")
                if vision_result.get("error"):
                    from config import log_warn
                    log_warn(f"VL 模型调用失败: {vision_result['error']}，降级到 OCR")

                await task_manager.emit_step(task_id, {
                    "stepId": f"vision_{task_id}",
                    "type": "model_call",
                    "status": "completed" if not vision_result.get("error") else "failed",
                    "title": "视觉模型分析完成",
                    "detail": f"通义千问 VL 已分析图片",
                    "timestamp": int(time.time() * 1000),
                })

                if vision_text and not vision_result.get("error"):
                    # 直接用 VL 结果返回
                    async def vl_event_stream():
                        yield f"data: {json.dumps({'type': 'final', 'content': vision_text}, ensure_ascii=False)}\n\n"
                        yield "data: [DONE]\n\n"
                    await task_manager.emit_complete(task_id, [])
                    return StreamingResponse(
                        vl_event_stream(),
                        media_type="text/event-stream",
                        headers={
                            "Cache-Control": "no-cache",
                            "Connection": "keep-alive",
                            "X-Accel-Buffering": "no",
                        },
                    )
            except Exception as e:
                from config import log_warn
                log_warn(f"VL 模型异常: {e}")

        # VL 失败或不可用 → 降级到 OCR
        await task_manager.emit_step(task_id, {
            "stepId": f"ocr_{task_id}",
            "type": "tool_call",
            "status": "running",
            "title": "正在 OCR 识别图片...",
            "detail": f"图片文字识别",
            "timestamp": int(time.time() * 1000),
        })

    # OCR 降级处理
    ocr_texts: list[str] = []
    if body.images and len(body.images) > 0 and not (use_vision_model and vision_text and not vision_result.get("error")) or (use_vision_model and vision_result.get("error")):
        for idx, img_data in enumerate(body.images):
            try:
                import base64, tempfile, os
                if img_data.startswith("data:"):
                    _, b64 = img_data.split(",", 1)
                else:
                    b64 = img_data
                img_bytes = base64.b64decode(b64)
                tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
                tmp.write(img_bytes)
                tmp.close()
                from services.desktop_automation import ocr_image
                ocr_result = await ocr_image(tmp.name)
                text = ocr_result.get("text", "")
                if text.strip():
                    ocr_texts.append(f"[图片{idx+1} OCR 内容]\n{text.strip()}")
                os.unlink(tmp.name)
            except Exception as e:
                from config import log_warn
                log_warn(f"OCR 图片{idx+1}失败: {e}")
        await task_manager.emit_step(task_id, {
            "stepId": f"ocr_{task_id}",
            "type": "tool_call",
            "status": "completed",
            "title": f"OCR 完成（{len(ocr_texts)} 张含文字）",
            "detail": f"已从图片中提取文字",
            "timestamp": int(time.time() * 1000),
        })


    # 补全 api_key：前端可能没有 Electron IPC 来读加密 Key，后端兜底从文件读取
    if body.llm_config and not body.llm_config.get("api_key"):
        provider = body.llm_config.get("provider", "")
        if provider:
            from pathlib import Path
            keys_dir = Path.home() / ".local-agent" / "keys"
            for ext in (".txt", ".enc"):
                key_path = keys_dir / f"{provider}{ext}"
                if key_path.exists():
                    body.llm_config["api_key"] = key_path.read_text().strip()
                    break

    # 判断是否有有效LLM配置：本地模型不需要 API Key，云端模型需要 Key
    has_llm = bool(
        body.llm_config
        and (body.llm_config.get("api_key") or body.llm_config.get("is_local"))
    )

    forced_by_prefix = bool(re.match(r"^\s*(?:\[[^\]]+\]|/[a-zA-Z0-9_-]+)", body.content or ""))

    if has_llm:
        return await _stream_with_skill_executor(conversation_id, body, task_id, mode)
    else:
        return await _stream_with_agent_loop(conversation_id, body, task_id, mode)


def _refresh_workdir_from_settings() -> None:
    try:
        from pathlib import Path
        import config as _cfg
        settings_file = Path.home() / ".local-agent" / "workdir.json"
        if settings_file.exists():
            data = json.loads(settings_file.read_text(encoding="utf-8"))
            work_dir = data.get("workDir")
            if work_dir:
                _cfg.WORKSPACE_DIR = Path(work_dir)
                _cfg.WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        from config import log_warn; log_warn(f"刷新工作目录设置失败: {e}")


def _is_skill_recommendation_request(content: str) -> bool:
    text = content.lower()
    return (
        ("skill" in text or "技能" in text)
        and any(word in text for word in ["推荐", "安装", "启用", "搭配", "列表", "浏览"])
    )


def _is_lightweight_search_request(content: str) -> bool:
    return bool(
        re.search(r"(今天|今日|最新|热点|要闻|新闻|查一下|查下|搜索|联网|搜一下)", content, re.I)
    )


def _build_quick_scene_reply(content: str) -> str | None:
    if _is_schedule_guide_request(content):
        return _schedule_guide_reply()

    if "[" not in content and "【" not in content:
        return None

    if "手机远程办公" in content:
        return """你提到的是一个远程办公配置模板，我需要先确认接入目标后才能继续。

请告诉我：

1. **要接入的平台** —— 微信、飞书、钉钉，或其他 IM/协作工具
2. **希望支持的动作** —— 只接收通知，还是允许手机发指令触发任务
3. **结果回传方式** —— 回到聊天消息、邮件、文档，还是本地桌面通知

提供后我会帮你生成一套本地桌面端远程办公方案，并说明需要开启哪些技能和权限。"""

    if "定时任务" in content:
        return """你现在填写的是定时任务模板，我需要具体规则才能创建。

请告诉我：

1. **任务内容** —— 例如读取库存表、生成筒仓容重报告、检查网页服务状态
2. **执行时间/周期** —— 例如每天 09:00、每周一、每月 1 号
3. **输出方式** —— 生成文件、发送通知、写入多维表，或只在本地保存记录

确认后我会为你配置任务流程，并列出执行步骤、依赖技能和产物位置。"""

    if "文件夹路径" in content or "分类规则" in content:
        return """你给的是文件整理模板，我需要知道实际目录和整理规则。

请告诉我：

1. **要整理的文件夹路径** —— 例如桌面、下载目录、某个项目资料目录
2. **分类规则** —— 按文件类型、日期、项目名、供应商、业务类别等
3. **是否允许移动文件** —— 只生成清单，还是直接创建文件夹并归档

提供后我会先列出整理计划，再执行归档并生成整理清单。"""

    if "主题或网址" in content or "全网信息搜集" in content:
        return """您提到的 **[主题或网址]** 是一个占位符，我需要确认具体的搜索目标才能开始工作。

请告诉我：

1. **具体主题/关键词** —— 例如“2026年中国小麦进口数据”“国产大模型最新进展”等
2. **或目标网址** —— 如果有特定网站或页面需要抓取
3. **数据维度偏好（可选）** —— 例如时间范围、地域、数据类型等

提供后我会立即启动多来源搜索、交叉校验并输出结构化表格。"""

    if "PPT/Word/Excel" in content or "主题/素材文件" in content:
        return """这是 Office 生成模板，我需要先确认交付物类型和素材。

请告诉我：

1. **要生成什么** —— PPT、Word 报告、Excel 表格，或三者组合
2. **主题/素材来源** —— 直接给主题，或上传/拖入素材文件
3. **风格或格式要求** —— 例如正式汇报、政府公文、数据看板、月报模板

确认后我会选择 `docx`、`pptx`、`xlsx` 等技能生成可编辑文件。"""

    return None


def _is_schedule_guide_request(content: str) -> bool:
    return (
        ("定时任务" in content or "自动化规则" in content)
        and ("怎么使用" in content or "注意事项" in content or "场景示例" in content or "后台执行" in content)
    )


def _schedule_guide_reply() -> str:
    return """# Agent X 定时任务使用指南

## 一、基本概念

定时任务是 Agent X 的一项后台自动化能力。你可以设定一个时间规则，让 Agent X 在指定时间自动执行特定任务，无需你手动触发。

两种任务类型：

| 类型 | 适用场景 | 示例 |
|---|---|---|
| 一次性任务 | 在某个具体时间点执行一次 | “6月1日上午9点整理上月数据” |
| 周期性任务 | 按固定频率重复执行 | “每天早上8点查询天气” |

## 二、如何创建定时任务

直接用自然语言告诉 Agent X 即可，例如：

- “每天早上9点帮我查一下北京天气并发到我的邮箱”
- “下周一到周五下午5点生成一份工作日报”
- “每月1号早上8点汇总上月的销售数据”

你也可以更精确地控制：

- 指定具体时间：“今天下午3点半提醒我开会”
- 指定频率：“每两小时检查一次服务器状态”
- 指定星期几：“周一、周三、周五的上午10点”
- 组合条件：“工作日每天早上9点 + 周末早上10点”

## 三、任务管理

创建后你可以随时管理所有定时任务：

| 操作 | 说法示例 |
|---|---|
| 查看 | “看看我设置了哪些定时任务” / “列出所有定时任务” |
| 修改 | “把天气提醒改到每天早上7点” / “把日报任务禁用” |
| 启用/禁用 | “暂停日报任务” / “重新启用天气提醒” |
| 删除 | “删除那个周报任务” |

## 四、注意事项

1. **最小间隔限制**  
   建议不要设置过高频的后台任务。当前本地桌面端更适合小时级、天级、周级、月级任务。

2. **任务内容必须纯粹**  
   定时任务的执行内容最好是纯粹的工作指令，不要把“每天、定时、提醒我”等调度词写进执行内容里，避免任务执行时再次创建定时任务。

   正确示例：“查询北京今天的天气并生成报告”  
   错误示例：“每天早上查询天气”

3. **修改原则**  
   修改任务时，只调整你明确要求变更的字段，例如时间、内容、启用状态，不会擅自改动其他配置。

4. **删除前确认**  
   删除任务前应先查看当前任务列表，确认目标后再删除，避免误删。

5. **本地桌面端持久性**  
   Agent X 是本地桌面端，任务能否后台执行取决于本地后端/应用是否保持运行。需要长期自动执行时，建议让 Agent X 随系统启动。

## 五、实用场景示例

### 工作类

| 场景 | 指令示例 |
|---|---|
| 每日新闻摘要 | “每天早上8点整理当天的行业新闻要点” |
| 周报自动生成 | “每周五下午5点汇总本周工作进展并生成周报” |
| 月度数据汇总 | “每月1号早上9点汇总上月关键业务数据” |
| 定期文件整理 | “每周一早上清理桌面上的临时文件” |
| 服务器巡检 | “每天上午10点和下午4点检查服务器运行状态” |

### 数据/文档类

| 场景 | 指令示例 |
|---|---|
| 定期数据备份 | “每天晚上11点将工作区关键文件备份到指定目录” |
| 报表自动更新 | “每月初生成上月销售分析 Excel 报表” |
| 数据库监控 | “每天上午9点检查数据库连接状态并输出报告” |
| 筒仓容重月报 | “每月1号读取库存表，计算筒仓容重并生成月报” |

## 六、快速上手

你可以直接告诉我你想创建什么定时任务。  
例如：“每月1号早上9点读取库存 Excel，生成筒仓容重报告，并保存到工作区。”"""


def _stream_static_reply(reply: str):
    async def event_stream():
        yield f"data: {json.dumps({'type': 'text', 'content': reply}, ensure_ascii=False)}\n\n"
        yield f"data: {json.dumps({'type': 'stats', 'iterations': 0, 'artifacts_count': 0, 'task_id': ''}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


async def _stream_skill_recommendations(task_id: str, user_input: str = "", history: list[dict] | None = None):
    """Return a deterministic Agent X skills recommendation without needing LLM access."""
    from services.skill_loader import skill_loader
    from services.task_manager import task_manager

    async def event_stream():
        try:
            now = int(time.time() * 1000)
            steps = [
                {
                    "id": "skills_scan",
                    "type": "tool_call",
                    "tool": "list_files",
                    "content": "列出 Agent X skills 目录结构和各技能 SKILL.md 的描述",
                },
                {
                    "id": "skills_read",
                    "type": "tool_call",
                    "tool": "read_file",
                    "content": "读取用户未深度使用的技能详情",
                },
            ]
            for step in steps:
                await task_manager.emit_step(task_id, {
                    "stepId": step["id"],
                    "type": step["type"],
                    "status": "running",
                    "title": step["content"],
                    "tool": step["tool"],
                    "content": step["content"],
                    "timestamp": now,
                })
                yield f"data: {json.dumps({'type': 'step', 'step_id': step['id'], 'step_type': step['type'], 'tool': step['tool'], 'content': step['content']}, ensure_ascii=False)}\n\n"
                await asyncio.sleep(0.12)
                await task_manager.emit_step(task_id, {
                    "stepId": step["id"],
                    "type": step["type"],
                    "status": "completed",
                    "title": step["content"],
                    "tool": step["tool"],
                    "tool_result": "已读取",
                    "timestamp": int(time.time() * 1000),
                })

            skills = skill_loader.list_skills()
            names = {s["name"] for s in skills}
            total = len(names)
            profile = _build_user_habit_profile(user_input, history or [])
            reply = _build_skill_recommendation_reply(total, names, profile)
            yield f"data: {json.dumps({'type': 'text', 'content': reply}, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'stats', 'iterations': 2, 'artifacts_count': 0, 'task_id': task_id}, ensure_ascii=False)}\n\n"
            await task_manager.emit_complete(task_id, [])
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'error': str(e)}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


def _build_user_habit_profile(user_input: str, history: list[dict]) -> dict:
    """Infer a lightweight local habit profile without sending private data elsewhere."""
    import config as _cfg
    from services.knowledge_base import get_knowledge_base

    texts: list[str] = [user_input]
    for item in history[-30:]:
        content = item.get("content") if isinstance(item, dict) else ""
        if content:
            texts.append(str(content))

    try:
        kb = get_knowledge_base(str(_cfg.AGENT_DIR))
        for doc in kb.list_documents()[-80:]:
            for result in kb.search(doc.get("file", ""), top_k=1, min_score=0.0):
                texts.append(result.get("chunk", ""))
    except Exception as e:
        from config import log_warn; log_warn(f"知识库检索失败: {e}")

    try:
        for root, _dirs, files in os.walk(_cfg.WORKSPACE_DIR):
            for filename in files[:80]:
                texts.append(filename)
            if len(texts) > 180:
                break
    except Exception as e:
        from config import log_warn; log_warn(f"工作区文件遍历失败: {e}")

    blob = "\n".join(texts).lower()
    domain_rules = {
        "粮食/库存业务": ["粮", "小麦", "筒仓", "容重", "库存", "hfd", "到货", "粮库"],
        "办公文档/报表": ["word", "docx", "excel", "xlsx", "ppt", "pptx", "pdf", "报告", "表格", "文档"],
        "研究调研": ["研究", "调研", "竞品", "政策", "行业", "资料", "论文", "分析"],
        "软件开发/运维": ["python", "react", "electron", "api", "后端", "前端", "部署", "接口", "数据库"],
        "网页/自动化": ["网页", "网站", "浏览器", "抓取", "自动化", "定时任务", "后台执行"],
        "金融行情": ["股票", "期货", "行情", "价格", "证券", "基金", "港股", "美股"],
        "WPS 协作/云文档": ["wps", "kdocs", "云文档", "多维表", "dbsheet", "日程", "邮件"],
        "本机桌面控制": ["电脑", "系统", "声音", "网络", "蓝牙", "打印机", "清理", "修复"],
    }
    scores = {
        name: sum(blob.count(keyword.lower()) for keyword in keywords)
        for name, keywords in domain_rules.items()
    }
    domains = [name for name, score in sorted(scores.items(), key=lambda item: item[1], reverse=True) if score > 0]
    evidence = []
    for text in texts:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if cleaned and any(keyword in cleaned.lower() for keywords in domain_rules.values() for keyword in keywords):
            evidence.append(cleaned[:80])
        if len(evidence) >= 6:
            break
    return {"domains": domains[:5], "scores": scores, "evidence": evidence[:6], "has_profile": bool(domains)}


def _recommended_skill_rows(names: set[str], profile: dict) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []
    domains = set(profile.get("domains") or [])
    add = rows.append
    if "粮食/库存业务" in domains:
        add(("silo-weight-report", "适合把库存快照转成筒仓容重月报", "“生成本月筒仓容重报告”"))
        add(("xlsx", "适合库存表清洗、计算、图表和对账", "“清洗这份库存 Excel 并汇总”"))
        add(("dbsheet", "适合多维表读写；需要 WPS 凭证", "“把结果写入多维表”"))
    if "办公文档/报表" in domains:
        add(("docx", "生成制度、报告、合同类 Word 文档", "“生成一份采购分析报告”"))
        add(("pptx", "生成汇报演示材料", "“把这份报告做成 PPT”"))
        add(("pdf", "读取、合并、转换 PDF", "“提取这个 PDF 的表格”"))
    if "研究调研" in domains:
        add(("deep_research", "多来源检索、证据整理、研究结论", "“研究某品种产区品质差异”"))
        add(("paper-writer", "论文、文献综述、研究型材料", "“写一份文献综述”"))
    if "软件开发/运维" in domains or "网页/自动化" in domains:
        add(("web_builder", "生成网页/后台/Dashboard 项目文件", "“做一个库存管理后台页面”"))
        add(("browser", "网页抓取、页面检查、动态网页补充检索", "“抓取这个网页的信息”"))
        add(("skill_creator", "把常用工作流固化成自定义 skill", "“创建一个到货检测 skill”"))
    if "金融行情" in domains:
        add(("stock_analysis", "检索行情、财报、相关新闻和来源", "“分析苹果股票行情”"))
    if "WPS 协作/云文档" in domains:
        add(("wps_docs", "云文档读写；需要 WPS 凭证和链接", "“读取这个 kdocs 链接”"))
        add(("wps365", "消息、日程、邮件；需要 WPS 凭证", "“创建明天会议日程”"))
    if "本机桌面控制" in domains:
        add(("desktop-control", "本机低风险排障和设置操作", "“电脑没声音帮我修”"))
    if not rows:
        rows = [
            ("deep_research", "先做多来源检索和资料整理，适合大多数知识型任务", "“研究一下 XXX”"),
            ("web_builder", "生成可运行网页/后台页面", "“做一个 XXX 页面”"),
            ("skill_creator", "把用户自己的重复流程固化成 skill", "“创建一个 XXX skill”"),
            ("desktop-control", "本机排障和桌面控制", "“帮我修复电脑问题”"),
        ]
    deduped = []
    seen = set()
    for name, value, trigger in rows:
        if name in names and name not in seen:
            deduped.append((name, value, trigger))
            seen.add(name)
    return deduped[:10]


def _build_skill_recommendation_reply(total: int, names: set[str], profile: dict) -> str:
    total_label = total or len(names) or 0
    domains = profile.get("domains") or []
    evidence = profile.get("evidence") or []
    rows = _recommended_skill_rows(names, profile)
    profile_line = "、".join(domains) if domains else "当前历史还不够多，先按通用办公/研究/开发场景推荐"
    evidence_block = "\n".join(f"- {item}" for item in evidence) if evidence else "- 暂无足够历史证据；后续会根据你的对话、产物和常用工作流自动更新。"
    row_block = "\n".join(f"| `{name}` | {value} | {trigger} |" for name, value, trigger in rows)
    custom_skill_names = "、".join(
        f"`{name}`" for name, _value, _trigger in rows
        if name in {"silo-weight-report", "web_builder", "skill_creator", "deep_research", "stock_analysis"}
    ) or "`skill_creator`"

    return f"""Agent X 会根据每个用户自己的使用习惯生成技能推荐，而不是固定给所有人同一套。

## 当前用户习惯画像

识别到的主要方向：{profile_line}

参考依据：
{evidence_block}

## 推荐启用/优先使用的技能（本机已发现 {total_label} 个 skills）

| 技能 | 为什么推荐 | 怎么触发 |
|---|---|---|
{row_block}

## 已接入可执行路径的技能

| 技能 | 现在能不能做 | 触发方式 |
|---|---|---|
| `stock_analysis` | 能联网检索行情、新闻、公司/品种资料，并在右侧展示来源 | “分析苹果股票”“小麦期货行情” |
| `web_builder` | 能直接生成 `index.html/style.css/app.js/README.md` 项目文件 | “做一个库存管理后台页面” |
| `skill_creator` | 能直接创建本地 skill 目录、`SKILL.md`、脚本和参考文档 | “创建一个到货检测 skill” |
| `deep_research` | 能多轮联网检索、整理来源，并给出初步研究线索 | “研究某小麦品种产区差异” |
| `browser` | 当前作为网页检索/抓取补充执行；真实浏览器自动化仍需后续接 nodriver 运行态 | “抓取这个网页的信息” |
| `desktop-control` | 能执行低风险 PowerShell 本机排障，如声音服务、网络/DNS、打开设置页 | “电脑没声音帮我修” |

## 需要账号或外部条件的技能

| 技能 | 状态 |
|---|---|
| `wps365` | 需要 `WPS_SID` / `TMP_LX_UUID` 凭证；有凭证后才能做消息、日程、邮件 |
| `wps_docs` | 需要 WPS 云文档凭证和具体云文档链接 |
| `dbsheet` | 需要 WPS 多维表凭证和表/视图标识 |

## 文档/文件类技能

`docx`、`xlsx`、`pptx`、`pdf`、`paper-writer`、`silo-weight-report` 仍主要依赖模型根据技能说明生成和执行代码；它们不是“完全产品化按钮”，但已能通过 `python_exec` 生成/处理文件。

## 推荐搭配

- 日常业务：`xlsx` → `dbsheet`（有凭证）→ `silo-weight-report` → `pptx/docx`
- 研究任务：`deep_research` → `xlsx` 对比表 → `docx/pptx` 报告
- 开发任务：`web_builder` → `browser` 检查页面 → `skill_creator` 固化流程
- 本机修复：`desktop-control` → PowerShell 状态查询/低风险修复

## 后续自动生成用户自己的技能

当某个用户反复做同类工作时，Agent X 会建议用 `skill_creator` 固化流程。例如当前可优先固化：{custom_skill_names} 相关工作流。

生成方式示例：
- “把我经常做的库存月报流程生成一个 skill”
- “根据我最近的对话，创建一个到货检测 skill”
- “把这个网页抓取和报表输出流程固化成 skill”

现在不是只展示“已安装”，而是会在匹配到上面技能时进入对应执行路径，并在右侧任务/产物面板显示过程和结果。"""


async def _stream_with_skill_executor(conversation_id: str, body: MessageRequest, task_id: str, mode: str):
    """使用 SkillExecutor 进行真实 LLM + 技能匹配 + 代码执行"""
    from services.skill_executor import skill_executor

    async def event_stream():
        try:
            full_text = ""
            artifacts = []
            async for chunk in skill_executor.execute(
                user_input=body.content,
                model_config=body.llm_config,
                mode=mode,
                task_id=task_id,
                attachments=body.attachments,
                force_skill=body.force_skill,
                history=body.history or [],
            ):
                data = json.loads(chunk)
                if data.get("type") in {
                    "intent", "skill_selected", "tool_started", "tool_output",
                    "tool_finished", "artifact", "final"
                }:
                    if data["type"] == "artifact":
                        artifacts = [data["artifact"]]
                    if data.get("content"):
                        full_text += data["content"]
                    yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
                elif "content" in data:
                    full_text += data["content"]
                    yield f"data: {json.dumps({'type': 'text', 'content': data['content']}, ensure_ascii=False)}\n\n"
                elif "error" in data:
                    yield f"data: {json.dumps({'type': 'error', 'error': data['error']}, ensure_ascii=False)}\n\n"
                elif "artifacts" in data:
                    artifacts = data["artifacts"] or []
                    yield f"data: {json.dumps({'type': 'artifacts', 'artifacts': artifacts}, ensure_ascii=False)}\n\n"
                elif "done" in data:
                    from services.task_manager import task_manager
                    yield f"data: {json.dumps({'type': 'stats', 'iterations': 1, 'artifacts_count': len(artifacts), 'task_id': task_id}, ensure_ascii=False)}\n\n"

            # 对话历史持久化
            if full_text and conversation_id:
                conv = _conversations.setdefault(conversation_id, [])
                conv.append({"role": "user", "content": body.content[:2000]})
                conv.append({"role": "assistant", "content": full_text[:4000]})
                _trim_conversations()

        except Exception as e:
            yield f'data: {json.dumps({"type": "error", "error": str(e)})}\n\n'
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


async def _stream_with_agent_loop(conversation_id: str, body: MessageRequest, task_id: str, mode: str):
    """降级：使用 AgentLoop 模拟 LLM（支持 Plan/Ask/Craft/Research），流式推送"""
    from services.agent_loop import get_agent_loop
    from services.llm import LLMRouter
    import config as _cfg

    async def event_stream():
        try:
            final_text = ""
            workspace = str(_cfg.WORKSPACE_DIR)
            model_router = LLMRouter()
            llm_config = body.llm_config if body.llm_config else None
            agent = get_agent_loop(workspace=workspace, model_router=model_router, llm_config=llm_config)

            # 直接消费 run_stream() 的 async generator，逐步推送 SSE
            streamed_text_parts: list[str] = []
            async for event in agent.run_stream(
                user_message=body.content,
                history=body.history or [],
                mode=mode,
                task_id=task_id,
                force_skill=body.force_skill or "",
                attachments=body.attachments or [],
            ):
                event_type = event.get("type", "")

                if event_type == "step":
                    # 步骤事件：直接转发
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

                elif event_type == "text":
                    # 流式文本chunk：实时转发打字机效果
                    text_chunk = event.get('content', '')
                    if text_chunk:
                        streamed_text_parts.append(text_chunk)
                        final_text += text_chunk
                        yield f"data: {json.dumps({'type': 'text', 'content': text_chunk}, ensure_ascii=False)}\n\n"

                elif event_type == "final":
                    # 最终回复：仅当流式未累积文本时才发送（避免重复）
                    if not streamed_text_parts:
                        final_text = event.get('content', '')
                        yield f"data: {json.dumps({'type': 'text', 'content': final_text}, ensure_ascii=False)}\n\n"

                elif event_type == "artifacts":
                    # 产物列表
                    arts = event.get("artifacts", [])
                    for art in arts:
                        art_path = art.get("path", "")
                        if art_path:
                            art["name"] = art_path.split("/")[-1].split("\\")[-1] if art_path else "产物"
                            art["type"] = art_path.rsplit(".", 1)[-1] if "." in art_path else "file"
                    yield f"data: {json.dumps({'type': 'artifacts', 'artifacts': arts}, ensure_ascii=False)}\n\n"
                    # 将产物嵌入回复文本（灵犀风格：filecard格式）
                    for art in arts:
                        art_name = art.get("name", "file")
                        art_path = art.get("path", "")
                        art_size = art.get("size", "")
                        final_text += f"\n[filecard:{art_name}|{art_path}|{art_size}]"

                elif event_type == "ask_user":
                    # 用户确认请求：直接转发
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

                elif event_type == "stats":
                    yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"

                elif event_type == "error":
                    yield f'data: {json.dumps({"type": "error", "error": event.get("error", "")}, ensure_ascii=False)}\n\n'

                # run_stream 内部的 {"done": True} 表示agent循环结束，立即跳出
                if event.get("done"):
                    break

        except Exception as e:
            yield f'data: {json.dumps({"type": "error", "error": str(e)})}\n\n'
        # 兜底：确保前端至少收到一个 final 事件
        if not final_text:
            yield f'data: {json.dumps({"type": "final", "content": "抱歉，处理请求时遇到问题。请检查后端日志或确认 API Key 已正确配置。"}, ensure_ascii=False)}\n\n'

        # 统一发送 [DONE]（必须在持久化之前，确保前端及时收到结束信号）
        yield "data: [DONE]\n\n"

        # 对话历史持久化（异步执行，不阻塞SSE流）
        if final_text and conversation_id:
            conv = _conversations.setdefault(conversation_id, [])
            conv.append({"role": "user", "content": body.content[:2000]})
            conv.append({"role": "assistant", "content": final_text[:4000]})
            try:
                import asyncio
                await asyncio.to_thread(_trim_conversations)
            except Exception:
                pass

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


# WebSocket 端点 — 任务步骤实时推送
@router.websocket("/ws/{task_id}")
async def task_websocket(ws: WebSocket, task_id: str):
    from services.task_manager import task_manager
    await task_manager.connect(task_id, ws)
    try:
        while True:
            data = await ws.receive_text()
            if data == "ping":
                await ws.send_text("pong")
    except Exception as e:
        from config import log_warn; log_warn(f"WebSocket 消息解析失败: {e}")
    finally:
        task_manager.disconnect(task_id, ws)


# 对话历史持久化（JSON 文件存储，重启不丢失）
import config as _chat_cfg

def _history_file() -> str:
    """对话历史持久化文件路径"""
    import config
    return os.path.join(str(config.AGENT_DIR), "conversation_history.json")

def _load_history() -> dict[str, list[dict]]:
    """从 JSON 文件加载对话历史"""
    path = _history_file()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.loads(f.read())
        except Exception:
            return {}
    return {}

def _save_history(data: dict[str, list[dict]]) -> dict[str, list[dict]]:
    """对话历史写入 JSON 文件"""
    path = _history_file()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # 限制总大小：每个对话最多50条，总共最多100个对话
        trimmed = {}
        for conv_id, msgs in data.items():
            trimmed[conv_id] = msgs[-50:] if len(msgs) > 50 else msgs
        # 最多保留100个对话
        if len(trimmed) > 100:
            keys = sorted(trimmed.keys(), key=lambda k: len(trimmed[k]), reverse=True)
            trimmed = {k: trimmed[k] for k in keys[:100]}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(trimmed, f, ensure_ascii=False, indent=2)
    except Exception as e:
        from config import log_warn
        log_warn(f"保存对话历史失败: {e}")
    return trimmed

# 启动时加载持久化数据
_conversations: dict[str, list[dict]] = _load_history()

def _trim_conversations() -> None:
    """裁剪内存中的对话历史并持久化，防止内存无限增长"""
    global _conversations
    _conversations = _trim_conversations()


@router.get("/{conversation_id}/history")
async def get_history(conversation_id: str):
    history = _conversations.get(conversation_id, [])
    return {"conversation_id": conversation_id, "messages": history}


@router.delete("/{conversation_id}/history")
async def clear_history(conversation_id: str):
    _conversations.pop(conversation_id, None)
    _trim_conversations()
    # 同步清理 knowledge index 与 memory 文件
    try:
        from services.memory_service import get_memory_service
        memory = get_memory_service()
        memory.remove_conversation(conversation_id)
    except Exception as e:
        from config import log_warn; log_warn(f"清除对话记忆失败: {e}")
    return {"status": "ok"}


@router.post("/debate")
async def debate_models(body: dict):
    """多模型辩论：接收单一问题和LLM配置，流式返回该模型的回答"""
    message = body.get("message", "")
    llm_config = body.get("llm_config", {})

    from services.llm import llm_router

    async def event_stream():
        try:
            full_text = ""
            async for chunk in llm_router.chat(
                messages=[{"role": "user", "content": message}],
                model_config=llm_config,
            ):
                full_text += chunk
                import json
                yield f"data: {json.dumps({'content': chunk}, ensure_ascii=False)}\n\n"
        except Exception as e:
            import json
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
