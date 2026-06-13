import re
from typing import Any

import httpx


SYMBOL_ALIASES = {
    "btc": "BTCUSDT",
    "bitcoin": "BTCUSDT",
    "比特币": "BTCUSDT",
    "eth": "ETHUSDT",
    "ethereum": "ETHUSDT",
    "以太坊": "ETHUSDT",
    "bnb": "BNBUSDT",
    "sol": "SOLUSDT",
}


def is_market_query(text: str) -> bool:
    lower = text.lower()
    has_symbol = any(alias in lower for alias in SYMBOL_ALIASES)
    has_intent = any(word in text for word in ["价格", "行情", "涨跌", "报价", "实时"]) or any(
        word in lower for word in ["price", "quote", "market"]
    )
    return has_symbol and has_intent


def _symbol_from_text(text: str) -> str:
    lower = text.lower()
    for alias, symbol in SYMBOL_ALIASES.items():
        if alias in lower:
            return symbol
    match = re.search(r"\b([a-z]{2,8})\s*(usdt)?\b", lower)
    if match:
        base = match.group(1).upper()
        return base if base.endswith("USDT") else f"{base}USDT"
    return "BTCUSDT"


async def fetch_crypto_quote(text: str) -> dict[str, Any]:
    symbol = _symbol_from_text(text)
    url = "https://api.binance.com/api/v3/ticker/24hr"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params={"symbol": symbol})
            response.raise_for_status()
            data = response.json()
            data["symbol"] = symbol
            return data
    except Exception as exc:
        return {"error": str(exc), "symbol": symbol}


def format_crypto_quote(data: dict[str, Any]) -> str:
    symbol = data.get("symbol", "")
    last = data.get("lastPrice", "-")
    change = data.get("priceChangePercent", "-")
    high = data.get("highPrice", "-")
    low = data.get("lowPrice", "-")
    volume = data.get("volume", "-")
    return (
        f"{symbol} 实时行情：\n"
        f"- 最新价：{last} USDT\n"
        f"- 24h 涨跌幅：{change}%\n"
        f"- 24h 最高：{high} USDT\n"
        f"- 24h 最低：{low} USDT\n"
        f"- 24h 成交量：{volume}"
    )
