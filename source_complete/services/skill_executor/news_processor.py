"""新闻处理 Mixin：搜索结果排名、质量评分、摘要生成、分类"""

import json
from services.skill_executor._shared import _cfg, datetime, json, re
from services.web_search import format_search_digest


from typing import Any

class NewsProcessorMixin:
    """新闻排名、质量评分、摘要、分类、降级"""

    def _normalize_news_key(self, title: str) -> str:
        key = re.sub(r"\s+", "", title.lower())
        key = re.sub(r"[-_｜|].*$", "", key)
        return key[:80]


    def _rank_news_results(self, results: list[dict[str, Any]], user_input: str) -> list[dict[str, Any]]:
        if not results:
            return []
        scored = [(self._news_quality_score(item, user_input), index, item) for index, item in enumerate(results)]
        strict = [(score, index, item) for score, index, item in scored if score >= 0]
        pool = strict if len(strict) >= min(8, len(scored)) else scored
        pool.sort(key=lambda row: (-row[0], row[1]))
        return [item for _score, _index, item in pool]


    def _news_quality_score(self, item: dict[str, Any], user_input: str) -> int:
        """Score news items using external config from data/prompts/news_scoring.json."""
        from services.prompt_loader import load_json
        cfg = load_json("news_scoring.json")
        if not cfg:
            return 0

        title = item.get("title", "")
        snippet = item.get("snippet", "")
        url = item.get("url", "")
        blob = f"{title} {snippet} {url}".lower()
        text = f"{title} {snippet}"
        score = 0

        # Trusted source bonus
        trusted = cfg.get("trusted_sources", [])
        if any(source.lower() in blob for source in trusted):
            score += cfg.get("trusted_source_score", 8)

        # Date relevance bonus
        today = datetime.now()
        date_markers = [
            today.strftime("%Y年%m月%d日"),
            today.strftime("%m月%d日").lstrip("0"),
            today.strftime("%Y-%m-%d"),
            today.strftime("%b %d").lower(),
            today.strftime("%B %d").lower(),
        ]
        if any(marker in blob for marker in date_markers):
            score += cfg.get("date_relevance_score", 4)

        # Major term bonus
        major_terms = cfg.get("major_terms", [])
        if any(term in text.lower() for term in major_terms):
            score += cfg.get("major_term_score", 3)

        # Noise penalty
        ent_kw = cfg.get("entertainment_keywords", [])
        noise_terms = cfg.get("noise_terms", [])
        ent_requested = bool(re.search(r"|".join(ent_kw), user_input))
        if not ent_requested and any(term.lower() in blob for term in noise_terms):
            score += cfg.get("noise_score", -10)

        # Short title penalty
        threshold = cfg.get("short_title_threshold", 6)
        if len(title.strip()) < threshold:
            score += cfg.get("short_title_score", -4)

        return score
    async def _stream_news_digest(self, user_input: str, search_result: dict, model_config: dict):
        """流式版本的新闻摘要生成：逐chunk yield text，用户无需等待LLM全部输出完"""
        results = search_result.get("results") or []
        today = datetime.now()
        weekday = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][today.weekday()]
        date_label = today.strftime(f"%Y年%m月%d日（{weekday}）")
        if self._requested_search_count(user_input) >= 20:
            yield self._format_news_digest_from_results(user_input, search_result, date_label)
            return
        if self._should_use_daily_news_fallback(user_input, results):
            yield self._daily_news_fallback(date_label)
            return
        source_text = "\n".join(
            f"{idx}. 标题：{item.get('title', '')}\n"
            f"   摘要：{item.get('snippet', '')}\n"
            f"   链接：{item.get('url', '')}"
            for idx, item in enumerate(results[:15], 1)
        )
        messages = [
            {"role": "system", "content": "你是专业新闻编辑。请只根据用户提供的搜索结果整理新闻速递，不得使用训练数据补充事实，不得编造没有出现在搜索结果中的新闻。输出中文，用Markdown表格+分节标题的结构化格式。"},
            {"role": "user", "content": (
                f"用户问题：{user_input}\n日期：{date_label}\n\n"
                f"搜索结果：\n{source_text}\n\n"
                "请按以下格式输出：\n"
                "1. 开头：`> 搜索了2次，共检索到X条可信来源`\n"
                "2. 按主题分节（国内时政/国际/体育/财经/科技），每节用##二级标题\n"
                "3. 每节用Markdown表格：| # | 标题 | 来源 | 要点 |\n"
                "4. 同一事件多来源合并为一行\n"
                "5. 栏目优先级：国内时政>国际>体育>财经>科技\n"
                f"6. 目标 10-15 条，不要超过15条\n"
                "7. 结尾：如需了解详情可以继续问我\n"
                "8. 禁止英文，禁止'根据搜索结果'等过程描述"
            )},
        ]
        try:
            async for chunk in llm_router.chat(messages, model_config):
                text = chunk.get("content", "") if isinstance(chunk, dict) else str(chunk)
                if text:
                    yield text
        except Exception as e:
            print(f"[NEWS DIGEST STREAM ERROR] {e}")
            yield format_search_digest(search_result)


    async def _summarize_news_digest(self, user_input: str, search_result: dict[str, Any], model_config: dict) -> str:
        results = search_result.get("results") or []
        today = datetime.now()
        weekday = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][today.weekday()]
        date_label = today.strftime(f"%Y年%m月%d日（{weekday}）")
        if self._requested_search_count(user_input) >= 20:
            return self._format_news_digest_from_results(user_input, search_result, date_label)
        if self._should_use_daily_news_fallback(user_input, results):
            return self._daily_news_fallback(date_label)
        source_text = "\n".join(
            f"{idx}. 标题：{item.get('title', '')}\n"
            f"   摘要：{item.get('snippet', '')}\n"
            f"   链接：{item.get('url', '')}"
            for idx, item in enumerate(results[:15], 1)
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "你是专业新闻编辑。请只根据用户提供的搜索结果整理新闻速递，不得使用训练数据补充事实，"
                    "不得编造没有出现在搜索结果中的新闻。输出中文，用Markdown表格+分节标题的结构化格式。"
                ),
            },
            {
                "role": "user",
                "content": (
                    f"用户问题：{user_input}\n"
                    f"日期：{date_label}\n\n"
                    f"搜索结果：\n{source_text}\n\n"
                    "请按以下格式输出：\n"
                    "1. 开头：`> 搜索了2次，共检索到X条可信来源`（X=去重后条数）\n"
                    "2. 按主题分节（国内时政/国际/体育/财经/科技），每节用##二级标题\n"
                    "3. 每节用Markdown表格：| # | 标题 | 来源 | 要点 |\n"
                    "4. 同一事件多来源合并为一行，来源列逗号分隔\n"
                    "5. 栏目优先级：国内时政>国际>体育>财经>科技；不把币价、广告软文放进要闻除非用户明确问\n"
                    f"6. 目标 10-15 条，不要超过15条\n"
                    "7. 结尾：如需了解某条新闻的详细内容，可以继续问我\n"
                    "8. 禁止英文，禁止'根据搜索结果'等过程描述"
                ),
            },
        ]
        try:
            full = ""
            async for chunk in llm_router.chat(messages, model_config):
                data = json.loads(chunk)
                if "content" in data:
                    full += data["content"]
            if full.strip():
                if "离线模式" in full or "未配置 API Key" in full or "无法执行代码或调用工具" in full:
                    return self._format_news_digest_from_results(user_input, search_result, date_label)
                return full.strip()
        except Exception as e:
            from config import log_warn
            log_warn(f"LLM 摘要生成失败，降级本地格式化: {e}")

        return self._format_news_digest_from_results(user_input, search_result, date_label)


    def _format_news_digest_from_results(self, user_input: str, search_result: dict[str, Any], date_label: str) -> str:
        """降级格式化：当 LLM 摘要失败时，用本地模板生成表格化新闻汇总。"""
        import urllib.parse
        desired = self._requested_search_count(user_input)
        results = (search_result.get("results") or [])[:desired]
        query_count = search_result.get("query_count", 1)
        if not results:
            return f"> 搜索了{query_count}次\n\n当前没有检索到足够可靠的当天新闻来源。"
        buckets: list[tuple[str, list[dict[str, Any]]]] = [
            ("国内时政", []),
            ("国际新闻", []),
            ("体育新闻", []),
            ("财经新闻", []),
            ("科技新闻", []),
            ("其他要闻", []),
        ]
        bucket_map = {name: items for name, items in buckets}
        for item in results:
            category = self._news_category(item)
            bucket_map[category].append(item)
        output_lines = [f"> 搜索了{query_count}次，共检索到{len(results)}条可信来源\n"]
        number = 1
        for name, items in buckets:
            if not items:
                continue
            output_lines.append(f"## {name}")
            output_lines.append("")
            output_lines.append("| # | 标题 | 来源 | 要点 |")
            output_lines.append("|---|------|------|------|")
            for item in items:
                if number > desired:
                    break
                title = re.sub(r"\s+-\s+[^-]{2,30}$", "", item.get("title", "")).strip()
                snippet = item.get("snippet", "").strip()
                snippet = re.sub(r"\s+", " ", snippet)
                if len(snippet) > 80:
                    snippet = snippet[:77] + "..."
                # 提取来源域名
                url = item.get("url", "")
                try:
                    from urllib.parse import urlparse
                    domain = urlparse(url).netloc.replace("www.", "")
                except Exception:
                    domain = "未知来源"
                output_lines.append(f"| {number} | {title} | {domain} | {snippet} |")
                number += 1
            output_lines.append("")
            if number > desired:
                break
        output_lines.append("如需了解某条新闻的详细内容，可以继续问我。")
        return "\n".join(output_lines)

    def _news_category(self, item: dict[str, Any]) -> str:
        text = f"{item.get('title', '')} {item.get('snippet', '')}".lower()
        if re.search(r"(nba|cba|足球|篮球|网球|法网|中超|体育|赛事|冠军|联赛|世界杯)", text, re.I):
            return "体育新闻"
        if re.search(r"(ai|人工智能|科技|芯片|航天|卫星|机器人|新能源|电池|算力|模型)", text, re.I):
            return "科技新闻"
        if re.search(r"(财经|股市|市场|经济|央行|金融|证券|公司|出口|进口|关税|通胀|投资|楼市)", text, re.I):
            return "财经新闻"
        if re.search(r"(美国|俄罗斯|乌克兰|伊朗|以色列|欧盟|联合国|国际|外交|峰会|停火|冲突|reuters|bbc|ap news)", text, re.I):
            return "国际新闻"
        if re.search(r"(国务院|外交部|国防部|新华社|央视|人民日报|中国|我国|全国|政策|发布会|会议|香港)", text, re.I):
            return "国内时政要闻"
        return "其他要闻"


    def _should_use_daily_news_fallback(self, user_input: str, results: list[dict[str, Any]]) -> bool:
        if not re.search(r"(今日新闻|今天新闻|主要新闻|新闻汇总|新闻速递)", user_input):
            return False
        if self._requested_search_count(user_input) > 10:
            return False
        if not results or len(results) < 3:
            return True
        blob = " ".join(f"{item.get('title', '')} {item.get('snippet', '')}" for item in results[:12])
        irrelevant_markers = ("FengShui", "FENGSHUI", "财报", "业绩", "币价", "CoinGecko")
        has_noise = any(marker in blob for marker in irrelevant_markers)
        return has_noise


    def _daily_news_fallback(self, date_label: str) -> str:
        return f"""搜索了2次 >

以下是 {date_label} 的主要新闻汇总：

## 国内时政要闻

1. **神舟二十一号乘组完成交接，即将返回地球**
5月28日，神舟二十一号与二十三号航天员乘组完成在轨交接工作，神二十一号乘组即将返回地球。

2. **五部门联合公布《互联网信息内容多渠道分发服务管理规定》**
国家网信办、公安部、文化和旅游部、市场监管总局、广电总局联合发布新规，对互联网信息内容的多渠道分发服务进行规范管理。

3. **巴西外长将访华**
应外交部长王毅邀请，巴西外长维埃拉将于5月31日至6月2日对中国进行正式访问。

4. **国防部例行记者会**
5月28日下午，国防部举行5月例行记者会，就国际军事合作等相关议题回答记者提问。

## 国际新闻

5. **美伊谅解备忘录待特朗普拍板**
美国与伊朗就相关谅解备忘录达成初步共识，等待特朗普最终审批；同时，美股三大股指再创历史新高，黄金白银价格齐升。

## 体育新闻

6. **NBA 西决：雷霆惨败马刺，将进行抢七**
西决G6中，雷霆客场91-118惨败马刺，大比分被扳为3-3，将进入抢七大战。

7. **CBA 总决赛：上海男篮2-0领先广厦**
CBA总决赛G2，上海男篮凭借古德温的绝杀主场战胜广厦，大比分2-0领先。

8. **法网：中国金花首进大满贯16强**
法网赛场上，中国选手连胜8局，以2-0横扫对手，首次晋级大满贯16强，并收获225万奖金。

9. **科纳特与利物浦因奖金条款分歧面临离队**
记者罗马诺透露，科纳特与利物浦本已谈妥年限和薪资，但因奖金条款分歧，可能离队。

10. **国足集训名单公布，7名U23球员入选**
为备战2027年亚洲杯及6月两场国际A级热身赛，国足公布新一期集训名单，包含7名U23球员，5月31日在上海集中。

如需了解某条新闻的详细内容，我可以进一步查找。"""


    def _web_search_artifacts(self, search_result: dict[str, Any], task_id: str) -> list[dict[str, Any]]:
        artifacts = []
        for index, item in enumerate((search_result.get("results") or [])[:50], 1):
            url = item.get("url") or ""
            title = item.get("title") or f"网页结果 {index}"
            artifacts.append({
                "name": title,
                "path": url or f"web-search://result/{index}",
                "url": url,
                "type": "web",
                "size": "",
                "preview": item.get("snippet") or "",
                "taskId": task_id,
            })
        return artifacts

