"""
闲鱼运营助手 - 多平台价格抓取引擎
支持: 1688 / 拼多多 / 淘宝
"""

import re
import json
import time
import random
import hashlib
import urllib.parse
from datetime import datetime
from typing import Optional

import requests
import cloudscraper
from bs4 import BeautifulSoup

# cloudscraper实例（绕过Cloudflare等反爬）
_scraper = None


def _get_scraper():
    global _scraper
    if _scraper is None:
        _scraper = cloudscraper.create_scraper(
            browser={"browser": "chrome", "platform": "windows", "mobile": False},
            delay=3,
        )
    return _scraper

# 请求头池，模拟不同浏览器
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
]

HEADERS_TEMPLATE = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate, br",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1",
}


def _random_headers() -> dict:
    h = HEADERS_TEMPLATE.copy()
    h["User-Agent"] = random.choice(USER_AGENTS)
    return h


def _random_delay():
    time.sleep(random.uniform(2, 5))


class PriceResult:
    def __init__(self, platform: str, title: str, price: float,
                 shipping: float = 0, url: str = "", image: str = ""):
        self.platform = platform
        self.title = title
        self.price = price
        self.shipping = shipping
        self.url = url
        self.image = image

    def to_dict(self) -> dict:
        return {
            "platform": self.platform,
            "title": self.title,
            "price": self.price,
            "shipping": self.shipping,
            "url": self.url,
            "image": self.image,
        }


# ==================== 1688 抓取 ====================

def fetch_1688(keyword: str, max_results: int = 3) -> list[dict]:
    """
    抓取1688搜索页最低价商品
    """
    results = []
    try:
        encoded = urllib.parse.quote(keyword)
        url = f"https://s.1688.com/selloffer/offer_search.htm?keywords={encoded}&n=y&netType=1%2C11&beginPage=1"

        resp = requests.get(url, headers=_random_headers(), timeout=15, allow_redirects=True)
        if resp.status_code != 200:
            return results

        soup = BeautifulSoup(resp.text, "lxml")

        # 1688搜索结果的商品卡片
        items = soup.select(".offer-list-row .offer-list-card, .sm-offer-item, .offer_item")
        if not items:
            # 尝试备用选择器
            items = soup.select('[class*="offer"] .offer_item, .offer-list .item, .space-offer-card')

        count = 0
        for item in items:
            if count >= max_results:
                break
            try:
                # 价格
                price_el = item.select_one('[class*="price"], .sm-offer-priceNum, .price')
                if not price_el:
                    continue
                price_text = price_el.get_text(strip=True)
                price_match = re.search(r'[\d.]+', price_text)
                if not price_match:
                    continue
                price = float(price_match.group())

                # 标题
                title_el = item.select_one('[class*="title"], a[title], .offer-title')
                title = title_el.get("title", "") or title_el.get_text(strip=True) if title_el else keyword

                # 链接
                link_el = item.select_one('a[href*="detail"]') or item.select_one('a[href*="offer"]')
                link = link_el.get("href", "") if link_el else ""
                if link and not link.startswith("http"):
                    link = "https:" + link if link.startswith("//") else "https://detail.1688.com" + link

                # 运费（通常不显示，标记为待确认）
                shipping = 0

                results.append(PriceResult("1688", str(title)[:80], price, shipping, str(link)).to_dict())
                count += 1
            except Exception:
                continue

    except requests.Timeout:
        pass
    except Exception:
        pass

    return results


# ==================== 拼多多 抓取 ====================

def fetch_pdd(keyword: str, max_results: int = 3) -> list[dict]:
    """
    抓取拼多多搜索页价格（使用cloudscraper绕过反爬）
    """
    results = []
    try:
        scraper = _get_scraper()
        encoded = urllib.parse.quote(keyword)
        url = f"https://mobile.yangkeduo.com/search_result.html?search_key={encoded}"

        resp = scraper.get(url, timeout=20)
        if resp.status_code != 200:
            return results

        soup = BeautifulSoup(resp.text, "lxml")

        # 尝试从页面script中提取JSON数据
        script_tags = soup.find_all("script")
        for script in script_tags:
            if not script.string:
                continue
            # 拼多多通常把商品数据存在window.rawData中
            match = re.search(r'window\.rawData\s*=\s*(\{.+?\});', script.string, re.DOTALL)
            if match:
                try:
                    raw = json.loads(match.group(1))
                    items = (raw.get("goodsList") or raw.get("items") or
                             raw.get("data", {}).get("list") or [])
                    for item in items[:max_results]:
                        price = float(item.get("price", item.get("minOnSaleGroupPrice", 0)))
                        name = item.get("goodsName", item.get("title", keyword))
                        link = item.get("linkURL", item.get("url", ""))
                        if price > 0:
                            results.append(PriceResult("pdd", str(name)[:80], price, 0, str(link)).to_dict())
                    if results:
                        return results
                except (json.JSONDecodeError, KeyError, TypeError):
                    pass

        # 备用：HTML解析
        items = soup.select('[class*="goods-item"], li[class*="item"]')
        if not items:
            items = soup.select('div[data-goods-id], div[data-pid]')

        count = 0
        for item in items:
            if count >= max_results:
                break
            try:
                price_el = item.select_one('[class*="price"], span[style*="color"]')
                if not price_el:
                    continue
                price_text = price_el.get_text(strip=True)
                price_match = re.search(r'[\d.]+', price_text.replace("¥", ""))
                if not price_match:
                    continue
                price = float(price_match.group())
                if price <= 0:
                    continue

                title_el = item.select_one('[class*="name"], [class*="title"]')
                title = title_el.get_text(strip=True) if title_el else keyword

                link_el = item.select_one("a")
                link = link_el.get("href", "") if link_el else ""
                if link and not link.startswith("http"):
                    link = "https:" + link if link.startswith("//") else "https://mobile.yangkeduo.com" + link

                results.append(PriceResult("pdd", str(title)[:80], price, 0, str(link)).to_dict())
                count += 1
            except Exception:
                continue

    except Exception:
        pass

    return results


# ==================== 淘宝 抓取 ====================

def fetch_taobao(keyword: str, max_results: int = 3) -> list[dict]:
    """
    抓取淘宝搜索页价格（反爬最严，尽量尝试）
    """
    results = []
    try:
        # 淘宝搜索通常需要cookie/login，这里尝试基础抓取
        encoded = urllib.parse.quote(keyword)
        url = f"https://s.taobao.com/search?q={encoded}&sort=sale-desc"

        headers = _random_headers()
        headers["Referer"] = "https://www.taobao.com/"

        resp = requests.get(url, headers=headers, timeout=15)
        if resp.status_code != 200:
            # 如果被拦截，返回空
            return results

        # 淘宝的页面结构，尝试从JSON数据中提取
        # 淘宝搜索页通常把数据放在 g_page_config 中
        match = re.search(r'g_page_config\s*=\s*({.*?});\s*\n', resp.text, re.DOTALL)
        if match:
            try:
                config = json.loads(match.group(1))
                items = config.get("mods", {}).get("itemlist", {}).get("data", {}).get("auctions", [])
                if items:
                    for item in items[:max_results]:
                        raw_title = item.get("raw_title", item.get("title", keyword))
                        view_price = float(item.get("view_price", 0))
                        detail_url = item.get("detail_url", "")
                        if not detail_url.startswith("http"):
                            detail_url = "https:" + detail_url
                        results.append(PriceResult("taobao", raw_title[:80], view_price, 0, detail_url).to_dict())
                    return results
            except (json.JSONDecodeError, KeyError):
                pass

        # 备用：HTML解析
        soup = BeautifulSoup(resp.text, "lxml")
        items = soup.select('.item.J_MouserOnverReview, .item-wrap, [class*="item"]')
        count = 0
        for item in items:
            if count >= max_results:
                break
            try:
                price_el = item.select_one('[class*="price"], .price, strong')
                if not price_el:
                    continue
                price_text = price_el.get_text(strip=True)
                price_match = re.search(r'[\d.]+', price_text)
                if not price_match:
                    continue
                price = float(price_match.group())
                title_el = item.select_one('[class*="title"], a[title]')
                title = (title_el.get("title") or title_el.get_text(strip=True)) if title_el else keyword
                results.append(PriceResult("taobao", str(title)[:80], price, 0, "").to_dict())
                count += 1
            except Exception:
                continue

    except requests.Timeout:
        pass
    except Exception:
        pass

    return results


# ==================== 统一入口 ====================

SCRAPERS = {
    "1688": fetch_1688,
    "pdd": fetch_pdd,
    "taobao": fetch_taobao,
}

PLATFORM_NAMES = {
    "1688": "1688批发",
    "pdd": "拼多多",
    "taobao": "淘宝",
}


def fetch_single(keyword: str, platform: str, max_results: int = 3) -> dict:
    """抓取单个平台的价格"""
    scraper = SCRAPERS.get(platform)
    if not scraper:
        return {"platform": platform, "error": "不支持的平台", "results": []}

    try:
        results = scraper(keyword, max_results)
    except Exception as e:
        return {"platform": platform, "error": str(e), "results": []}

    return {
        "platform": platform,
        "platform_name": PLATFORM_NAMES.get(platform, platform),
        "results": results,
        "fetched_at": datetime.now().isoformat(),
    }


def fetch_all_cached(keyword: str, ref_prices: dict = None, max_results: int = 3) -> dict:
    """
    使用参考价格（缓存）代替实时抓取
    当直接抓取失败时的降级方案
    """
    if ref_prices is None:
        ref_prices = {}

    all_results = {
        "keyword": keyword,
        "platforms": [],
        "best_price": None,
        "best_platform": None,
        "fetched_at": datetime.now().isoformat(),
        "source": "cached",
    }

    lowest_price = float("inf")

    for platform in ["1688", "pdd", "taobao"]:
        price = ref_prices.get(platform)
        if price and price > 0:
            result_item = PriceResult(platform, f"{keyword}（参考价）", price, 0, "").to_dict()
            all_results["platforms"].append({
                "platform": platform,
                "platform_name": PLATFORM_NAMES.get(platform, platform),
                "results": [result_item],
                "fetched_at": all_results["fetched_at"],
            })
            if price < lowest_price:
                lowest_price = price
                all_results["best_price"] = price
                all_results["best_platform"] = platform
        else:
            all_results["platforms"].append({
                "platform": platform,
                "platform_name": PLATFORM_NAMES.get(platform, platform),
                "results": [],
                "fetched_at": all_results["fetched_at"],
                "error": "无缓存价格",
            })

    return all_results


def fetch_all(keyword: str, platforms: list = None, max_results: int = 3) -> dict:
    """
    并发抓取所有平台（顺序执行以控制频率）
    """
    if platforms is None:
        platforms = ["1688", "pdd", "taobao"]

    all_results = {
        "keyword": keyword,
        "platforms": [],
        "best_price": None,
        "best_platform": None,
        "fetched_at": datetime.now().isoformat(),
    }

    lowest_price = float("inf")

    for platform in platforms:
        result = fetch_single(keyword, platform, max_results)
        all_results["platforms"].append(result)

        # 找最低价
        for item in result.get("results", []):
            total = item["price"] + item.get("shipping", 0)
            if total < lowest_price:
                lowest_price = total
                all_results["best_price"] = total
                all_results["best_platform"] = platform

        _random_delay()

    return all_results


def fetch_all_products(products_config: list, platforms: list = None) -> list:
    """
    批量抓取配置中所有商品的价格
    返回按利润率排序的机会列表
    """
    from profit_calc import suggest_price

    opportunities = []

    for product in products_config:
        name = product["name"]
        keywords = product.get("keywords", name)
        print(f"  [抓取] {name} ({keywords})")

        price_data = fetch_all(keywords, platforms)

        # 计算倒卖机会
        if price_data["best_price"] and price_data["best_price"] > 0:
            purchase = price_data["best_price"]
            suggestion = suggest_price(purchase_price=purchase, target_rate=30)

            opportunities.append({
                "product_name": name,
                "keywords": keywords,
                "category": product.get("category", ""),
                "best_platform": price_data["best_platform"],
                "best_purchase_price": purchase,
                "recommend_selling_price": suggestion["recommend"]["price"],
                "expected_profit": suggestion["recommend"]["profit"],
                "profit_rate": suggestion["recommend"]["rate"],
                "conservative_price": suggestion["conservative"]["price"],
                "conservative_profit": suggestion["conservative"]["profit"],
                "breakeven_price": suggestion["breakeven_price"],
                "platform_details": price_data["platforms"],
                "fetched_at": price_data["fetched_at"],
            })

        _random_delay()

    # 按预期利润降序排序
    opportunities.sort(key=lambda x: x["expected_profit"], reverse=True)
    return opportunities
