from __future__ import annotations

from pathlib import Path


REPO_BUILTIN_DIR = Path(__file__).resolve().parents[1] / "backend" / "skills" / "builtin"
RUNTIME_BUILTIN_DIR = Path.home() / ".local-agent" / "skills" / "builtin"


MARKET_SKILLS = [
    {
        "slug": "find-skills",
        "name": "find-skills",
        "description": "技能发现流程。用于根据用户目标查找、推荐、筛选和安装合适技能，并说明触发方式与组合用法。",
        "triggers": ["找技能", "推荐技能", "安装技能", "技能市场", "查找skill", "find skills", "适合的技能"],
    },
    {
        "slug": "bug-fixing-openclaw",
        "name": "bug-fixing-openclaw",
        "description": "Bug 修复与根因定位。用于复现问题、分析报错、排查日志、修复代码并补充回归验证。",
        "triggers": ["bug", "报错", "异常", "测试失败", "修复", "复现", "根因", "回归"],
    },
    {
        "slug": "github",
        "name": "github",
        "description": "GitHub 助手。用于 issue、PR、代码评审、评论处理、CI 检查、分支和 release 操作。",
        "triggers": ["github", "issue", "pr", "pull request", "代码评审", "ci", "release", "gh"],
    },
    {
        "slug": "contract-assistant",
        "name": "合同助手",
        "description": "合同起草、审阅、条款提取与风险提示。适用于采购、销售、服务、合作和保密协议。",
        "triggers": ["合同", "协议", "条款", "法务", "违约", "保密协议", "审合同"],
    },
    {
        "slug": "web-design-guidelines",
        "name": "web-design-guidelines",
        "description": "网页与产品界面设计规范。用于布局、视觉层级、交互状态、响应式和可访问性检查。",
        "triggers": ["网页设计", "ui", "交互", "视觉", "响应式", "可访问性", "设计规范"],
    },
    {
        "slug": "security-auditor",
        "name": "security-auditor",
        "description": "安全审计。用于代码安全审查、OWASP Top 10、权限、CORS/CSP、输入校验和依赖风险检查。",
        "triggers": ["安全", "漏洞", "审计", "owasp", "xss", "注入", "权限", "cors", "csp", "依赖风险"],
    },
    {
        "slug": "content-deai-engine",
        "name": "content-deai-engine",
        "description": "内容去 AI 味与自然化改写。用于把模板化、生硬、机器感文本改成更自然的人类表达。",
        "triggers": ["去ai", "去 AI", "不像ai", "自然化", "改写", "润色", "机器味"],
    },
    {
        "slug": "humanizer",
        "name": "humanizer（去AI味）",
        "description": "文本人味化改写。用于降低 AI 痕迹，让文章、邮件、报告、发言稿更像真实作者写作。",
        "triggers": ["humanizer", "人味", "去ai味", "去 AI 味", "更像人写", "降低ai"],
    },
    {
        "slug": "khazix-writer",
        "name": "khazix-writer",
        "description": "高密度中文写作。用于观点文章、深度分析、商业评论、长文结构和标题优化。",
        "triggers": ["写文章", "长文", "观点文", "商业评论", "深度分析", "标题"],
    },
    {
        "slug": "official-doc-writer",
        "name": "official-doc-writer",
        "description": "正式文书写作。用于通知、公告、制度、报告、请示、函、纪要和 GB/T 9704 风格公文。",
        "triggers": ["公文", "通知", "公告", "制度", "请示", "函", "纪要", "正式文书"],
    },
    {
        "slug": "ecom-monitor",
        "name": "ecom-monitor",
        "description": "电商经营监控。用于销量、价格、库存、竞品、评价、转化率和异常波动分析。",
        "triggers": ["电商", "店铺", "销量", "库存", "竞品", "转化率", "客单价", "商品"],
    },
    {
        "slug": "wechat-article",
        "name": "wechat-article",
        "description": "微信公众号文章写作。用于选题、标题、提纲、正文、爆款开头、案例和结尾引导。",
        "triggers": ["公众号", "微信文章", "推文", "选题", "爆款", "小红书", "自媒体"],
    },
    {
        "slug": "wechat-article-typeset",
        "name": "wechat-article-typeset",
        "description": "微信公众号文章排版。用于把 Markdown 或正文整理成适合公众号发布的层级与版式。",
        "triggers": ["公众号排版", "微信排版", "排版", "markdown", "发布格式"],
    },
    {
        "slug": "data-analyst",
        "name": "data-analyst",
        "description": "数据分析。用于 CSV、Excel、SQL 数据读取、清洗、统计、可视化、异常分析和结论报告。",
        "triggers": ["数据分析", "csv", "统计", "可视化", "数据清洗", "指标", "报表"],
    },
    {
        "slug": "nuwa-creator",
        "name": "女娲造人",
        "description": "虚拟人和智能体角色创建。用于人设、性格、背景、说话风格、任务边界和系统提示词。",
        "triggers": ["虚拟人", "智能体角色", "人设", "角色卡", "系统提示词", "persona"],
    },
    {
        "slug": "a-stock-analyzer",
        "name": "a-stock-analyzer",
        "description": "A 股分析。用于行情、K 线、估值、财报、行业、公告、资金流和风险提示。",
        "triggers": ["a股", "A股", "股票", "财报", "k线", "估值", "资金流", "上市公司"],
    },
    {
        "slug": "sql-toolkit",
        "name": "sql-toolkit",
        "description": "SQL 工具箱。用于 SQL 查询、优化、表结构设计、慢查询排查和 SQLite/PostgreSQL/MySQL 分析。",
        "triggers": ["sql", "数据库", "查询", "postgres", "mysql", "sqlite", "慢查询", "索引"],
    },
    {
        "slug": "akshare-finance",
        "name": "akshare-finance",
        "description": "AKShare 金融数据。用于股票、基金、期货、外汇、债券、指数和宏观数据获取分析。",
        "triggers": ["akshare", "金融数据", "基金", "期货", "外汇", "债券", "指数", "宏观"],
    },
    {
        "slug": "proactive-agent",
        "name": "proactive-agent",
        "description": "主动型任务代理。用于长期任务、开放目标、监控任务、定期汇报和持续推进。",
        "triggers": ["主动", "长期任务", "持续跟进", "定期", "监控", "自动推进", "计划执行"],
    },
    {
        "slug": "skill-evolution-manager",
        "name": "skill-evolution-manager",
        "description": "技能迭代管理。用于收集反馈、识别技能缺口、优化 SKILL.md、合并重复技能和维护版本。",
        "triggers": ["技能迭代", "优化技能", "改进skill", "技能库", "skill.md", "技能反馈"],
    },
    {
        "slug": "self-improvement",
        "name": "self-improvement",
        "description": "自我改进。用于任务复盘、错误模式总结、质量改进计划和长期经验沉淀。",
        "triggers": ["复盘", "自我改进", "总结错误", "改进计划", "经验沉淀"],
    },
    {
        "slug": "12306",
        "name": "12306",
        "description": "铁路出行助手。用于 12306 车次查询、路线规划、换乘方案、余票整理和候补策略。",
        "triggers": ["12306", "火车票", "高铁", "动车", "余票", "车次", "候补", "换乘"],
    },
    {
        "slug": "tencent-news",
        "name": "tencent-news",
        "description": "腾讯新闻信息整理。用于国内外新闻、热点追踪、时间线、事实核查和摘要输出。",
        "triggers": ["腾讯新闻", "新闻", "热点", "资讯", "时间线", "事实核查"],
    },
    {
        "slug": "skill-judge",
        "name": "skill-judge",
        "description": "技能评审。用于审查 Agent Skill 的设计质量、触发条件、边界、示例和可维护性。",
        "triggers": ["评审技能", "skill judge", "技能质量", "审查skill", "检查技能"],
    },
    {
        "slug": "ai-hot-new",
        "name": "ai-hot-new",
        "description": "AI 热点资讯。用于中文 AI 新闻、模型发布、产品动态、论文、开源项目和行业动态追踪。",
        "triggers": ["ai新闻", "ai热点", "人工智能新闻", "模型发布", "ai动态", "开源模型"],
    },
    {
        "slug": "skill-vetter",
        "name": "skill-vetter",
        "description": "技能安全审查。用于安装第三方技能前检查脚本、依赖、权限、网络请求和恶意行为风险。",
        "triggers": ["技能安全", "第三方技能", "安装技能", "恶意", "权限", "skill vetter"],
    },
    {
        "slug": "news-aggregator",
        "name": "news-aggregator",
        "description": "新闻聚合器。用于跨来源收集新闻、去重、摘要、分类、排序并形成简报。",
        "triggers": ["新闻聚合", "新闻简报", "每日新闻", "行业动态", "舆情", "资讯简报"],
    },
    {
        "slug": "awesome-design-md",
        "name": "awesome-design-md",
        "description": "设计参考收集。用于查找优秀网站、组件、品牌和产品设计案例，并整理成 Markdown 设计灵感库。",
        "triggers": ["设计参考", "优秀网站", "灵感", "竞品设计", "design inspiration", "案例收集"],
    },
    {
        "slug": "frontend-design",
        "name": "frontend-design",
        "description": "前端界面设计。用于构思 Web 组件、页面结构、交互状态、设计规范和高质量 UI 实现方案。",
        "triggers": ["前端设计", "页面设计", "组件设计", "ui实现", "web组件", "交互稿"],
    },
    {
        "slug": "data-report-generator",
        "name": "data-report-generator",
        "description": "数据报告生成。用于分析 CSV/Excel 数据并生成包含图表、摘要、洞察和建议的数据分析报告。",
        "triggers": ["数据报告", "分析报告", "excel报告", "csv报告", "图表报告", "洞察"],
    },
    {
        "slug": "lark-unified",
        "name": "lark-unified",
        "description": "飞书统一协作。用于飞书消息、文档、日程、多维表和审批等办公协作流程整理与自动化建议。",
        "triggers": ["飞书", "lark", "feishu", "飞书文档", "飞书日程", "飞书多维表"],
    },
    {
        "slug": "apple-reminders",
        "name": "apple-reminders",
        "description": "Apple 提醒事项管理。用于整理提醒清单、待办、日程化任务和 macOS reminders 工作流。",
        "triggers": ["apple提醒", "提醒事项", "reminders", "待办", "todo", "mac提醒"],
    },
    {
        "slug": "email-reader",
        "name": "email-reader",
        "description": "邮件读取与管理。用于邮件摘要、未读汇总、重要邮件识别、回复草稿和收发邮件流程整理。",
        "triggers": ["邮件", "email", "邮箱", "未读邮件", "邮件摘要", "回复邮件"],
    },
    {
        "slug": "equity-researcher",
        "name": "equity-researcher",
        "description": "股票投研报告。用于 A 股、港股、美股公司的基本面研究、估值、财报、风险和投资逻辑整理。",
        "triggers": ["投研", "股票研究", "研究报告", "公司研究", "估值模型", "投资逻辑"],
    },
    {
        "slug": "weread",
        "name": "微信读书",
        "description": "微信读书助手。用于书籍搜索、书架管理、笔记划线整理、阅读统计和读书摘要。",
        "triggers": ["微信读书", "读书笔记", "书架", "划线", "阅读统计", "书摘"],
    },
    {
        "slug": "lesson-plan-assistant",
        "name": "教案写作助手",
        "description": "教案写作助手。用于按课程标准生成教学目标、重难点、教学过程、板书设计和课后作业。",
        "triggers": ["教案", "教学设计", "课程标准", "教学目标", "板书", "课后作业"],
    },
    {
        "slug": "notion",
        "name": "notion",
        "description": "Notion 工作区助手。用于页面、数据库、知识库、项目管理和内容块的整理与自动化建议。",
        "triggers": ["notion", "notion数据库", "notion页面", "知识库", "项目管理"],
    },
    {
        "slug": "obsidian",
        "name": "obsidian",
        "description": "Obsidian 知识库管理。用于读写笔记、双链整理、标签体系、知识卡片和资料归档。",
        "triggers": ["obsidian", "双链", "知识库", "笔记", "标签", "zettelkasten"],
    },
    {
        "slug": "teaching-plan-writer",
        "name": "teaching-plan-writer",
        "description": "教学计划写作。用于生成学期教学计划、课时安排、教学进度、评价方式和课程资源安排。",
        "triggers": ["教学计划", "学期计划", "课时安排", "教学进度", "课程安排"],
    },
    {
        "slug": "travel-planner",
        "name": "旅游规划",
        "description": "旅行规划。用于行程安排、路线规划、预算优化、景点筛选、餐饮住宿和行李清单。",
        "triggers": ["旅游", "旅行", "行程", "攻略", "景点", "酒店", "路线规划", "行李清单"],
    },
    {
        "slug": "flyai",
        "name": "flyai",
        "description": "航旅助手。用于机票、酒店、景点、演唱会和旅游优惠信息的查询与行程建议。",
        "triggers": ["flyai", "机票", "酒店", "航班", "景点门票", "演唱会", "旅游优惠"],
    },
]


def render_skill(skill: dict[str, object]) -> str:
    triggers = "\n".join(f"- {item}" for item in skill["triggers"])
    return f"""---
name: {skill["name"]}
description: "{skill["description"]}"
---

# {skill["name"]}

## 何时使用
{skill["description"]}

## 触发词
{triggers}

## 工作流
1. 先确认用户目标、输入材料、输出格式和约束。
2. 根据任务收集必要信息；需要实时信息时使用搜索或浏览器，不能编造。
3. 产出前检查事实、格式、边界和风险提示。
4. 最终回复给出可直接使用的结果，并说明需要用户补充的信息。

## 输出要求
- 结论优先，结构清晰。
- 对不确定信息明确标注。
- 涉及法律、投资、出行购票、安全操作时给出风险提示，不替用户做不可逆决定。
"""


def sync_one(root: Path, skill: dict[str, object]) -> None:
    target = root / str(skill["slug"]) / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render_skill(skill), encoding="utf-8")


def main() -> None:
    for root in (REPO_BUILTIN_DIR, RUNTIME_BUILTIN_DIR):
        root.mkdir(parents=True, exist_ok=True)
        for skill in MARKET_SKILLS:
            sync_one(root, skill)
    print(f"Synced {len(MARKET_SKILLS)} market skills to repo and runtime dirs.")


if __name__ == "__main__":
    main()
