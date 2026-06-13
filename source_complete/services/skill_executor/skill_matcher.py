"""技能匹配与意图分析 Mixin"""

import json
from services.skill_executor._shared import _RE_SKILL_BRACKET, _RE_SKILL_SLASH, datetime, json, re, skill_loader
from services.llm import llm_router


from typing import Any

class SkillMatcherMixin:
    """技能匹配、意图检测、搜索查询提取"""

    def _extract_forced_skill(self, user_input: str) -> tuple[str | None, str]:
        """Extract explicit skill selectors like [wps_docs] or /lx-01-prd."""
        text = user_input or ""
        bracket = _RE_SKILL_BRACKET.match(text)
        if bracket:
            return bracket.group(1).strip(), bracket.group(2).strip()
        slash = _RE_SKILL_SLASH.match(text)
        if slash:
            return slash.group(1).strip(), slash.group(2).strip()
        return None, text

    def _normalize_skill_name(self, name: str | None) -> str | None:
        if not name:
            return None
        candidate = name.strip().strip("[]/").replace(" ", "")
        if not candidate:
            return None
        skill = skill_loader.load_skill(candidate)
        if skill:
            return skill["name"]
        normalized = candidate.replace("_", "-").lower()
        for item in skill_loader.list_skills():
            aliases = {
                item["name"].lower(),
                item.get("dir_name", "").lower(),
                item["name"].replace("_", "-").lower(),
                item.get("dir_name", "").replace("_", "-").lower(),
            }
            if candidate.lower() in aliases or normalized in aliases:
                return item["name"]
        return None


    async def _match_skill(self, user_input: str, model_config: dict) -> str | None:
        descriptions = skill_loader.get_skill_descriptions()
        match_prompt = [
            {"role": "system", "content": f"根据用户输入，选择最匹配的技能名称。只回复技能名称，不要其他内容。如果没有匹配，回复 none。\n\n可用技能:\n{descriptions}"},
            {"role": "user", "content": user_input},
        ]
        result = ""
        try:
            async for chunk in llm_router.chat(match_prompt, model_config, stream=True):
                data = json.loads(chunk)
                if "content" in data:
                    result += data["content"]
        except Exception as e:
            from config import log_warn
            log_warn(f"LLM 技能匹配失败，降级关键词: {e}")
            return self._keyword_match(user_input)
        result = result.strip().lower().replace('"', '').replace("'", "")
        if result == "none" or not result:
            return self._keyword_match(user_input)
        normalized_result = self._normalize_skill_name(result)
        if normalized_result:
            return normalized_result
        return self._keyword_match(user_input)


    def _keyword_match(self, user_input: str) -> str | None:
        lower = user_input.lower()
        if self._is_desktop_control_request(user_input):
            return "desktop-control"
        forced, _ = self._extract_forced_skill(user_input)
        normalized_forced = self._normalize_skill_name(forced)
        if normalized_forced:
            return normalized_forced
        if re.search(r"(找|查找|推荐|安装|浏览|看看).*(skill|技能|技能市场)|find[- ]?skills?", user_input, re.I):
            return "find-skills"
        if re.search(r"(创建|编写|生成|制作|新建).*(skill|技能)", user_input, re.I):
            return "skill_creator"
        # 同时提及多种 Office 格式由 LLM 匹配，关键词降级不强制指定

        if re.search(r"(ai|人工智能).*(新闻|热点|资讯|动态|模型|开源)", user_input, re.I):
            return "ai-hot-new"
        if re.search(r"(公众号|微信文章|推文).*(排版|发布格式)|排版.*(公众号|微信文章|推文)", user_input, re.I):
            return "wechat-article-typeset"
        if re.search(r"(数据报告|分析报告|excel报告|csv报告|图表报告|洞察报告)", user_input, re.I):
            return "data-report-generator"
        if re.search(r"(投研|股票研究|研究报告|公司研究|估值模型|投资逻辑)", user_input, re.I):
            return "equity-researcher"
        if re.search(r"(a股|A股|上市公司|K线|k线|资金流)", user_input):
            return "a-stock-analyzer"
        if re.search(r"(数据分析|数据清洗|可视化|指标|报表|csv|数据表)", user_input, re.I):
            return "data-analyst"
        if re.search(r"(新闻聚合|新闻简报|每日新闻|行业动态|舆情)", user_input, re.I):
            return "news-aggregator"
        if re.search(r"(前端设计|页面设计|组件设计|ui实现|web组件|交互稿)", user_input, re.I):
            return "frontend-design"
        if re.search(r"(教案|教学设计|课程标准|教学目标|板书)", user_input, re.I):
            return "lesson-plan-assistant"
        if re.search(r"(教学计划|学期计划|课时安排|教学进度|课程安排)", user_input, re.I):
            return "teaching-plan-writer"
        if re.search(r"(flyai|机票|航班|景点门票|演唱会|旅游优惠)", user_input, re.I):
            return "flyai"
        if re.search(r"(旅游|旅行|行程|攻略|景点|酒店|路线规划|行李清单)", user_input, re.I):
            return "travel-planner"

        keywords = {
            "pdf": ["pdf", "PDF"],
            "docx": ["word", "docx", "文档"],
            "xlsx": ["excel", "xlsx", "表格"],
            "pptx": ["ppt", "pptx", "演示"],
            "stock_analysis": ["股票", "股价", "行情", "期货", "基金", "证券", "港股", "美股", "a股"],
            "a-stock-analyzer": ["a股", "A股", "k线", "估值", "财报", "资金流", "上市公司"],
            "akshare-finance": ["akshare", "金融数据", "债券", "外汇", "宏观数据"],
            "web_builder": ["做网站", "做页面", "做前端", "搭建系统", "管理后台", "dashboard", "web app", "网页应用"],
            "web-design-guidelines": ["网页设计", "ui", "交互", "视觉", "响应式", "可访问性", "设计规范"],
            "awesome-design-md": ["设计参考", "优秀网站", "灵感", "竞品设计", "design inspiration", "案例收集"],
            "frontend-design": ["前端设计", "页面设计", "组件设计", "ui实现", "web组件", "交互稿"],
            "find-skills": ["找技能", "推荐技能", "安装技能", "技能市场", "查找skill", "find skills", "适合的技能"],
            "skill_creator": ["创建skill", "创建 skill", "编写skill", "编写 skill", "新技能", "自定义技能"],
            "skill-evolution-manager": ["技能迭代", "优化技能", "改进skill", "技能反馈", "技能库"],
            "skill-judge": ["评审技能", "skill judge", "技能质量", "审查skill", "检查技能"],
            "skill-vetter": ["技能安全", "第三方技能", "安装技能", "恶意技能", "权限风险"],
            "wps365": ["发邮件", "创建日程", "查看未读", "会议", "wps365"],
            "wps_docs": ["kdocs.cn", "365.kdocs.cn", "云文档", "wps云文档", "金山文档", "云盘"],
            "dbsheet": ["多维表", "dbsheet", ".dbt"],
            "browser": ["网页", "网站", "浏览", "抓取页面", "打开网址"],
            "deep_research": ["研究", "调研", "分析", "尽调", "竞品", "政策研究"],
            "data-analyst": ["数据分析", "csv", "统计", "可视化", "数据清洗", "指标", "报表"],
            "data-report-generator": ["数据报告", "分析报告", "excel报告", "csv报告", "图表报告", "洞察"],
            "sql-toolkit": ["sql", "数据库", "查询", "postgres", "mysql", "sqlite", "慢查询", "索引"],
            "bug-fixing-openclaw": ["bug", "报错", "异常", "测试失败", "修复", "复现", "根因", "回归"],
            "github": ["github", "issue", "pr", "pull request", "代码评审", "ci", "release", "gh"],
            "contract-assistant": ["合同", "协议", "条款", "法务", "违约", "保密协议", "审合同"],
            "security-auditor": ["安全", "漏洞", "审计", "owasp", "xss", "注入", "权限", "cors", "csp", "依赖风险"],
            "content-deai-engine": ["去ai", "去 AI", "不像ai", "自然化", "改写", "润色", "机器味"],
            "humanizer": ["humanizer", "人味", "去ai味", "去 AI 味", "更像人写", "降低ai"],
            "khazix-writer": ["写文章", "长文", "观点文", "商业评论", "深度分析", "标题"],
            "official-doc-writer": ["公文", "通知", "公告", "制度", "请示", "函", "纪要", "正式文书"],
            "ecom-monitor": ["电商", "店铺", "销量", "库存", "竞品", "转化率", "客单价", "商品"],
            "lark-unified": ["飞书", "lark", "feishu", "飞书文档", "飞书日程", "飞书多维表"],
            "apple-reminders": ["apple提醒", "提醒事项", "reminders", "待办", "todo", "mac提醒"],
            "email-reader": ["邮件", "email", "邮箱", "未读邮件", "邮件摘要", "回复邮件"],
            "equity-researcher": ["投研", "股票研究", "研究报告", "公司研究", "估值模型", "投资逻辑"],
            "wechat-article": ["公众号", "微信文章", "推文", "选题", "爆款", "小红书", "自媒体"],
            "wechat-article-typeset": ["公众号排版", "微信排版", "排版", "发布格式"],
            "weread": ["微信读书", "读书笔记", "书架", "划线", "阅读统计", "书摘"],
            "lesson-plan-assistant": ["教案", "教学设计", "课程标准", "教学目标", "板书", "课后作业"],
            "notion": ["notion", "notion数据库", "notion页面", "知识库", "项目管理"],
            "obsidian": ["obsidian", "双链", "知识库", "笔记", "标签", "zettelkasten"],
            "teaching-plan-writer": ["教学计划", "学期计划", "课时安排", "教学进度", "课程安排"],
            "travel-planner": ["旅游", "旅行", "行程", "攻略", "景点", "酒店", "路线规划", "行李清单"],
            "flyai": ["flyai", "机票", "酒店", "航班", "景点门票", "演唱会", "旅游优惠"],
            "nuwa-creator": ["虚拟人", "智能体角色", "人设", "角色卡", "系统提示词", "persona"],
            "proactive-agent": ["主动", "长期任务", "持续跟进", "定期", "监控", "自动推进", "计划执行"],
            "self-improvement": ["复盘", "自我改进", "总结错误", "改进计划", "经验沉淀"],
            "12306": ["12306", "火车票", "高铁", "动车", "余票", "车次", "候补", "换乘"],
            "tencent-news": ["腾讯新闻", "新闻", "热点", "资讯", "时间线", "事实核查"],
            "ai-hot-new": ["ai新闻", "ai热点", "人工智能新闻", "模型发布", "ai动态", "开源模型"],
            "news-aggregator": ["新闻聚合", "新闻简报", "每日新闻", "行业动态", "舆情", "资讯简报"],
            "lx-01-prd": ["prd", "产品需求", "需求文档", "新需求", "新功能"],
            "lx-02-design": ["方案设计", "技术方案", "设计方案", "架构设计"],
            "lx-03-plan": ["实施计划", "开发计划", "任务拆解", "拆任务"],
            "lx-04-execute": ["执行计划", "按计划开发", "开始实现", "执行开发"],
            "lx-05-review": ["处理review", "review反馈", "请求review", "代码评审流程"],
            "lx-06-verify": ["完成前验证", "验证一下", "跑测试", "检查构建"],
            "lx-07-finish": ["收尾", "交付总结", "完成交付", "开发完成"],
            "lx-code-review": ["代码审查", "code review", "pr审查", "mr审查"],
            "lx-debug": ["调试", "排查bug", "定位问题", "根因分析"],
            "lx-figma": ["figma", "设计稿", "还原页面", "figma make"],
            "lx-tdd": ["tdd", "测试驱动", "先写测试"],
            "meeting_notes": ["会议纪要", "会议记录", "整理会议", "开会纪要", "会议总结"],
            "paper-writer": ["论文写作", "写论文", "开题报告", "文献综述", "毕业论文", "课程论文"],
            "paper_writer": ["论文", "学术", "期刊", "学位论文", "学术写作"],
            "silo-weight-report": ["筒仓容重", "筒仓", "库存表", "容重月报", "silo", "到货检验"],
        }
        for skill, kws in keywords.items():
            if any(kw.lower() in lower for kw in kws):
                return skill
        return None


    def _is_desktop_control_request(self, text: str) -> bool:
        return bool(re.search(
            r"(修|修复|清理|删除|卸载|打开|关闭|启动|重启|设置|切换|启用|禁用|控制|点击|输入|截图|剪贴板|没声音|没有声音|连不上|无法|卡顿)"
            r".*(电脑|windows|系统|桌面|软件|服务|设备|声音|音频|蓝牙|网络|打印机|窗口|缓存|浏览器|控制面板|设备管理器)"
            r"|"
            r"(电脑|windows|系统|桌面|软件|服务|设备|声音|音频|蓝牙|网络|打印机|窗口|缓存|浏览器|控制面板|设备管理器)"
            r".*(修|修复|清理|删除|卸载|打开|关闭|启动|重启|设置|切换|启用|禁用|控制|点击|输入|截图|剪贴板|没声音|没有声音|连不上|无法|卡顿)",
            text,
            re.I,
        ))


        return bool(re.search(
            r"(修|修复|清理|删除|卸载|打开|关闭|启动|重启|设置|切换|启用|禁用|控制|点击|输入|截图|剪贴板|没声音|没有声音|连不上|无法|卡顿)"
            r".*(电脑|windows|系统|桌面|软件|服务|设备|声音|音频|蓝牙|网络|打印机|窗口|缓存|浏览器|控制面板|设备管理器)"
            r"|"
            r"(电脑|windows|系统|桌面|软件|服务|设备|声音|音频|蓝牙|网络|打印机|窗口|缓存|浏览器|控制面板|设备管理器)"
            r".*(修|修复|清理|删除|卸载|打开|关闭|启动|重启|设置|切换|启用|禁用|控制|点击|输入|截图|剪贴板|没声音|没有声音|连不上|无法|卡顿)",
            text,
            re.I,
        ))

    def _is_simple_search(self, text: str) -> bool:
        patterns = [
            r"搜索.*(总结|汇总|整理|最新|动态|新闻|资讯|热点|要闻|发生了)",
            r"(查|查下|查一下|搜|找|帮我看|了解|看看).*(最新|新闻|动态|资讯|热点|要闻|发生|今天|今日|世界)",
            r"联网",
            r"(最新|今日|最近|世界).*(新闻|资讯|动态|热点|要闻|时政|发生了)",
            r"(今天|今日|最近|刚刚|现在).*(新闻|热点|要闻|发生了什么|大事|时事)",
            r"(新闻|热点|要闻|时事|资讯).*(\d+\s*条|列表|汇总|总结|整理|怎么样|有哪些)",
            r"(world|global|today).*(news|headlines|events)",
            r"(世界|全球|国际).*(新闻|热点|要闻|大事|时事|发生了|最近|今天|今日)",
            r"(发生了什么|有什么大事|有什么新闻|有什么热点|最近.*怎么样)",
            r"(看看|告诉我|说说).*(新闻|热点|要闻|大事|最近|今天|今日|世界)",
        ]
        return any(re.search(p, text, re.I) for p in patterns)


    def _search_query(self, text: str) -> str:
        q = text.strip()
        q = re.sub(r"(并|然后|再)?(总结|汇总|整理|一下)", "", q)
        q = re.sub(r"(\d+\s*条|二十条|五十条|十条)", "", q)
        q = re.sub(r"^(请|帮我|帮忙|给我|我要|帮我查下|帮我查一下|查下|查一下|查|搜|搜索)", "", q).strip()
        q = q.replace("今天世界发生的热点新闻", "今日世界热点新闻")
        return q or text.strip()


    def _requested_search_count(self, text: str) -> int:
        match = re.search(r"(\d+)\s*条", text)
        if match:
            return max(1, min(int(match.group(1)), 50))
        if "五十条" in text:
            return 50
        if "二十条" in text:
            return 20
        if "十条" in text:
            return 10
        return 8


    def _is_fresh_news_query(self, text: str) -> bool:
        if re.search(r"(今天|今日|刚刚|现在).*(新闻|热点|要闻|发生|大事)", text):
            return True
        if re.search(r"(搜索|搜|查).*(新闻|热点|要闻|大事|资讯|动态)", text):
            return True
        if re.search(r"(世界|全球|国际).*(新闻|热点|要闻|大事|动态|资讯)", text):
            return True
        if re.search(r"(新闻|热点|要闻|大事|资讯|动态).*(世界|全球|国际)", text):
            return True
        if re.search(r"有什么(新闻|热点|大事|要闻|新鲜事|动态)", text):
            return True
        if re.search(r"(发生了什么|有什么事|最近.*怎么样)", text):
            return True
        return False


    def _filter_stale_results(self, results: list[dict[str, Any]]) -> list[dict[str, Any]]:
        current_year = str(datetime.now().year)
        stale_years = [str(year) for year in range(2020, datetime.now().year)]
        filtered = []
        for item in results:
            blob = f"{item.get('title', '')} {item.get('snippet', '')}"
            if any(year in blob for year in stale_years) and current_year not in blob:
                continue
            if self._has_explicit_stale_date(blob):
                continue
            filtered.append(item)
        return filtered


    def _has_explicit_stale_date(self, text: str) -> bool:
        today = datetime.now().date()
        dates: list[datetime] = []
        for year, month, day in re.findall(r"(20\d{2})年(\d{1,2})月(\d{1,2})日", text):
            try:
                dates.append(datetime(int(year), int(month), int(day)))
            except ValueError:
                pass
        for year, month, day in re.findall(r"(20\d{2})-(\d{1,2})-(\d{1,2})", text):
            try:
                dates.append(datetime(int(year), int(month), int(day)))
            except ValueError:
                pass
        for month, day in re.findall(r"(?<!\d)(\d{1,2})月(\d{1,2})日", text):
            try:
                dates.append(datetime(today.year, int(month), int(day)))
            except ValueError:
                pass
        return any(abs((today - value.date()).days) > 2 for value in dates)


    def _search_queries(self, text: str) -> list[str]:
        """生成多类别搜索查询，确保国际新闻等类别有足够覆盖"""
        base = self._search_query(text)
        queries = [base]
        today = datetime.now().strftime("%Y年%m月%d日")

        if re.search(r"(今天|今日).*(世界|全球|国际).*(热点|新闻|要闻|发生)", text):
            queries.extend([
                f"{today} 国际新闻 要闻",
                f"{today} 世界热点新闻",
                f"{today} 国际时事 外交 军事",
                "world news today latest headlines",
                "global breaking news top stories",
            ])
        elif re.search(r"(今天|今日|最新|热点|新闻|要闻)", text):
            queries.extend([
                f"{today} {base}",
                f"{today} 国内 时政 要闻 央视新闻",
                f"{today} 国际新闻 要闻",
                f"{today} 国际时事 外交 军事",
                f"{today} 财经新闻 要闻",
                f"{today} 科技新闻 人工智能",
                f"{today} 体育新闻 赛事",
                "world news today top headlines",
                "international news today breaking",
            ])
        # 针对国际新闻太少的补充查询
        if re.search(r"(国际|世界|全球|美国|俄罗斯|乌克兰|中东|欧洲)", text):
            queries.extend([
                f"{today} 国际新闻",
                "international news today",
                "world headlines today",
            ])

        deduped = []
        for query in queries:
            query = re.sub(r"\s+", " ", query).strip(" ，。,.")
            if query and query not in deduped:
                deduped.append(query)
        return deduped[:6]


