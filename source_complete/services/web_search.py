import html
import re
import xml.etree.ElementTree as ET
from typing import Any
import time
from urllib.parse import quote, unquote

import os
import httpx


_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def _clean(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _extract_href(anchor_html: str) -> str:
    match = re.search(r'href="([^"]+)"', anchor_html, re.I)
    if not match:
        return ""
    href = html.unescape(match.group(1))
    uddg = re.search(r"[?&]uddg=([^&]+)", href)
    return unquote(uddg.group(1)) if uddg else href


def _parse_duckduckgo(html_text: str) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []

    link_patterns = [
        r'(<a[^>]+class="result-link"[^>]*>.*?</a>).*?<td[^>]+class="result-snippet"[^>]*>(.*?)</td>',
        r'(<a[^>]+class="result__a"[^>]*>.*?</a>).*?<a[^>]+class="result__snippet"[^>]*>(.*?)</a>',
    ]
    for pattern in link_patterns:
        for match in re.finditer(pattern, html_text, re.DOTALL | re.I):
            title = _clean(match.group(1))
            snippet = _clean(match.group(2))
            url = _extract_href(match.group(1))
            if title and not any(item["title"] == title for item in results):
                results.append({"title": title, "snippet": snippet, "url": url})
            if len(results) >= 50:
                return results

    # Fallback: collect titles even if snippets are absent.
    for match in re.finditer(r'(<a[^>]+(?:result-link|result__a)[^>]*>.*?</a>)', html_text, re.DOTALL | re.I):
        anchor = match.group(1)
        title = _clean(anchor)
        url = _extract_href(anchor)
        if title and not any(item["title"] == title for item in results):
            results.append({"title": title, "snippet": "", "url": url})
        if len(results) >= 50:
            break
    return results


def _parse_rss(xml_text: str) -> list[dict[str, str]]:
    results: list[dict[str, str]] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return results

    for item in root.findall(".//item"):
        title = _clean(item.findtext("title") or "")
        description = _clean(item.findtext("description") or "")
        pub_date = _clean(item.findtext("pubDate") or "")
        link = _clean(item.findtext("link") or "")
        if title:
            snippet = description
            if pub_date:
                snippet = f"{pub_date}；{snippet}" if snippet else pub_date
            results.append({"title": title, "snippet": snippet, "url": link})
        if len(results) >= 50:
            break
    return results




async def _search_tavily(query: str, max_results: int = 10) -> dict | None:
    """Search via Tavily API (requires TAVILY_API_KEY in .env)."""
    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        return None

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                "https://api.tavily.com/search",
                json={
                    "api_key": api_key,
                    "query": query,
                    "max_results": min(max_results, 15),
                    "search_depth": "basic",
                    "include_answer": True,
                    "include_raw_content": False,
                },
            )
            resp.raise_for_status()
            data = resp.json()

        results = []
        for r in data.get("results", []):
            results.append({
                "title": r.get("title", ""),
                "snippet": r.get("content", ""),
                "url": r.get("url", ""),
            })

        answer = data.get("answer", "")
        if answer and results:
            results.insert(0, {
                "title": "AI 摘要",
                "snippet": answer,
                "url": "",
            })

        return {
            "query": query,
            "count": len(results),
            "results": results,
            "source": "Tavily",
        }
    except Exception as exc:
        return None


async def search_web(query: str, max_results: int = 50) -> dict[str, Any]:
    """Search the public web. Uses Tavily API when available, falls back to DuckDuckGo + Google News RSS."""
    _t0 = time.time()
    # Try Tavily first (best quality)
    tavily_result = await _search_tavily(query, max_results)
    try:
        from logger import logger
        logger.debug(f"[SEARCH] tavily: {time.time()-_t0:.1f}s for: {query[:40]}")
    except Exception:
        pass  # logger not available (rare edge case)
    if tavily_result:
        return tavily_result

    news_query = bool(re.search(r"(今天|今日|新闻|要闻|热点|时政|国际|体育|财经)", query))
    endpoints = [
        f"https://lite.duckduckgo.com/lite/?q={quote(query)}",
        f"https://html.duckduckgo.com/html/?q={quote(query)}",
    ]
    rss_endpoints = [
        f"https://news.google.com/rss/search?q={quote(query)}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans",
        f"https://news.google.com/rss/search?q={quote(query)}&hl=en-US&gl=US&ceid=US:en",
    ]
    last_error = ""
    async with httpx.AsyncClient(timeout=10.0, headers={"User-Agent": _USER_AGENT}, follow_redirects=True) as client:
        ordered_endpoints = rss_endpoints + endpoints if news_query else endpoints + rss_endpoints
        for url in ordered_endpoints:
            try:
                response = await client.get(url)
                response.raise_for_status()
                results = _parse_rss(response.text) if "news.google.com/rss" in url else _parse_duckduckgo(response.text)
                if results:
                    return {
                        "query": query,
                        "count": len(results[:max_results]),
                        "results": results[:max_results],
                        "source": "Google News RSS" if "news.google.com/rss" in url else "DuckDuckGo",
                    }
            except Exception as exc:
                last_error = str(exc)
    return {"query": query, "count": 0, "results": [], "error": last_error or "未找到结果", "source": "DuckDuckGo"}


def format_search_digest(search_result: dict[str, Any]) -> str:
    query = search_result.get("query", "")
    results = search_result.get("results") or []
    if not results:
        return f"没有找到与“{query}”相关的可靠搜索结果。"

    lines = [f"以下是根据“{query}”检索到的信息摘要："]
    for index, item in enumerate(results, 1):
        title = item.get("title", "").strip()
        snippet = item.get("snippet", "").strip()
        if snippet:
            lines.append(f"{index}. **{title}**：{snippet}")
        else:
            lines.append(f"{index}. **{title}**")
    return "\n".join(lines)


# ═══════════════════════════════════════════════════════════
# 新闻分类系统：域名白名单 + 关键词权重
# ═══════════════════════════════════════════════════════════

import re as _re
from urllib.parse import urlparse as _urlparse
from typing import Optional

# ── 域名白名单（域名片段 → 权重 1-10） ──

NEWS_DOMAIN_WHITELIST: dict[str, dict[str, int]] = {
    "headline": {
        "xinhuanet.com": 10, "cctv.com": 10, "people.com.cn": 10,
        "chinanews.com": 9, "gmw.cn": 8, "youth.cn": 8,
        "china.com.cn": 7, "china.org.cn": 7, "cri.cn": 7,
    },
    "domestic": {
        "gov.cn": 10, "xinhuanet.com": 9, "people.com.cn": 9,
        "chinanews.com": 8, "cctv.com": 9, "china.com.cn": 7,
        "thepaper.cn": 7, "huanqiu.com": 6, "guancha.cn": 7,
        "bjnews.com.cn": 7, ".caixin.com": 6,
    },
    "international": {
        "reuters.com": 10, "bbc.com": 9, "apnews.com": 9,
        "aljazeera.com": 8, "france24.com": 7, "dw.com": 8,
        "cnn.com": 7, "nytimes.com": 8, "theguardian.com": 8,
        "bbc.co.uk": 9, "npr.org": 7, "wsj.com": 6,
        "bloomberg.com": 6, "ft.com": 7, "economist.com": 6,
        "huanqiu.com": 6, "world.people.com.cn": 8,
        "news.un.org": 8, "who.int": 7, "europa.eu": 7,
        "abc.net.au": 7, "scmp.com": 7, "nikkei.com": 6,
        "straitstimes.com": 7, "time.com": 7, "newsweek.com": 6,
    },
    "finance": {
        "finance.sina.com.cn": 8, "eastmoney.com": 8,
        "caixin.com": 9, "cls.cn": 8, "bloomberg.com": 9,
        "wsj.com": 8, "ft.com": 8, "cnbc.com": 7,
        "finance.yahoo.com": 7, "marketwatch.com": 6,
        "investing.com": 6, "jpmorgan.com": 5, "goldmansachs.com": 5,
        "stcn.com": 7, "yicai.com": 7, "nbd.com.cn": 7,
    },
    "tech": {
        "36kr.com": 7, "ithome.com": 7, "tech.sina.com.cn": 7,
        "theverge.com": 8, "techcrunch.com": 7, "wired.com": 7,
        "arstechnica.com": 7, ".cnbeta.com": 6, "mydrivers.com": 6,
        "pingwest.com": 6, "geekpark.net": 6, "infoq.com": 6,
        "technologyreview.com": 8, "nature.com": 7, "science.org": 7,
        "engadget.com": 6, "gizmodo.com": 6, "zdnet.com": 6,
    },
    "sports": {
        "sports.sina.com.cn": 8, "espn.com": 9,
        "hupu.com": 7, "dongqiudi.com": 7, "sports.qq.com": 7,
        "skysports.com": 7, "bbc.com/sport": 8, "bleacherreport.com": 7,
        "nba.com": 8, "fifa.com": 7, "olympics.com": 8,
        "cctv.com/sports": 7, "sports.163.com": 6,
    },
}

# ── 关键词权重（关键词 → 分数 1-10） ──

CATEGORY_KEYWORDS: dict[str, list[tuple[str, int]]] = {
    "headline": [
        ("头条", 10), ("重磅", 8), ("突发", 9), ("快讯", 7),
        ("习近平", 10), ("国务院", 9), ("中央", 8),
    ],
    "domestic": [
        ("国务院", 10), ("外交部", 9), ("国防部", 9), ("新华社", 8),
        ("人民日报", 8), ("央视", 8), ("两会", 9), ("人大", 8),
        ("政协", 8), ("党代会", 9), ("省委", 7), ("市委", 6),
        ("中国", 5), ("我国", 5), ("国内", 5), ("政策", 6),
        ("改革", 6), ("民生", 6), ("教育", 5), ("医疗", 5),
    ],
    "international": [
        ("美国", 8), ("特朗普", 9), ("俄罗斯", 8), ("乌克兰", 9),
        ("欧盟", 8), ("北约", 8), ("联合国", 8), ("伊朗", 8),
        ("朝鲜", 8), ("日本", 7), ("韩国", 7), ("印度", 7),
        ("英国", 7), ("法国", 7), ("德国", 7), ("中东", 8),
        ("以色列", 8), ("巴勒斯坦", 8), ("加沙", 9), ("也门", 7),
        ("叙利亚", 7), ("阿富汗", 6), ("苏丹", 6), ("缅甸", 6),
        ("北约峰会", 9), ("G7", 8), ("G20", 8), ("上合组织", 7),
        ("金砖", 7), ("制裁", 7), ("关税", 7), ("贸易战", 8),
        ("军事演习", 7), ("导弹", 7), ("核武器", 8),
        ("外交部长", 8), ("总统", 7), ("首相", 7), ("大选", 8),
        ("谈判", 6), ("协议", 6), ("冲突", 8), ("维和", 6),
        ("人道主义", 6), ("难民", 6), ("气候", 6),
        ("reuters", 8), ("bbc", 8), ("cnn", 7), ("ap ", 8),
    ],
    "finance": [
        ("A股", 9), ("股市", 8), ("沪指", 9), ("深指", 9),
        ("纳斯达克", 8), ("道琼斯", 8), ("标普", 8),
        ("GDP", 8), ("通胀", 7), ("利率", 7), ("央行", 8),
        ("人民币", 8), ("美元", 8), ("汇率", 7), ("黄金", 7),
        ("比特币", 7), ("房价", 7), ("楼市", 7),
        ("财报", 8), ("营收", 7), ("利润", 7), ("估值", 6),
        ("上市", 7), ("IPO", 8), ("融资", 6), ("并购", 7),
        ("新能源", 6), ("光伏", 6), ("锂电", 6),
        ("基金", 6), ("债券", 5), ("期货", 5),
    ],
    "tech": [
        ("AI", 8), ("人工智能", 8), ("大模型", 8), ("ChatGPT", 7),
        ("芯片", 9), ("半导体", 8), ("英伟达", 7), ("台积电", 7),
        ("华为", 8), ("苹果", 7), ("特斯拉", 7), ("马斯克", 7),
        ("5G", 7), ("6G", 7), ("量子", 7), ("航天", 7),
        ("SpaceX", 7), ("机器人", 7), ("自动驾驶", 7),
        ("新能源", 6), ("电池", 6), ("云计算", 6),
    ],
    "sports": [
        ("NBA", 9), ("CBA", 9), ("英超", 8), ("西甲", 8),
        ("法网", 8), ("温网", 8), ("奥运会", 10), ("世界杯", 10),
        ("欧冠", 9), ("亚洲杯", 8), ("决赛", 7), ("夺冠", 8),
        ("比分", 6), ("转会", 7), ("梅西", 8), ("C罗", 8),
        ("中国男足", 8), ("国足", 8), ("女足", 7), ("女排", 7),
        ("乒乓球", 7), ("游泳", 6), ("田径", 6), ("马拉松", 5),
        ("中超", 7), ("德甲", 7), ("意甲", 7), ("法甲", 7),
        ("F1", 7), ("拳击", 5), ("UFC", 6),
    ],
}


def extract_domain(url: str) -> str:
    """提取域名（去掉 www. 前缀）"""
    try:
        domain = _urlparse(url).netloc.lower().replace("www.", "")
    except Exception:
        domain = ""
    return domain


def classify_result(item: dict[str, str]) -> tuple[str, int]:
    """对单条搜索结果做分类，返回 (类别, 置信度分数)。

    先匹配域名白名单，再匹配关键词权重，取最高分。
    如果无法分类，返回 ("other", 0)。
    """
    title = (item.get("title") or "").lower()
    snippet = (item.get("snippet") or "").lower()
    url = item.get("url", "")
    domain = extract_domain(url)
    text = f"{title} {snippet}"

    best_category = "other"
    best_score = 0

    # 1. 域名白名单匹配
    for category, domains in NEWS_DOMAIN_WHITELIST.items():
        for pattern, weight in domains.items():
            if pattern in domain:
                if weight > best_score:
                    best_score = weight
                    best_category = category

    # 2. 关键词权重匹配
    for category, keywords in CATEGORY_KEYWORDS.items():
        score = 0
        for kw, weight in keywords:
            if kw.lower() in text:
                score += weight
        # 归一化：按匹配到的关键词数取平均
        matched = sum(1 for kw, _ in keywords if kw.lower() in text)
        if matched > 0:
            score = score / matched
        if score > best_score:
            best_score = score
            best_category = category

    # 3. 国际新闻兜底（英文标题大概率是国际新闻）
    if best_category == "other":
        en_chars = sum(1 for ch in title if ch.isascii() and ch.isalpha())
        if en_chars > len(title) * 0.6:
            best_category = "international"
            best_score = 3

    return best_category, int(best_score)


def ensure_min_per_category(
    results: list[dict[str, str]],
    min_per_category: int = 5,
) -> dict[str, list[dict[str, str]]]:
    """将结果按类别分组，确保每类至少有 min_per_category 条。

    Returns:
        {category: [items...]} 其中 headline 排最前
    """
    category_order = ["headline", "domestic", "international", "finance", "tech", "sports", "other"]

    buckets: dict[str, list[dict[str, str]]] = {c: [] for c in category_order}

    for item in results:
        cat, score = classify_result(item)
        # "other" 类如果不足可降级填充到缺数据的类别
        if cat == "other":
            # 尝试用简单规则再分一次
            title = (item.get("title") or "").lower()
            if any(kw in title for kw in ("美国", "俄罗斯", "乌克兰", "欧盟", "联合国")):
                cat = "international"
            elif any(kw in title for kw in ("习近平", "国务院", "两会", "中央")):
                cat = "domestic"
            elif any(kw in title for kw in ("A股", "股市", "比特币", "央行")):
                cat = "finance"
            elif any(kw in title for kw in ("AI", "芯片", "华为", "5G")):
                cat = "tech"
            elif any(kw in title for kw in ("NBA", "CBA", "世界杯", "欧冠")):
                cat = "sports"
        buckets[cat].append(item)

    # 确保每类至少有 min 条结果
    overflow = []
    for cat in category_order:
        if len(buckets[cat]) > min_per_category * 2:
            # 超量类别：只保留权重最高的
            sorted_items = sorted(
                buckets[cat],
                key=lambda x: classify_result(x)[1],
                reverse=True,
            )
            buckets[cat] = sorted_items[:min_per_category * 2]
            overflow.extend(sorted_items[min_per_category * 2:])

    # 把 overflow 分配到不足的类别
    for cat in category_order:
        while len(buckets[cat]) < min_per_category and overflow:
            buckets[cat].append(overflow.pop(0))

    return {k: v for k, v in buckets.items() if v}
