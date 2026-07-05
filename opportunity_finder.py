"""
闲鱼运营助手 - 倒卖机会自动发现
整合价格抓取 + 利润计算 + 机会排序
"""

import json
import os
from datetime import datetime

from price_scraper import fetch_all_products, fetch_all, fetch_all_cached
from profit_calc import suggest_price, calculate_profit

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "products_config.json")


def load_products_config() -> list:
    """加载监控商品清单"""
    if not os.path.exists(CONFIG_PATH):
        return []
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        config = json.load(f)
    return config.get("monitored_products", [])


def save_products_config(products: list):
    """保存监控商品清单"""
    config = {
        "monitored_products": products,
        "scrape_settings": {
            "request_delay_min": 2,
            "request_delay_max": 5,
            "timeout": 15,
            "max_retries": 2,
            "results_per_platform": 3,
        },
    }
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def find_opportunities(platforms: list = None, max_items: int = None, use_cache: bool = False) -> dict:
    """
    核心函数：获取所有商品价格，计算倒卖机会
    use_cache=True 时优先使用config中的参考价格（离线可用）
    use_cache=False 时尝试实时抓取，失败则降级到缓存
    """
    products = load_products_config()
    if max_items:
        products = products[:max_items]

    if not products:
        return {
            "opportunities": [],
            "fetched_at": datetime.now().isoformat(),
            "total_checked": 0,
            "profitable_count": 0,
            "message": "没有监控商品，请先添加",
            "source": "none",
        }

    if use_cache:
        # 直接使用缓存价格
        opportunities = _calc_from_cache(products)
        source = "cached"
    else:
        # 尝试实时抓取
        try:
            opportunities = fetch_all_products(products, platforms)
            source = "live"
        except Exception as e:
            # 降级到缓存
            opportunities = _calc_from_cache(products)
            source = "cached_fallback"

    profitable = [o for o in opportunities if o["expected_profit"] > 0]

    return {
        "opportunities": opportunities,
        "fetched_at": datetime.now().isoformat(),
        "total_checked": len(opportunities),
        "profitable_count": len(profitable),
        "top_pick": profitable[0] if profitable else None,
        "source": source,
    }


def _calc_from_cache(products: list) -> list:
    """使用config中的参考价格计算倒卖机会"""
    opportunities = []
    for product in products:
        ref_prices = product.get("ref_prices", {})
        if not ref_prices:
            continue

        name = product["name"]
        keywords = product.get("keywords", name)

        # 找最低进价
        best_platform = None
        best_price = float("inf")
        for plat, price in ref_prices.items():
            if price and price > 0 and price < best_price:
                best_price = price
                best_platform = plat

        if best_platform is None:
            continue

        suggestion = suggest_price(purchase_price=best_price, target_rate=30)
        platform_details = []
        for plat, price in ref_prices.items():
            if price and price > 0:
                platform_details.append({
                    "platform": plat,
                    "platform_name": {"1688": "1688批发", "pdd": "拼多多", "taobao": "淘宝"}.get(plat, plat),
                    "results": [{"title": f"{name}（参考价）", "price": price, "shipping": 0, "url": ""}],
                })

        opportunities.append({
            "product_name": name,
            "keywords": keywords,
            "category": product.get("category", ""),
            "best_platform": best_platform,
            "best_purchase_price": best_price,
            "recommend_selling_price": suggestion["recommend"]["price"],
            "expected_profit": suggestion["recommend"]["profit"],
            "profit_rate": suggestion["recommend"]["rate"],
            "conservative_price": suggestion["conservative"]["price"],
            "conservative_profit": suggestion["conservative"]["profit"],
            "breakeven_price": suggestion["breakeven_price"],
            "platform_details": platform_details,
            "fetched_at": datetime.now().isoformat(),
        })

    opportunities.sort(key=lambda x: x["expected_profit"], reverse=True)
    return opportunities


def add_product_to_monitor(name: str, keywords: str = "", category: str = "", min_profit: int = 5):
    """添加商品到监控清单"""
    products = load_products_config()

    # 检查是否已存在
    for p in products:
        if p["name"] == name:
            return False

    products.append({
        "name": name,
        "keywords": keywords or name,
        "category": category or "其他",
        "min_profit": min_profit,
    })
    save_products_config(products)
    return True


def remove_product_from_monitor(name: str):
    """从监控清单移除"""
    products = load_products_config()
    products = [p for p in products if p["name"] != name]
    save_products_config(products)
